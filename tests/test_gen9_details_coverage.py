import json
from pathlib import Path
from engine.team_coverage import team_coverage
from ui.asset_manifest import BUNDLED_ASSETS
from ui.constants import POKEMON_TYPES

ROOT = Path(__file__).resolve().parents[1]

def test_gen9_type_immunity_coverage_is_generation_specific():
    chart = json.loads((ROOT / 'data/type_chart.json').read_text())
    party = [{'Pokemon': 'Orthworm', 'Type1': 'Steel', 'Ability': 'Earth Eater'},
             {'Pokemon': 'Dachsbun', 'Type1': 'Fairy', 'Ability': 'Well-Baked Body'}]
    old = team_coverage(party, chart, [])
    new = team_coverage(party, chart, [], gen9=True)
    assert not old['defensive']['Ground']['has_immunity']
    assert not old['defensive']['Fire']['has_immunity']
    assert new['defensive']['Ground']['members'][0]['multiplier'] == 0
    assert new['defensive']['Fire']['members'][1]['multiplier'] == 0
    assert new['defensive']['Ground']['members'][1] == old['defensive']['Ground']['members'][1]


def test_gen9_badges_and_new_item_sprites_in_web_manifest():
    for name in POKEMON_TYPES:
        for suffix in ('', '-tera'):
            assert f'gen9_type_badges/{name.lower()}{suffix}.png' in BUNDLED_ASSETS
    for slug in ('ability-shield', 'booster-energy', 'clear-amulet', 'covert-cloak',
                 'loaded-dice', 'mirror-herb', 'punching-glove', 'adamant-crystal',
                 'griseous-core', 'lustrous-globe', 'leaders-crest'):
        assert f'raw/pokesprite/items/hold-item/{slug}.png' in BUNDLED_ASSETS
