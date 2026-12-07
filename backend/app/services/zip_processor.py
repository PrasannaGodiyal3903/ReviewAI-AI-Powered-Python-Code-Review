"""Secure ZIP archive processor for ReviewAI.

Design principles:
- Completely independent of FastAPI, SQLAlchemy, PostgreSQL, and OpenAI.
- Never imports or executes any files from the archive.
- Protects against Zip-Slip (POSIX/Windows path traversal & drive paths),
  symlinks, and ZIP bombs (header + streamed byte-count enforcement).
- Cleans up temporary extraction directories deterministically.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path, PureWindowsPath
import re
import stat
import tempfile
import zipfile

EXCLUDED_DIRS = frozenset({
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".tox",
})

_PY_VERSION_RE = re.compile(r"requires-python\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
_CHUNK_SIZE = 65_536


class ZipSecurityError(ValueError):
    """Raised when a ZIP archive violates safety, size, or path rules."""


@dataclass(frozen=True)
class ZipProcessorConfig:
    """Resource and safety limits for ZIP extraction."""

    max_upload_bytes: int = 50 * 1024 * 1024  # 50 MB (unified with frontend)
    max_uncompressed_bytes: int = 200 * 1024 * 1024  # 200 MB ZIP-bomb cap
    max_entries: int = 2_000
    max_py_files: int = 1_000
    max_single_file_bytes: int = 524_288  # 512 KB
    max_total_source_bytes: int = 20 * 1024 * 1024  # 20 MB


@dataclass(frozen=True)
class ExtractedPythonFile:
    """A single Python source file safely extracted from a ZIP archive."""

    file_path: str
    content: str
    loc: int
    byte_size: int
    skipped_reason: str | None = None


@dataclass
class ZipProcessingResult:
    """Output of safely processing an uploaded Python project ZIP archive."""

    sha256: str
    compressed_size_bytes: int
    python_files: list[ExtractedPythonFile] = field(default_factory=list)
    excluded_count: int = 0
    total_loc: int = 0
    total_source_bytes: int = 0
    detected_python_version: str | None = None
    manifest_files: list[str] = field(default_factory=list)


def validate_archive_member_path(raw_name: str) -> tuple[str, ...]:
    """Validate a ZIP member path against traversal, absolute, and drive-letter attacks.

    Returns safe normalized relative path components, or raises ZipSecurityError.
    """
    if not raw_name or "\x00" in raw_name:
        raise ZipSecurityError("Archive contains an empty or null-byte filename.")

    if raw_name.startswith(("/", "\\")):
        raise ZipSecurityError(f"Absolute archive paths are not allowed: {raw_name!r}")

    win_path = PureWindowsPath(raw_name)
    if win_path.drive or re.match(r"^[A-Za-z]:", raw_name):
        raise ZipSecurityError(f"Windows drive paths are not allowed: {raw_name!r}")

    normalized = raw_name.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts:
        raise ZipSecurityError(f"Invalid empty archive entry path: {raw_name!r}")

    if any(part == ".." for part in parts):
        raise ZipSecurityError(f"Path traversal ('..') detected in archive entry: {raw_name!r}")

    return tuple(parts)


def is_symlink_zipinfo(info: zipfile.ZipInfo) -> bool:
    """Return True if the ZipInfo POSIX mode bits indicate a symbolic link."""
    unix_mode = info.external_attr >> 16
    return stat.S_ISLNK(unix_mode)


def _is_excluded_path(parts: tuple[str, ...]) -> bool:
    return any(part in EXCLUDED_DIRS for part in parts[:-1])


def _compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _detect_python_version(pyproject_text: str) -> str | None:
    match = _PY_VERSION_RE.search(pyproject_text)
    if not match:
        return None
    return f"Python ({match.group(1).strip()})"


def process_zip_archive(
    zip_path: Path,
    config: ZipProcessorConfig | None = None,
) -> ZipProcessingResult:
    """Safely validate, extract, and read Python files from a ZIP archive.

    Temporary files written during extraction are always deleted before returning.
    """
    cfg = config or ZipProcessorConfig()

    if not zip_path.exists() or not zip_path.is_file():
        raise ZipSecurityError("ZIP archive file does not exist.")

    compressed_size = zip_path.stat().st_size
    if compressed_size == 0:
        raise ZipSecurityError("Uploaded ZIP archive is empty.")
    if compressed_size > cfg.max_upload_bytes:
        raise ZipSecurityError(
            f"Archive size ({compressed_size} bytes) exceeds {cfg.max_upload_bytes} byte limit."
        )

    sha256 = _compute_sha256(zip_path)

    try:
        zf_ctx = zipfile.ZipFile(zip_path, mode="r")
    except zipfile.BadZipFile as exc:
        raise ZipSecurityError(f"Invalid or corrupted ZIP archive: {exc}") from exc

    result = ZipProcessingResult(sha256=sha256, compressed_size_bytes=compressed_size)

    with zf_ctx as zf, tempfile.TemporaryDirectory(prefix="reviewai_zip_") as tmp_dir:
        extract_root = Path(tmp_dir).resolve()
        infos = zf.infolist()

        if len(infos) > cfg.max_entries:
            raise ZipSecurityError(
                f"Archive contains {len(infos)} entries, exceeding limit of {cfg.max_entries}."
            )

        declared_uncompressed = sum(max(0, info.file_size) for info in infos)
        if declared_uncompressed > cfg.max_uncompressed_bytes:
            raise ZipSecurityError(
                f"Declared uncompressed archive size ({declared_uncompressed} bytes) exceeds "
                f"{cfg.max_uncompressed_bytes} byte ZIP-bomb limit."
            )

        actual_uncompressed_total = 0

        for info in infos:
            if is_symlink_zipinfo(info):
                raise ZipSecurityError(
                    f"Symlink entries are not permitted in uploaded archives: {info.filename!r}"
                )

            if info.is_dir():
                if info.filename.strip("/\\"):
                    validate_archive_member_path(info.filename)
                continue

            parts = validate_archive_member_path(info.filename)
            rel_posix = "/".join(parts)

            if _is_excluded_path(parts):
                result.excluded_count += 1
                continue

            filename = parts[-1]
            is_manifest = filename in {"pyproject.toml", "requirements.txt"}
            is_python = filename.endswith(".py")

            if not is_python and not is_manifest:
                result.excluded_count += 1
                continue

            dest_path = (extract_root.joinpath(*parts)).resolve()
            if not dest_path.is_relative_to(extract_root):
                raise ZipSecurityError(f"Resolved path escapes extraction directory: {info.filename!r}")

            dest_path.parent.mkdir(parents=True, exist_ok=True)

            # Stream entry in chunks to enforce actual uncompressed byte limit (defeats spoofed headers).
            entry_bytes = bytearray()
            with zf.open(info, mode="r") as member_stream:
                while chunk := member_stream.read(_CHUNK_SIZE):
                    actual_uncompressed_total += len(chunk)
                    if actual_uncompressed_total > cfg.max_uncompressed_bytes:
                        raise ZipSecurityError(
                            f"Decompressed archive stream exceeded {cfg.max_uncompressed_bytes} "
                            "byte ZIP-bomb limit."
                        )
                    if len(entry_bytes) <= cfg.max_single_file_bytes:
                        entry_bytes.extend(chunk)

            if is_manifest:
                result.manifest_files.append(rel_posix)
                if filename == "pyproject.toml" and result.detected_python_version is None:
                    text_data = bytes(entry_bytes[: cfg.max_single_file_bytes]).decode(
                        "utf-8", errors="replace"
                    )
                    result.detected_python_version = _detect_python_version(text_data)
                continue

            if len(result.python_files) >= cfg.max_py_files:
                raise ZipSecurityError(
                    f"Archive exceeds maximum limit of {cfg.max_py_files} Python files."
                )

            if len(entry_bytes) > cfg.max_single_file_bytes:
                result.python_files.append(
                    ExtractedPythonFile(
                        file_path=rel_posix,
                        content="",
                        loc=0,
                        byte_size=len(entry_bytes),
                        skipped_reason=(
                            f"Skipped: file exceeds {cfg.max_single_file_bytes} byte limit."
                        ),
                    )
                )
                continue

            if result.total_source_bytes + len(entry_bytes) > cfg.max_total_source_bytes:
                raise ZipSecurityError(
                    f"Total Python source size exceeds {cfg.max_total_source_bytes} byte limit."
                )

            # Write verified file into isolated temp dir and decode as UTF-8 text only.
            raw_bytes = bytes(entry_bytes)
            dest_path.write_bytes(raw_bytes)
            text_content = raw_bytes.decode("utf-8", errors="replace")
            loc = sum(1 for line in text_content.splitlines() if line.strip())

            result.total_source_bytes += len(raw_bytes)
            result.total_loc += loc
            result.python_files.append(
                ExtractedPythonFile(
                    file_path=rel_posix,
                    content=text_content,
                    loc=loc,
                    byte_size=len(raw_bytes),
                )
            )

    if not result.python_files:
        raise ZipSecurityError("No Python (.py) files found in the uploaded archive.")

    return result
