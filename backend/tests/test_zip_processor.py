"""Security and functional tests for the ZIP archive processor."""

from pathlib import Path
import stat
import zipfile

import pytest

from app.services.zip_processor import (
    ZipProcessorConfig,
    ZipSecurityError,
    process_zip_archive,
    validate_archive_member_path,
)


def _make_zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


def test_valid_python_zip_extracts_filters_and_cleans_up(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "project.zip",
        {
            "pyproject.toml": b'[project]\nname = "demo"\nrequires-python = ">=3.12"\n',
            "src/app.py": b"def hello():\n    return 'world'\n",
            ".venv/lib/site.py": b"x = 1\n",
            "src/__pycache__/app.cpython-312.pyc": b"\x00\x01\x02",
            ".git/config": b"[core]\n",
            "README.md": b"# Demo\n",
        },
    )

    result = process_zip_archive(zip_path)

    assert len(result.sha256) == 64
    assert result.compressed_size_bytes > 0
    assert result.detected_python_version == "Python (>=3.12)"
    assert result.manifest_files == ["pyproject.toml"]
    assert [f.file_path for f in result.python_files] == ["src/app.py"]
    assert result.total_loc == 2
    assert result.excluded_count == 4  # .venv, __pycache__, .git, README.md


@pytest.mark.parametrize(
    "bad_path",
    [
        "../../evil.py",
        "src/../../../etc/passwd",
        "/etc/passwd.py",
        "\\Windows\\System32\\evil.py",
        "C:\\evil.py",
        "D:/secret/run.py",
        "sub/file\x00.py",
    ],
)
def test_validate_archive_member_path_rejects_traversal_and_absolute_paths(bad_path: str) -> None:
    with pytest.raises(ZipSecurityError):
        validate_archive_member_path(bad_path)


def test_zip_slip_archive_rejected_before_extraction(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "slip.zip",
        {"../../outside.py": b"print('escaped')\n"},
    )
    with pytest.raises(ZipSecurityError, match="Path traversal"):
        process_zip_archive(zip_path)


def test_symlink_entry_rejected(tmp_path: Path) -> None:
    zip_path = tmp_path / "symlink.zip"
    with zipfile.ZipFile(zip_path, mode="w") as zf:
        info = zipfile.ZipInfo("evil_link.py")
        info.create_system = 3  # Unix
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "/etc/passwd")

    with pytest.raises(ZipSecurityError, match="Symlink"):
        process_zip_archive(zip_path)


def test_zip_bomb_rejected_by_uncompressed_limit(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "bomb.zip",
        {"huge.py": b"# " + (b"A" * 50_000)},
    )
    cfg = ZipProcessorConfig(max_uncompressed_bytes=10_000)
    with pytest.raises(ZipSecurityError, match="ZIP-bomb limit"):
        process_zip_archive(zip_path, config=cfg)


def test_zip_upload_size_entry_count_and_file_count_limits(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "many.zip",
        {
            "a.py": b"a = 1\n",
            "b.py": b"b = 2\n",
            "c.py": b"c = 3\n",
        },
    )

    with pytest.raises(ZipSecurityError, match="Archive size"):
        process_zip_archive(zip_path, config=ZipProcessorConfig(max_upload_bytes=10))

    with pytest.raises(ZipSecurityError, match="entries"):
        process_zip_archive(zip_path, config=ZipProcessorConfig(max_entries=2))

    with pytest.raises(ZipSecurityError, match="Python files"):
        process_zip_archive(zip_path, config=ZipProcessorConfig(max_py_files=2))


def test_oversized_single_py_in_zip_is_skipped_without_crashing(tmp_path: Path) -> None:
    zip_path = _make_zip(
        tmp_path / "mixed.zip",
        {
            "small.py": b"x = 1\n",
            "generated.py": b"x = 1\n" * 200,
        },
    )
    cfg = ZipProcessorConfig(max_single_file_bytes=50)
    result = process_zip_archive(zip_path, config=cfg)

    by_path = {f.file_path: f for f in result.python_files}
    assert by_path["small.py"].skipped_reason is None
    assert by_path["generated.py"].skipped_reason is not None
    assert "exceeds 50 byte limit" in by_path["generated.py"].skipped_reason


def test_corrupted_or_no_python_zip_raises_security_error(tmp_path: Path) -> None:
    bad_zip = tmp_path / "not_a_zip.zip"
    bad_zip.write_bytes(b"not valid zip bytes")
    with pytest.raises(ZipSecurityError, match="Invalid or corrupted ZIP"):
        process_zip_archive(bad_zip)

    no_py_zip = _make_zip(tmp_path / "docs_only.zip", {"README.md": b"hello"})
    with pytest.raises(ZipSecurityError, match="No Python"):
        process_zip_archive(no_py_zip)
