"""Compile editable Django .po files without system gettext (requires polib)."""
from pathlib import Path
import polib
root = Path(__file__).resolve().parent.parent
for path in sorted((root / "locale").glob("*/LC_MESSAGES/django.po")):
    polib.pofile(str(path)).save_as_mofile(str(path.with_suffix(".mo")))
    print(f"Compiled {path.relative_to(root)}")
