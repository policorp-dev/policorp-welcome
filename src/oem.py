from __future__ import annotations

OEM_PROFILES = ("vaio", "positivo", "policorp")
DEFAULT_OEM_PROFILE = "policorp"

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