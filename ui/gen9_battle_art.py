"""Form-preserving filename candidates for the local Gen IX artwork set."""
from pathlib import Path
from engine.pokemon_identity import resolve_pokemon_id

PARADOX = frozenset(('great tusk','scream tail','brute bonnet','flutter mane','slither wing','sandy shocks','roaring moon','iron treads','iron bundle','iron hands','iron jugulis','iron moth','iron thorns','iron valiant'))


def battle_art_candidates(name, *, gender=None):
    key = name.strip().casefold()
    if key.endswith(' starmobile') or key in PARADOX:
        return (key.replace(' ', '_') + '-texture.png', key.replace(' ', '-') + '-texture.png')
    identity = resolve_pokemon_id(name, gender=gender, game='Violet')
    if not identity:
        return ()
    if identity.startswith(('tauros-paldea-', 'tauros_paldea_')):
        stem = identity.removesuffix('-breed').replace('-', '_')
        return (stem + '-texture.png', stem.replace('_', '-') + '-texture.png')
    if identity.startswith('oricorio-'):
        form = identity.removeprefix('oricorio-')
        return (f'oricorio_{form.replace("-", "_")}-texture.png', f'oricorio-{form}-texture.png') + (('oricorio-texture.png',) if form == 'baile' else ())
    if identity in {'oinkologne-female','indeedee-female','meowstic-female'}:
        species = identity.removesuffix('-female')
        return (f'{identity}-texture.png', f'female/{species}-texture.png')
    if identity == "oinkologne-male":
        return ("oinkologne-male-texture.png", "oinkologne-texture.png")
    if identity.startswith(('lycanroc-', 'oinkologne-', 'squawkabilly-')):
        return (identity + '-texture.png', identity.replace('-', '_') + '-texture.png')
    return ()  # shared My Team artwork resolver owns ordinary species

VERSIONED_TRAINERS = frozenset(('clavell','eri','giacomo','mela','nemona','ortega'))


def trainer_art_candidates(name, game):
    slug = name.strip().casefold().replace(' ', '-')
    if slug == 'cassiopeia':
        slug = 'penny'
    if slug in VERSIONED_TRAINERS:
        return (f'{slug}-{game.casefold()}-texture.png',)
    return (f'{slug}-texture.png',)


def special_art_paths(name, *, form=None, nature=None):
    """Return exact-form stems for Gen IX and VIII, or None for ordinary species."""
    from engine.pokemon_identity import form_from_nature
    import re
    key = re.sub(r'[^a-z0-9]+', ' ', name.casefold()).strip()
    base, _, suffix = key.partition(' ')
    if base not in {'lycanroc', 'toxtricity', 'sawsbuck', 'deerling'}:
        return None
    variant = str(form or suffix).casefold().replace('-', ' ').replace('_', ' ').removesuffix(' form').strip()
    if base == 'toxtricity':
        variant = variant or (form_from_nature(nature) or 'Amped').casefold()
        if variant == 'amped':
            return ('toxtricity-amped', 'toxtricity_amped'), ('toxtricity-amped', 'toxtricity'), ('toxtricity', 'toxtricity-amped')
        if variant in {'low key','lowkey'}:
            return ('toxtricity-lowkey','toxtricity-low-key','toxtricity_low_key'), ('toxtricity-lowkey','toxtricity-low-key'), ('toxtricity-low-key','toxtricity-lowkey')
    elif base == 'lycanroc':
        variant = variant or 'midday'
        if variant in {'midday','midnight','dusk'}:
            stem = f'{base}-{variant}'
            return (stem.replace('-', '_'), stem), (stem, base) if variant == 'midday' else (stem,), (base, stem) if variant == 'midday' else (stem,)
    else:
        variant = variant or 'spring'
        if variant == "autumnal":
            variant = "autumn"
        if variant in {'spring','summer','autumn','winter'}:
            stem = f'{base}-{variant}'
            return (stem,), (stem, base) if variant == 'spring' else (stem,), (base, stem) if variant == 'spring' else (stem,)
    return (), (), ()  # unknown explicit form: never substitute a different one


def special_art_path(name, gen9, gen8, exists, *, form=None, nature=None):
    stems = special_art_paths(name, form=form, nature=nature)
    if stems is None:
        return None
    for directory, names, suffix in ((gen9, stems[0], '-texture'), (gen8, stems[1], '-texture'), (gen9, stems[0], ''), (gen8, stems[2], '')):
        for stem in names:
            candidate = directory / f'{stem}{suffix}.png'
            if exists(candidate):
                return candidate
    return None


def gen9_texture_path(root, candidates, exists, *, gender=None):
    directories = (root / 'female', root) if str(gender or '').casefold() == 'female' else (root,)
    for directory in directories:
        for filename in candidates:
            candidate = directory / filename
            if exists(candidate):
                return candidate
    return None


def resolve_artwork(name: str, *, gender: str | None = None, nature: str | None = None, held_item: str | None = None, form: str | None = None, gen9_root: Path, gen8_root: Path, exists) -> Path | None:
    """Prefer Gen IX HOME artwork; reuse established Gen VIII form-aware lookup.

    Never ask Gen VIII's identity resolver to validate a newly introduced species.
    """
    from ui.rendering import slugify_pokemon_name, get_sprite_path
    if not name.strip():
        return None
    if special_art_paths(name, form=form, nature=nature) is not None:
        return special_art_path(name, gen9_root, gen8_root, exists, form=form, nature=nature)
    # Distinct gender forms must never fall back to the other gender.
    identity = resolve_pokemon_id(name, gender=gender, game="Violet")
    if identity in {"indeedee-female", "indeedee-male", "meowstic-female", "meowstic-male", "oinkologne-female", "oinkologne-male"}:
        species, sex = identity.rsplit("-", 1)
        relative = f"female/{species}" if sex == "female" else species
        for directory, stems, suffix in ((gen9_root, (relative, identity), "-texture"), (gen8_root, (relative, identity), "-texture"), (gen9_root, (relative, identity), ""), (gen8_root, (relative, identity), "")):
            for stem in stems:
                candidate = directory / f"{stem}{suffix}.png"
                if exists(candidate):
                    return candidate
        return None
    form_candidates = battle_art_candidates(name, gender=gender)
    if form_candidates:
        candidate = gen9_texture_path(gen9_root, form_candidates, exists, gender=gender)
        if candidate:
            return candidate
        if name.endswith(" Starmobile") or "(" in name:
            return None
    slug = slugify_pokemon_name(name.strip())
    regional_prefixes = {'galarian': 'galar', 'alolan': 'alola', 'hisuian': 'hisui', 'paldean': 'paldea', 'kantonian': '', 'johtonian': '', 'hoennian': '', 'unovan': ''}
    first, _, rest = name.strip().partition(' ')
    if first.casefold() in regional_prefixes and rest:
        suffix = regional_prefixes[first.casefold()]
        slug = slugify_pokemon_name(rest) + (f'-{suffix}' if suffix else '')
    if name.strip().casefold() == 'wooper':
        slug = 'wooper-paldea'
    candidate = gen9_texture_path(gen9_root, (f'{slug}-texture.png',), exists, gender=gender)
    if candidate:
        return candidate
    # Explicit regions must never fall back to a different regional form.
    if first.casefold() in regional_prefixes or name.strip().casefold() == 'wooper':
        for suffix in ('-texture', ''):
            candidate = gen8_root / f'{slug}{suffix}.png'
            if exists(candidate):
                return candidate
        return None
    # Bare SV Weezing and Meowth refer to their original forms, not Galar.
    fallback_name = {'weezing': 'Kantonian Weezing', 'meowth': 'Kantonian Meowth',
                     'slowpoke': 'Kantonian Slowpoke', 'slowbro': 'Kantonian Slowbro',
                     'slowking': 'Johtonian Slowking'}.get(name.strip().casefold(), name)
    if first.casefold() in {'hisuian', 'paldean'}:
        return None  # never show an unrelated Gen VIII form
    return get_sprite_path(fallback_name, gender=gender, nature=nature,
                           held_item=held_item, use_texture=True, sprite_dir=gen8_root)

