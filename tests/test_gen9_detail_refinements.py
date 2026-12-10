import json
from pathlib import Path
from engine.gen9_evolution_info import evolution_info
from ui.constants import TYPE_COLORS_GEN9, TYPE_COLORS_GEN8, TYPE_COLORS
from ui.gen9_detail_style import gen9_move_card_color
from ui.gen9_detail_style import SURFACE_RAISED

FAMILIES = json.loads((Path(__file__).resolve().parents[1] / 'data/journey_pokemon.json').read_text(encoding='utf-8'))

def test_muted_fill_preserves_badge_palette():
    before = TYPE_COLORS_GEN9.copy()
    for name, color in before.items():
        fill = gen9_move_card_color(name)
        assert fill != color
        for i in (1,3,5):
            assert min(int(color[i:i+2],16),int(SURFACE_RAISED[i:i+2],16)) <= int(fill[i:i+2],16) <= max(int(color[i:i+2],16),int(SURFACE_RAISED[i:i+2],16))
    assert TYPE_COLORS_GEN9 == before
    assert TYPE_COLORS_GEN8 is TYPE_COLORS

def test_evolution_guidance():
    assert evolution_info(FAMILIES, 'Varoom') == (True, [('Revavroom', 'Reach Lv. 40')])
    assert evolution_info(FAMILIES, 'Revavroom') == (True, [])
    assert evolution_info(FAMILIES, 'Wooper') == (True, [('Clodsire', 'Reach Lv. 20')])
    assert evolution_info(FAMILIES, 'Galarian Weezing') == (False, [])
    assert len(evolution_info(FAMILIES, 'Charcadet')[1]) == 2
    assert len(evolution_info(FAMILIES, 'Kirlia', 'Female')[1]) == 1
    assert len(evolution_info(FAMILIES, 'Kirlia', 'Male')[1]) == 2
    assert len(evolution_info(FAMILIES, 'Ralts')[1]) == 1
