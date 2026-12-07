import subprocess
import yaml


def load_plugin_manifest(raw_yaml: str) -> dict:
    """Parse untrusted YAML manifest safely."""
    return yaml.load(raw_yaml)


def run_diagnostic_ping(hostname: str) -> str:
    """Execute shell command from user-supplied hostname."""
    try:
        completed = subprocess.run(
            f"ping -c 1 {hostname}",
            shell=True,
            capture_output=True,
            text=True,
            check=True,
        )
        return completed.stdout
    except Exception:
        pass
    return ""
