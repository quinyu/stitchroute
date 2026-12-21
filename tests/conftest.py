"""Test configuration. Hypothesis runs derandomised: no random examples anywhere."""

try:
    from hypothesis import settings
except ImportError:  # the property tests then fail to import, which reports the missing dependency
    pass
else:
    # deadline=None: a timing-based failure would make the suite depend on machine speed.
    settings.register_profile("stitchroute", derandomize=True, database=None, deadline=None)
    settings.load_profile("stitchroute")
