import json
from collections import defaultdict
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id

DATA = Path(__file__).resolve().parents[1] / 'data'
GYMS = {'Katy': ('Cortondo Gym', 3, 'Bug', 'Teddiursa', 'Ursaring'),
        'Brassius': ('Artazon Gym', 3, 'Grass', 'Sudowoodo', 'Sudowoodo'),
        'Iono': ('Levincia Gym', 4, 'Electric', 'Mismagius', 'Mismagius'),
        'Kofu': ('Cascarrafa Gym', 3, 'Water', 'Crabominable', 'Crabominable'),
        'Larry': ('Medali Gym', 3, 'Normal', 'Staraptor', 'Staraptor'),
        'Ryme': ('Montenevera Gym', 4, 'Ghost', 'Toxtricity', 'Toxtricity'),
        'Tulip': ('Alfornada Gym', 4, 'Psychic', 'Florges', 'Florges'),
        'Grusha': ('Glaseado Gym', 4, 'Ice', 'Altaria', 'Altaria')}

def load(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))

def gyms():
    return [r for r in load('opponents.json') if r.get('Game') == 'Scarlet and Violet'
            and r['Trainer'] in GYMS and r['Battle'] == GYMS[r['Trainer']][0]]

def test_gym_battle_slots_and_aces():
    groups = defaultdict(list)
    for r in gyms():
        groups[r['Trainer'], r['BattleOrder']].append(r)
    assert len(groups) == 16
    for trainer, (_, count, tera, first_ace, second_ace) in GYMS.items():
        for order, size, ace in ((1, count, first_ace), (2, 5, second_ace)):
            team = sorted(groups[trainer, order], key=lambda r:r['Slot'])
            assert [r['Slot'] for r in team] == list(range(1,size+1))
            assert all(r['TeraType'] is None for r in team[:-1])
            assert team[-1]['TeraType'] == tera
            assert team[-1]['Pokemon'] == ace
            assert all(r['Level'] == 65 for r in team[:-1]) if order == 2 else True
            if order == 2:
                assert team[-1]['Level'] == 66

def test_shared_sv_game_filter():
    for r in gyms():
        assert matches_game(r, 'Scarlet') and matches_game(r, 'Violet')
        assert not matches_game(r, 'Sword') and not matches_game(r, 'Shield')
    assert not matches_game({'Game':'Sword and Shield'}, 'Violet')

def test_gym_reference_fields():
    moves = {m['Move']: m for m in load('moves.json')}
    abilities = load('abilities_registry_sv.json')['pokemon']
    stats = ('HP','ATK','DEF','SPA','SPD','SPE')
    for r in gyms():
        pid = 'oinkologne-female' if r['Pokemon'] == 'Oinkologne (Female)' else r['Pokemon'].lower()
        assert {k:r[k] for k in stats} == base_stats_for_id(pid, game='Violet')
        ab = abilities[pid]
        assert r['Ability'] in ab['normal'] + [ab['hidden']]
        for i in range(1,5):
            k=f'Move{i}'
            m=moves[r[k]] if r[k] else {'Type':None,'Category':None,'Power':0,'Accuracy':100}
            for f in ('Type','Category','Power','Accuracy'):
                assert r[k+f] == m[f]

def test_trainer_specific_moves_preserved():
    rows = gyms()
    assert any(r['Pokemon']=='Ursaring' and r['Move1']=='Fury Cutter' for r in rows)
    assert sum(r['Pokemon']=='Crabominable' and r['Move1']=='Crabhammer' for r in rows)==2
    assert any(r['Pokemon']=='Electrode' and r['Move2']=='Magnet Rise' for r in rows)
