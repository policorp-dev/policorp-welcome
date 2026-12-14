from __future__ import annotations

import gettext
import locale
from pathlib import Path


APP_DOMAIN = "policorp-linux-welcome"
_LOCALE_DIRECTORIES = (
    Path(__file__).resolve().parents[1] / "locale",
    Path("/usr/share/locale"),
)


def _load_translation() -> tuple[gettext.NullTranslations, Path]:
    for locale_directory in _LOCALE_DIRECTORIES:
        if gettext.find(APP_DOMAIN, localedir=str(locale_directory), all=True):
            translation = gettext.translation(
                APP_DOMAIN, localedir=str(locale_directory), fallback=True
            )
            return translation, locale_directory
    return gettext.NullTranslations(), _LOCALE_DIRECTORIES[-1]


_translation, _locale_directory = _load_translation()
locale.bindtextdomain(APP_DOMAIN, str(_locale_directory))
locale.bind_textdomain_codeset(APP_DOMAIN, "UTF-8")
_ = _translation.gettext