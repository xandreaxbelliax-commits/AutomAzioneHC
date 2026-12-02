"""Small, UI-independent helpers for docking the two movable toolbars."""


CHROME_LOCATIONS = (
    'alto', 'basso', 'sinistra', 'destra',
    'dock_alto', 'dock_basso', 'dock_sinistra', 'dock_destra',
    'tab_items', 'tab_tools',
)


def chrome_dock_locations(_name=None):
    """Return the same interchangeable docking positions for every toolbar."""
    return CHROME_LOCATIONS


def chrome_is_horizontal(location):
    """Whether a toolbar should use its horizontal layout at this location."""
    return location in ('alto', 'basso', 'dock_alto', 'dock_basso')


def root_edge_target(x, y, bounds, snap=56):
    """Return a nearby root edge, preferring the closest edge inside snap."""
    left, top, width, height = bounds
    right, bottom = left + width, top + height
    distances = (
        (abs(y - top), 'alto'),
        (abs(y - bottom), 'basso'),
        (abs(x - left), 'sinistra'),
        (abs(x - right), 'destra'),
    )
    distance, target = min(distances, key=lambda entry: entry[0])
    if distance > snap or not (left - snap <= x <= right + snap and top - snap <= y <= bottom + snap):
        return None
    return target


def panel_dock_edge_target(x, y, bounds, snap=56):
    """Resolve a panel-dock edge; the center remains available for tab drops."""
    left, top, width, height = bounds
    right, bottom = left + width, top + height
    if not (left - snap // 2 <= x <= right + snap // 2 and
            top - snap // 2 <= y <= bottom + snap // 2):
        return None
    if top - snap // 2 <= y < top + snap:
        return 'dock_alto'
    if bottom - snap // 2 < y <= bottom + snap // 2:
        return 'dock_basso'
    side_zone = max(96, min(180, width // 3))
    if left - snap // 2 <= x < left + side_zone:
        return 'dock_sinistra'
    if right - side_zone < x <= right + snap // 2:
        return 'dock_destra'
    return None
