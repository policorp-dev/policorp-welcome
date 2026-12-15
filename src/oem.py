from __future__ import annotations

import subprocess
from pathlib import Path

OEM_PROFILES = ("vaio", "positivo", "policorp")
DEFAULT_OEM_PROFILE = "policorp"
PASSWORD_STATUS_MARKER = Path("/opt/.setted-pass")
RECOVERY_ISO_INFO = Path("/etc/.iso.info")

_COMPANY_NAMES = {
    "vaio": "VAIO",
    "positivo": "Positivo Tecnologia SA",
    "policorp": "Policorp Tecnologia Ltda",
}


def normalize_oem_profile(profile: str) -> str:
    normalized = profile.strip().lower()
    if normalized not in OEM_PROFILES:
        raise ValueError(f"unknown OEM profile: {profile}")
    return normalized


def company_name_for_profile(profile: str | None) -> str:
    normalized = profile.strip().lower() if profile else DEFAULT_OEM_PROFILE
    return _COMPANY_NAMES.get(normalized, _COMPANY_NAMES[DEFAULT_OEM_PROFILE])


def detect_oem_profile() -> str:
    output = _run_detection_command(["dpkg", "-l"])
    if output is None:
        return DEFAULT_OEM_PROFILE
    if "oem-vaio" in output:
        return "vaio"
    if "oem-positivo" in output:
        return "positivo"
    return DEFAULT_OEM_PROFILE


def _run_detection_command(command: list[str]) -> str | None:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            check=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return result.stdout


def has_recovery_partition() -> bool:
    output = _run_detection_command(["lsblk", "-f"])
    if output is None:
        return False
    return any(
        len(columns) >= 4 and "recover" in columns[3]
        for line in output.splitlines()[1:]
        if (columns := line.split())
    )


def has_installed_oem_package() -> bool:
    output = _run_detection_command(["dpkg", "-l"])
    if output is None:
        return False
    return any(
        len(columns) >= 2 and columns[0] == "ii" and "oem" in columns[1]
        for line in output.splitlines()
        if (columns := line.split())
    )


def recovery_conditions_met() -> bool:
    return (
        has_recovery_partition()
        and has_installed_oem_package()
        and RECOVERY_ISO_INFO.exists()
    )