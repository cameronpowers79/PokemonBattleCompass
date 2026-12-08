"""Report per-form Scarlet/Violet learnset readiness without assuming completeness."""
from pathlib import Path
import csv,json,argparse
ROOT=Path(__file__).resolve().parents[1]
CATEGORIES=('level_up_verified','evolution_verified','tm_verified','other_methods_verified')
def audit(data_dir=ROOT/'data'):
    d=Path(data_dir)
    moves=json.loads((d/'learnsets_sv.json').read_text())['pokemon']
    tracker=json.loads((d/'gen9_learnset_verification.json').read_text())['pokemon']
    if set(moves)!=set(tracker):
        raise ValueError(f'Verification registry out of sync (missing={sorted(set(moves)-set(tracker))[:5]}, extra={sorted(set(tracker)-set(moves))[:5]})')
    rows=[]
    for key,record in sorted(moves.items()):
        t=tracker[key];count=len(record['moves']); tm=sum(any(m.get('method')=='tm' for m in methods) for methods in record['moves'].values())
        if any(type(t.get(c)) is not bool for c in (*CATEGORIES,'ready_for_recommendations')):
            raise ValueError(f'Invalid verification flags for {key}')
        all_verified=all(t[c] for c in CATEGORIES)
        if t['ready_for_recommendations'] and (not all_verified or count==0):
            raise ValueError(f'{key}: readiness asserted without verified, nonempty coverage')
        rows.append({'pokemon_id':key,'recorded_moves':count,'recorded_tm_moves':tm,'level_up_verified':t['level_up_verified'],'evolution_verified':t['evolution_verified'],'tm_verified':t['tm_verified'],'other_methods_verified':t['other_methods_verified'],'ready_for_recommendations':t['ready_for_recommendations'],'review_status':'VERIFIED' if t['ready_for_recommendations'] else 'EMPTY' if count==0 else 'INCOMPLETE_OR_UNVERIFIED','notes':t.get('notes','')})
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('audit_reports/paldea/gen9_learnset_backlog.csv'));args=p.parse_args()
    rows=audit();args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Learnset verification:',len(rows),'forms;',sum(r['review_status']=='EMPTY' for r in rows),'empty;',sum(r['ready_for_recommendations'] for r in rows),'certified ready. Output:',args.out)
if __name__=='__main__':main()
