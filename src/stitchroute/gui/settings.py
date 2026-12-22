"""The user's settings, kept between sessions: an INI file in the user's settings folder, on every system.

Only the favourite flosses so far (amendment 15); they belong to the stitcher, not to a project.
"""

from __future__ import annotations

from PySide6.QtCore import QSettings

from stitchroute.flosses import Favourites

FAVOURITES_KEY = "flosses/favourites"


def app_settings() -> QSettings:
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "stitchroute", "stitchroute")


def load_favourites() -> Favourites:
    value = app_settings().value(FAVOURITES_KEY, [])
    keys = [value] if isinstance(value, str) else list(value or [])
    return Favourites(str(key) for key in keys)


def save_favourites(favourites: Favourites) -> None:
    settings = app_settings()
    settings.setValue(FAVOURITES_KEY, list(favourites))
    settings.sync()


__all__ = ["FAVOURITES_KEY", "app_settings", "load_favourites", "save_favourites"]
