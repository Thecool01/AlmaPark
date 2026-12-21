"""Render existing system notifications in the reader's current interface language."""
import re
from functools import lru_cache

from django.conf import settings
from django.utils.translation import gettext, gettext_noop, override

WELCOME = gettext_noop("Welcome to AlmaPark! Add parkings to favourites to be notified when spots become free.")
AVAILABLE = gettext_noop("A spot is free again at %(name)s!")
HELD = gettext_noop("Spot #%(number)s at %(name)s is held for you until %(time)s. "
                    "If you do not arrive by then, the reservation is cancelled automatically.")
CLOSED = gettext_noop("Spot #%(number)s at %(name)s is now marked as occupied, so your reservation is closed.")
NEAREST = gettext_noop("If it was not you, the nearest free spot is #%(number)s.")


@lru_cache(maxsize=1)
def _formats():
    # Existing rows contain formatted text, including translated text and reordered placeholders.
    formats = []
    for language, _ in settings.LANGUAGES:
        with override(language):
            for parts in [(WELCOME,), (AVAILABLE,), (HELD,), (CLOSED,), (CLOSED, NEAREST)]:
                source = gettext(parts[0])
                if len(parts) == 2:
                    source = gettext(CLOSED) + " " + gettext(NEAREST).replace("%(number)s", "%(other)s")
                pattern = re.escape(source)
                for field in ("name", "number", "time", "other"):
                    pattern = pattern.replace(re.escape(f"%({field})s"), f"(?P<{field}>.+?)")
                formats.append((re.compile(pattern), parts))
    return formats


def localized_message(message):
    for pattern, parts in _formats():
        match = pattern.fullmatch(message)
        if match:
            values = match.groupdict()
            result = gettext(parts[0]) % values
            if len(parts) == 2:
                result += " " + gettext(NEAREST) % {"number": values["other"]}
            return result
    return message
