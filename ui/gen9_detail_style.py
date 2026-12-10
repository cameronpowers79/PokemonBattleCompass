"""Gen IX detail-card fill; leave the source badge palette unchanged."""
from ui.constants import TYPE_COLORS_GEN9
SURFACE_RAISED = "#151B27"  # Match ui.theme.SURFACE_RAISED; no Flet dependency.


def gen9_move_card_color(move_type):
    color = TYPE_COLORS_GEN9.get(move_type)
    if color is None:
        return '#4B5563'
    # Blend the fill, not the whole control: text and badges remain opaque.
    return '#' + ''.join(f'{round(int(color[i:i+2], 16)*.55 + int(SURFACE_RAISED[i:i+2], 16)*.45):02X}'
                         for i in (1, 3, 5))
