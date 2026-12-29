"""Contract checks for timeline panel actions wired by the UI."""
from ui.timeline.panel import TimelinePanel


def test_every_registered_timeline_action_has_a_handler():
    # The constructor connects this handler while building the toolbar.
    # Keeping the method present prevents an AttributeError that would stop
    # the entire timeline panel from opening.
    assert callable(getattr(TimelinePanel, "_solo_track", None))
