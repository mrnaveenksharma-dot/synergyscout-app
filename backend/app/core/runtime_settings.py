"""Runtime settings: DB-backed overrides layered over ``.env`` settings.

The sourcing services read settings through :func:`get_settings`, which
returns a live proxy. Attribute reads resolve against an in-memory overlay
(populated from the ``app_settings`` table) first, then fall back to the
``.env``-based ``Settings`` object. Saving from the Settings UI updates both
the table and the overlay, so key/model changes apply to the next pipeline run
with no backend restart.
"""

import logging
import threading
from typing import Any

from app.core.config import Settings

logger = logging.getLogger(__name__)

#: In-memory override map: Settings field name -> value (or None to fall back).
_overlay: dict[str, str | None] = {}
_lock = threading.Lock()


def set_overlay(values: dict[str, str | None]) -> None:
    with _lock:
        _overlay.clear()
        _overlay.update({k: v for k, v in values.items() if v})


def update_overlay(key: str, value: str | None) -> None:
    with _lock:
        if value:
            _overlay[key] = value
        else:
            _overlay.pop(key, None)


def get_overlay() -> dict[str, str | None]:
    with _lock:
        return dict(_overlay)


async def load_overlay_from_db(session) -> None:
    """Load every ``app_settings`` row into the in-memory overlay.

    Called once at startup (and after a reset) so runtime overrides apply
    without a restart.
    """
    from sqlalchemy import select

    from app.models import AppSetting

    rows = (await session.execute(select(AppSetting))).scalars().all()
    set_overlay({row.key: row.value for row in rows})
    logger.info("loaded %d runtime setting(s) from DB", len(rows))


async def persist_override(session, key: str, value: str | None) -> None:
    """Upsert/delete one override row and reflect it in the overlay.

    A non-empty ``value`` creates or updates the row; ``None``/empty deletes it
    so the ``.env`` fallback applies again.
    """
    from sqlalchemy import select

    from app.models import AppSetting

    row = (await session.execute(select(AppSetting).where(AppSetting.key == key))).scalars().first()
    if value:
        if row is None:
            session.add(AppSetting(key=key, value=value))
        else:
            row.value = value
        update_overlay(key, value)
    elif row is not None:
        await session.delete(row)
        update_overlay(key, None)
    await session.flush()


class RuntimeSettings:
    """Live settings view: DB overlay wins, ``.env`` base is the fallback."""

    def __init__(self, base: Settings):
        object.__setattr__(self, "_base", base)

    def __getattr__(self, name: str) -> Any:
        # Only invoked when normal attribute lookup fails (name is not an
        # instance attribute), i.e. for every Settings field access.
        overlay = get_overlay()
        if name in overlay:
            return overlay[name]
        return getattr(object.__getattribute__(self, "_base"), name)

    def __setattr__(self, name: str, value: Any) -> None:
        """Allow setting any field, which is what tests do via monkeypatch.

        Declared explicitly so a type checker knows arbitrary names are
        assignable here; the class holds no declared fields of its own, so
        without this every ``settings.some_key = ...`` looks like an error.
        Note that an instance attribute set this way shadows the overlay for
        that name, since :meth:`__getattr__` only runs when lookup fails.
        """
        object.__setattr__(self, name, value)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"RuntimeSettings(base={self._base!r}, overlay={get_overlay()!r})"
