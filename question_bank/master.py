"""Offline pilot review. Run python master.py, then python master.py --review."""
import argparse
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
from bank import read, save, uid, norm, validate, META

def merge(root, first):
    rows=[]; skipped=[]; failures={}; ids=set()
    for name,lang in [('pilot_50','eng'),('pilot_60','eng'),('indic_live','hin'),('gujarati_v2','guj')]:
        folder=root/name
        chunks={c['chunk_id']:c for c in read(folder/'chunks.json')}
        originals={x['question_id']:x for x in read(folder/'generated_questions.json')}
        failures[name]=len(read(folder/'validation_report.json')['failures'])
        if name=='pilot_50':
            items=read(first)
            parents={x['parent_id'] for x in items}
            if len(parents)!=43 or len(items)!=43 or not parents<=originals.keys():
                raise ValueError('Reviewed file must match the original pilot_50 run')
        else:
            items=read(folder/('generated_questions.json' if name=='indic_live' else 'review_candidates.json'))
        for x in items:
            if x['medium']!=lang: continue
            key=x['question_id']
            original=originals[x.get('parent_id',key)]
            c=chunks[x['chunk_id']]
            if original['chunk_id']!=x['chunk_id'] or x['source_references']!=[c['source']] or any(x[k]!=c[k] for k in META):
                raise ValueError('Source or metadata mismatch: '+key)
            if x['validation_status']=='rejected' or x.get('errors'):
                skipped.append([key,x['errors']]); continue
            errors=validate(x,c)
            if errors:
                skipped.append([key,errors]); continue
            if key in ids: raise ValueError('Repeated ID: '+key)
            ids.add(key)
            x.update(run=name,source_text=c['text'],validation_status='pending',similar=[])
            for other in rows:
                if other['medium']!=lang: continue
                a,b=map(norm,[x['question'],other['question']])
                if a==b or SequenceMatcher(None,a,b).ratio()>=0.84:
                    x['similar'].append(other['question_id'])
                    other['similar'].append(key)
            rows.append(x)
    return rows,skipped,failures

def export(out,rows,skipped,failures,decisions):
    approved=[]; seen=set(); result=[]
    for src in rows:
        x=src.copy()
        decision=decisions.get(uid(src))
        if decision:
            x['review']=decision
            x['validation_status']=decision['status']
            if decision['status']=='approved':
                k=(x['medium'],norm(x['question']))
                if k in seen: raise ValueError('Duplicate approval')
                seen.add(k)
                x.update(decision['metadata'])
                approved.append(x)
        result.append(x)
    report=dict(candidates=len(rows),excluded_on_import=skipped,prior_run_failures=failures,
                possible_pairs=sum(len(x['similar']) for x in rows)//2,
                counts={k:dict(Counter(str(x[k]) for x in result)) for k in
                ['medium','subject','chapter','question_type','validation_status']})
    save(out/'candidates.json',result)
    save(out/'validated_question_bank.json',approved)
    save(out/'summary.json',report)
    print(len(rows),'candidates',report['counts']['medium'],report['counts']['validation_status'],
          'similar pairs:',report['possible_pairs'],'excluded on import:',len(skipped))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first',type=Path,default=Path.home()/'Downloads'/'pilot50_reviewed.json')
    p.add_argument('--review',action='store_true')
    args=p.parse_args()
    root=Path('run'); out=root/'master'; out.mkdir(exist_ok=True)
    if not args.first.exists(): raise SystemExit('Specify the corrected pilot JSON with --first PATH')
    rows,skipped,failures=merge(root,args.first)
    file=out/'decisions.json'
    decisions=read(file) if file.exists() else {}
    def refresh(): export(out,rows,skipped,failures,decisions)
    refresh()
    if not args.review: return
    reviewer=input('Reviewer name: ').strip()
    if not reviewer: return
    for x in rows:
        if uid(x) in decisions: continue
        print('\n',x['source_references'],x['source_text'])
        for k in META+['question_type','marks','difficulty','question','options','answer','explanation','solution','evidence','review_flags','checks','audit_note']:
            print(k,x.get(k,''))
        for y in rows:
            if y['question_id'] in x['similar']: print('Compare:',y['question'],y['answer'])
        action=input('Approve [a], reject [r], quit [q], Enter skips: ').strip()
        if action=='q': break
        if action not in ('a','r'): continue
        meta={}
        if action=='a':
            if any(norm(y['question'])==norm(x['question']) and y['medium']==x['medium'] and decisions.get(uid(y),{}).get('status')=='approved' for y in rows):
                print('Already approved an identical question. Skipped.'); continue
            board=input('Verified board: ').strip()
            if board.lower() in ('','unknown','unverified') or 'provisional' in board.lower(): continue
            if input('PDF, grade, chapter, syllabus, answer, language and uniqueness checked? Type YES: ')!='YES': continue
            meta={'board':board}
        note=input('Reason and resolution of flags: ').strip()
        if not note: continue
        decisions[uid(x)]=dict(status='approved' if action=='a' else 'rejected',metadata=meta,
                               reviewer=reviewer,note=note,question_id=x['question_id'])
        save(file,decisions)
        refresh()

if __name__=='__main__': main()
