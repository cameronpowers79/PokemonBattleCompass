"""Regression checks for shared SV artwork resolution and opponent form metadata."""
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from ui.gen9_battle_art import resolve_artwork, trainer_art_candidates


@pytest.fixture
def art(tmp_path):
    gen9 = tmp_path / 'pokemon-gen9'
    gen8 = tmp_path / 'pokemon-gen8' / 'regular'
    def create(directory, *names):
        for name in names:
            p = directory / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
    create(gen9, 'lycanroc_midday-texture.png', 'lycanroc_midnight-texture.png',
           'lycanroc_dusk-texture.png', 'sawsbuck-autumn-texture.png',
           'sawsbuck-spring-texture.png', 'murkrow-texture.png',
           'female/murkrow-texture.png', 'oinkologne-texture.png',
           'female/oinkologne-texture.png', 'honchkrow-texture.png')
    create(gen8, 'toxtricity-amped-texture.png', 'toxtricity-lowkey-texture.png',
           'toxtricity.png', 'toxtricity-low-key.png', 'lycanroc.png',
           'lycanroc-midnight.png', 'female/indeedee-texture.png', 'indeedee-texture.png')
    def resolve(name, **kwargs):
        return resolve_artwork(name, gen9_root=gen9, gen8_root=gen8,
                               exists=Path.is_file, **kwargs)
    return SimpleNamespace(gen9=gen9, gen8=gen8, resolve=resolve)


@pytest.mark.parametrize('trainer', ['Clavell','Eri','Giacomo','Mela','Nemona','Ortega'])
@pytest.mark.parametrize('game', ['Scarlet','Violet'])
def test_version_specific_portrait(trainer, game):
    assert trainer_art_candidates(trainer,game) == (f'{trainer.lower()}-{game.lower()}-texture.png',)


@pytest.mark.parametrize('trainer,filename',[('Atticus','atticus'),('AI Sada','ai-sada'),('AI Turo','ai-turo'),('Penny','penny'),('Cassiopeia','penny'),('Larry','larry')])
def test_shared_portraits(trainer,filename):
    for game in ('Scarlet','Violet'):
        assert trainer_art_candidates(trainer,game) == (filename+'-texture.png',)


@pytest.mark.parametrize('name,kwargs,folder,filename',[
    ('Lycanroc',{},'gen9','lycanroc_midday-texture.png'),
    ('Lycanroc',{'form':'Midday'},'gen9','lycanroc_midday-texture.png'),
    ('Lycanroc (Midnight)',{},'gen9','lycanroc_midnight-texture.png'),
    ('Lycanroc (Dusk)',{},'gen9','lycanroc_dusk-texture.png'),
    ('Sawsbuck',{'form':'Autumn'},'gen9','sawsbuck-autumn-texture.png'),
    ('Toxtricity',{},'gen8','toxtricity-amped-texture.png'),
    ('Toxtricity',{'nature':'Modest'},'gen8','toxtricity-lowkey-texture.png'),
    ('Toxtricity',{'form':'Low Key','nature':'Adamant'},'gen8','toxtricity-lowkey-texture.png'),
    ('Toxtricity (Low Key)',{},'gen8','toxtricity-lowkey-texture.png'),
    ('Murkrow',{'gender':'Female'},'gen9','female/murkrow-texture.png'),
    ('Murkrow',{'gender':'Male'},'gen9','murkrow-texture.png'),
    ('Honchkrow',{'gender':'Female'},'gen9','honchkrow-texture.png'),
    ('Oinkologne (Male)',{},'gen9','oinkologne-texture.png'),
    ('Oinkologne (Female)',{},'gen9','female/oinkologne-texture.png'),
    ('Indeedee Female',{},'gen8','female/indeedee-texture.png'),
])
def test_resolved_texture(art,name,kwargs,folder,filename):
    assert art.resolve(name, **kwargs) == getattr(art,folder)/filename


def test_exact_form_fallbacks_never_borrow_other_form(art):
    (art.gen8/'toxtricity-lowkey-texture.png').unlink()
    assert art.resolve('Toxtricity',form='Low Key') == art.gen8/'toxtricity-low-key.png'
    (art.gen8/'toxtricity-low-key.png').unlink()
    assert art.resolve('Toxtricity',form='Low Key') is None
    (art.gen9/'lycanroc_midday-texture.png').unlink()
    assert art.resolve('Lycanroc',form='Midday') == art.gen8/'lycanroc.png'
    (art.gen9/'sawsbuck-autumn-texture.png').unlink()
    assert art.resolve('Sawsbuck',form='Autumn') is None


def test_opponent_metadata_preserves_existing_names_and_has_correct_forms(art):
    rows=json.loads((Path(__file__).resolve().parents[1]/'data/opponents.json').read_text())
    expected={('Ryme','Toxtricity'):('Low Key',art.gen8/'toxtricity-lowkey-texture.png'),
              ('Nemona','Lycanroc'):('Midday',art.gen9/'lycanroc_midday-texture.png'),
              ('Tyme','Lycanroc'):('Midday',art.gen9/'lycanroc_midday-texture.png'),
              ('Miriam','Sawsbuck'):('Autumn',art.gen9/'sawsbuck-autumn-texture.png')}
    affected=[r for r in rows if (r['Trainer'],r['Pokemon']) in expected and r.get('Game')=='Scarlet and Violet']
    assert len(affected)==8
    for row in affected:
        form,path=expected[row['Trainer'],row['Pokemon']]
        assert row['Form']==form
        assert art.resolve(row['Pokemon'],form=row['Form'])==path


def test_view_selects_correct_versioned_trainer_path(monkeypatch, tmp_path):
    from tests.test_phase3c1_battle_selection import BattleCompassView
    g9=tmp_path/'raw/pokesprite/pokemon-gen9';g9.mkdir(parents=True)
    for game in ('scarlet','violet'):
        (g9/f'nemona-{game}-texture.png').touch()
    monkeypatch.setitem(BattleCompassView._trainer_asset.__globals__,'ASSETS_DIR',tmp_path)
    view=BattleCompassView.__new__(BattleCompassView)
    for game in ('Scarlet','Violet'):
        view.app_state=SimpleNamespace(game=game)
        assert view._trainer_asset('Nemona') == f'raw/pokesprite/pokemon-gen9/nemona-{game.lower()}-texture.png'
    (g9/'nemona-violet-texture.png').unlink()
    assert view._trainer_asset('Nemona') == ''


def test_view_resolves_opponent_form_from_existing_gen8_texture(monkeypatch, tmp_path):
    from tests.test_phase3c1_battle_selection import BattleCompassView
    import ui.constants
    root=tmp_path/'raw/pokesprite/pokemon-gen8/regular'
    root.mkdir(parents=True)
    (root/'toxtricity-lowkey-texture.png').touch()
    monkeypatch.setitem(BattleCompassView._pokemon_asset.__globals__,'ASSETS_DIR',tmp_path)
    monkeypatch.setattr(ui.constants,'SPRITE_DIR',root)
    view=BattleCompassView.__new__(BattleCompassView)
    view.app_state=SimpleNamespace(game='Violet')
    assert view._pokemon_asset('Toxtricity',form='Low Key',use_texture=True) == 'raw/pokesprite/pokemon-gen8/regular/toxtricity-lowkey-texture.png'
    assert view._pokemon_asset('Toxtricity',form='Amped',use_texture=True) == ''
