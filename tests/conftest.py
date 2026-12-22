"""Test configuration. Hypothesis runs derandomised: no random examples anywhere, and GUI settings stay out of
the user's own."""

import pytest

try:
    from hypothesis import settings
except ImportError:  # the property tests then fail to import, which reports the missing dependency
    pass
else:
    # deadline=None: a timing-based failure would make the suite depend on machine speed.
    settings.register_profile("stitchroute", derandomize=True, database=None, deadline=None)
    settings.load_profile("stitchroute")


@pytest.fixture(autouse=True)
def _user_settings_in_a_temporary_folder(tmp_path_factory):
    """GUI settings (the favourite flosses) go to a folder of the test's own, never the user's settings."""
    try:
        from PySide6.QtCore import QSettings
    except ImportError:
        yield
        return
    folder = tmp_path_factory.mktemp("settings")
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(folder))
    yield
