import json
from pathlib import Path
from engine.generation_references import ability_descriptions, modeled_items, move_references

DATA = Path(__file__).resolve().parents[1] / 'data'

def read(name):
    return json.loads((DATA / (name + '.json')).read_text(encoding='utf-8'))


def test_ability_descriptions_cover_current_paldea_catalog_and_opponents():
    required = {a for entry in read('abilities_registry_sv')['pokemon'].values()
                for a in [*entry['normal'], entry.get('hidden')] if a}
    required |= {row['Ability'] for row in read('opponents')
                 if row['Game'] in ('Scarlet', 'Violet', 'Scarlet and Violet')}
    violet = ability_descriptions('Violet')
    assert required <= violet.keys()
    assert violet == ability_descriptions('Scarlet')
    assert 'snow' in violet['Snow Warning'].lower()
    assert 'once per switch-in' in violet['Protean']
    assert ability_descriptions('Sword') == {r['Ability']: r['Description'] for r in read('ability_descriptions_swsh')}
    assert ability_descriptions('Shield') == ability_descriptions('Sword')


def test_move_reference_overrides_do_not_mutate_shared_records():
    raw = read('moves')
    sv = {r['Move']: r for r in move_references('Violet', raw)}
    assert sv == {r['Move']: r for r in move_references('Scarlet', raw)}
    # Shared multistrike range metadata is derived for both families;
    # the raw registry must remain identical and all other fields preserved.
    sword = move_references('Sword', raw)
    assert sword == move_references('Shield', raw)
    assert raw == read('moves')
    assert [{k: v for k, v in r.items() if k not in {'MinHits', 'MaxHits'}} for r in sword] == raw
    expected = read('move_reference_overrides_sv')
    for r, projected in zip(raw, sword):
        assert sv[r['Move']] == {**projected, **expected.get(r['Move'], {})}
    assert sv['Counter']['Priority'] == -5
    assert sv['Chilly Reception']['Priority'] == -6
    assert sv['Ruination']['Power'] == sv['Comeuppance']['Power'] == 0
    assert [sv[n]['Power'] for n in ('Grassy Glide', 'Glacial Lance', 'Wicked Blow')] == [55, 120, 75]


def test_sv_item_filter_excludes_unavailable_items_and_includes_only_modeled_additions():
    raw = read('items')
    allowed = set(read('item_validation_sv')) | {'None'}
    for game in ('Scarlet', 'Violet'):
        rows = modeled_items(game, raw)
        assert rows == [r for r in raw if r['Item'] in allowed] + read('item_reference_additions_sv')
        assert {r['Item'] for r in raw} - {r['Item'] for r in rows} == {
            'Odd Incense', 'Rock Incense', 'Rose Incense', 'Sea Incense', 'Wave Incense'}
        assert 'Eviolite' in {r['Item'] for r in rows}
        assert {'Loaded Dice', 'Punching Glove'} <= {r['Item'] for r in rows}
        assert 'Booster Energy' not in {r['Item'] for r in rows}
    assert modeled_items('Sword', raw) == modeled_items('Shield', raw) == raw == read('items')


def test_complete_supplemental_policy_and_description_coverage():
    from engine.gen9_data import load_sv_catalogs
    from engine.gen9_editor_validation import move_verified
    raw = read('pokemon_battle_extra_sv')
    policy = read('supplemental_move_policy_sv')
    moves = {r['Move']: r for r in move_references('Violet')}
    catalog = load_sv_catalogs(DATA, include_supplemental=True, known_moves=set(moves))
    assert len(catalog['base_stats']) == len(catalog['abilities']['pokemon']) == len(catalog['learnsets']['pokemon']) == 794
    required = {a for entry in catalog['abilities']['pokemon'].values()
                for a in [*entry['normal'], entry.get('hidden')] if a}
    assert required <= ability_descriptions('Violet').keys()
    assert len(required) == 263
    for original, ids in raw['unmodeled_move_candidates'].items():
        name = policy['aliases'].get(original, original)
        for ident in ids:
            methods = catalog['learnsets']['pokemon'][ident]['moves'][name]
            if name in policy['excluded_dlc']:
                assert name not in moves
                assert not any(m['supported_for_validation'] or m['supported_for_strategy'] for m in methods)
            else:
                assert name in moves
                assert any(m['supported_for_validation'] for m in methods)
                assert any(m['supported_for_strategy'] for m in methods) == (name in policy['validation_and_strategy'])
    assert move_verified({'Pokemon':'Galarian Weezing'}, 'Strange Steam', catalog['learnsets']['pokemon'])
    assert 'Forest’s Curse' not in catalog['learnsets']['pokemon']['phantump']['moves']
    assert moves['Beak Blast']['Priority'] == -3
    assert moves['Tail Glow']['SpAStageChange'] == 3
    assert moves['Victory Dance']['SpeStageChange'] == 1
    assert moves['Hydro Steam']['Power'] == moves['Psyblade']['Power'] == 80
    assert not set(r['Move'] for r in read('move_reference_additions_sv')) & {r['Move'] for r in move_references('Sword')}
    for row in catalog['learnsets']['pokemon'].values():
        for methods in row['moves'].values():
            for m in methods:
                if m['method']=='egg' or m['availability'].startswith('dlc_'):
                    assert not m['supported_for_validation'] and not m['supported_for_strategy']
