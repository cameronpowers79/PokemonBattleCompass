from pathlib import Path
import csv,json,re,unicodedata,collections,argparse
ROOT=Path(__file__).resolve().parents[1]

def norm(v):
 s=unicodedata.normalize('NFKD',str(v or '')).encode('ascii','ignore').decode().lower().replace('♀','female').replace('♂','male')
 return re.sub(r'[^a-z0-9]+','',s)

def roots(raw):
 s=norm(raw)
 if s.startswith('paldeanwooper') or s=='wooperpaldea':return 'wooper'
 if s.startswith('squawkabilly'):return 'squawkabilly'
 if s.startswith('oinkologne'):return 'oinkologne'
 if s.startswith('indeedee'):return 'indeedee'
 if s.startswith('palafin'):return 'palafin'
 if s.startswith('taurospaldea'):return 'tauros'
 return s

def load(path):return json.loads(path.read_text(encoding='utf-8'))

def run(project, out, roster):
 data=project/'data'
 required=('pokemon_base_stats_sv.json','abilities_registry_sv.json','learnsets_sv.json','journey_pokemon.json','pokemon_base_stats_swsh.json')
 for p in required:
  if not (data/p).is_file():raise FileNotFoundError(f'Missing required data file {data/p}')
 names=[line.strip().split(',',1)[1] for line in roster.read_text(encoding='utf8').splitlines()[1:] if line.strip()]
 if len(names)!=400 or len(set(map(norm,names)))!=400:raise ValueError('Canonical roster must contain 400 unique entries')
 stats=load(data/required[0]);abilities=load(data/required[1])['pokemon'];learnsets=load(data/required[2])['pokemon'];journeys=load(data/required[3]);swsh=load(data/required[4]);
 all_stats=collections.defaultdict(list)
 for x in swsh:all_stats[roots(x['pokemon_id'])].append(x['pokemon_id'])
 for x in stats:all_stats[roots(x['pokemon_id'])].append(x['pokemon_id'])
 ability_ids=collections.defaultdict(list)
 for k in abilities:ability_ids[roots(k)].append(k)
 learn_ids=collections.defaultdict(list)
 for k in learnsets:learn_ids[roots(k)].append(k)
 swsh_ids={roots(x['pokemon_id']) for x in swsh}
 # Journey plans use final evolution as record id, with intermediate evolution species
 # represented in acquire_as and evolution_steps. Do not count final evolved members as missing.
 journey_index=collections.defaultdict(set)
 for rec in journeys:
  game=rec.get('Game')
  relevant=('Scarlet' in str(game) or 'Violet' in str(game))
  if not relevant:continue
  related=[rec.get('pokemon'),rec.get('acquire_as'),rec.get('id'),rec.get('marker_pokemon')]
  for ev in rec.get('evolution_steps',[]):
   related.extend([ev.get('from'),ev.get('to')])
  for name in related:
   if name:journey_index[roots(name)].add(str(rec.get('id')))
 rows=[]
 for number,name in enumerate(names,1):
  key=roots(name)
  st=all_stats[key];ab=ability_ids[key];ls=learn_ids[key];jr=sorted(journey_index[key])
  move_count=sum(len(learnsets[k].get('moves',{})) for k in ls)
  tm_count=sum(sum(any(z.get('method','').lower()=='tm' for z in entries) for entries in learnsets[k].get('moves',{}).values()) for k in ls)
  if not st or not ab or not ls:status='MISSING_REFERENCE_DATA'
  elif not jr:status='MISSING_JOURNEY_PLAN'
  else:status='PRESENT_COMPLETENESS_UNVERIFIED'
  rows.append({'paldea_dex':number,'species':name.replace('_',' '),'generation_group':'Paldean regional form' if key=='wooper' else ('New Gen IX' if number>=376 or key in NEW_GEN9 else 'Returning'),'status':status,'stats_present':bool(st),'abilities_present':bool(ab),'learnsets_present':bool(ls),'journey_family_plan_present':bool(jr),'learnset_move_count':move_count,'tm_move_count':tm_count,'learnset_completeness':'NOT_CERTIFIED' if ls else 'MISSING','swsh_stats_match':'YES' if key in swsh_ids else 'NO','stats_ids':';'.join(st),'ability_ids':';'.join(ab),'learnset_ids':';'.join(ls),'journey_plan_ids':';'.join(jr)})
 out.mkdir(parents=True,exist_ok=True)
 with (out/'paldea_coverage.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 summary=collections.Counter(r['status'] for r in rows)
 missing=[r for r in rows if r['status']!='PRESENT_COMPLETENESS_UNVERIFIED']
 with (out/'paldea_missing_priority.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(missing)
 form_reviews=['Paldean Tauros: Combat, Blaze, Aqua','Paldean Wooper: regional form','Squawkabilly: four plumage forms','Oinkologne: male/female','Palafin: Zero/Hero','Tatsugiri: other forms deliberately deferred','Vivillon/Flabebe family: cosmetic variants deliberately deferred']
 missing_form=[]
 for family,expected in {'tauros':['tauros_paldea_combat','tauros_paldea_blaze','tauros_paldea_aqua'],'wooper':['wooper-paldea'],'squawkabilly':['squawkabilly-green','squawkabilly-blue','squawkabilly-yellow','squawkabilly-white'],'oinkologne':['oinkologne-male','oinkologne-female'],'palafin':['palafin','palafin-hero']}.items():
  for ident in expected:
   if ident not in [x['pokemon_id'] for x in stats] and ident not in [x['pokemon_id'] for x in swsh]:missing_form.append(ident)
 def section(seq):return '\n'.join(f'- #{r["paldea_dex"]:03d} {r["species"]} ({"stats" if not r["stats_present"] else "abilities" if not r["abilities_present"] else "learnsets" if not r["learnsets_present"] else "journey"})' for r in seq)
 doc=f'''# Gen IX Paldea species coverage — read-only audit\n\nCanonical reference: original 400-entry Paldea Pokédex (not DLC). Names and order cross-checked with Serebii and Tall Grass.\n\n## Summary\n\n- Total base Paldea roster: {len(rows)}\n- Reference data + family acquisition plan present: {summary['PRESENT_COMPLETENESS_UNVERIFIED']}\n- Missing one or more reference catalogs: {summary['MISSING_REFERENCE_DATA']}\n- Reference catalogs present, Journey plan absent: {summary['MISSING_JOURNEY_PLAN']}\n- Learnset complete/verified: **NOT ASSESSED**. A record's existence or move count does not certify completeness.\n- Galar base-stat match is only a diagnostic, not validation of Gen IX moves, abilities, or availability.\n- No asset folder was supplied, so image coverage is **NOT ASSESSED**.\n- Danger/traversal verification and capture-penalty UI are **NOT ASSESSED** here.\n\n## Required mechanical form follow-ups\n\n{chr(10).join('- '+v for v in form_reviews)}\n\nMissing expected form-specific stats IDs: {', '.join(missing_form) if missing_form else 'none'}\n\n## Missing/incomplete roster entries ({len(missing)})\n\n{section(missing)}\n\n## Methodology\n\nMatches normalized species names to `pokemon_id` records; folds form suffixes only for coverage counting. Checks the Scarlet/Violet ability and learnset keys separately. Detects Journey acquisition family coverage through `pokemon`, `acquire_as`, and `evolution_steps` fields, including final-evolution plans and both starter lines. Allows exact-ID shared base stats but still requires Gen IX abilities, learnsets, and Journey acquisition records. Does not modify source files.\n\n## Caveats\n\nThis is a structural audit, not independent verification of stats, learnsets, evolution conditions, or capture locations. A family plan being present does not prove every wild acquisition or game restriction is fully documented. Base Paldea roster includes both version-exclusive Pokémon and Paldean Wooper/Tauros.\n'''
 (out/'PALDEA_COVERAGE_SUMMARY.md').write_text(doc,encoding='utf8')
 return rows,summary,missing_form

NEW_GEN9=set(map(norm,'''Sprigatito Floragato Meowscarada Fuecoco Crocalor Skeledirge Quaxly Quaxwell Quaquaval Lechonk Oinkologne Tarountula Spidops Nymble Lokix Pawmi Pawmo Pawmot Tandemaus Maushold Fidough Dachsbun Smoliv Dolliv Arboliva Squawkabilly Nacli Naclstack Garganacl Charcadet Armarouge Ceruledge Tadbulb Bellibolt Wattrel Kilowattrel Maschiff Mabosstiff Shroodle Grafaiai Bramblin Brambleghast Toedscool Toedscruel Klawf Capsakid Scovillain Rellor Rabsca Flittle Espathra Tinkatink Tinkatuff Tinkaton Wiglett Wugtrio Bombirdier Finizen Palafin Varoom Revavroom Cyclizar Orthworm Glimmet Glimmora Greavard Houndstone Flamigo Cetoddle Cetitan Veluza Dondozo Tatsugiri Annihilape Clodsire Farigiraf Dudunsparce Kingambit'''.split()))
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--project',type=Path,default=ROOT);ap.add_argument('--out',type=Path,default=Path('audit_reports/paldea'));ap.add_argument('--roster',type=Path,default=ROOT/'data'/'paldea_base_400.csv');a=ap.parse_args()
 rows,counts,forms=run(a.project,a.out,a.roster)
 print('Roster:',len(rows),'\nStatuses:',dict(counts),'\nMissing expected form IDs:',forms,'\nOutput:',a.out)
