"""Translations: every string the user sees goes through _()."""
import gettext
from pathlib import Path

LOCALE_DIR = Path(__file__).resolve().parent / "locale"

_ = gettext.translation("gearbox", localedir=LOCALE_DIR, fallback=True).gettext
