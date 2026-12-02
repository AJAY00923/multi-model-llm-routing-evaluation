"""Execute versioned fixtures, score field-level exact matches, write actual reports."""
import argparse,csv,json,statistics,hashlib
from pathlib import Path
from .core import Request,execute

def evaluate(cases, strategy='balanced',version='v1'):
    rows=[]
    for case in cases:
        trace=execute(Request(task=case['task'],text=case['text'],strategy=strategy,prompt_version=version))
        actual=trace['answer'] or {}; expected=case['expected']; tp=sum(k in actual and actual[k]==v for k,v in expected.items()); fp=len(actual)-tp; fn=len(expected)-tp
        rows.append({'case_id':case['id'],'expected':expected,'correct':actual==expected,'valid':trace['answer'] is not None,'tp':tp,'fp':fp,'fn':fn,**trace})
    n=len(rows); tp=sum(r['tp'] for r in rows); fp=sum(r['fp'] for r in rows); fn=sum(r['fn'] for r in rows); p=tp/(tp+fp) if tp+fp else 0; r=tp/(tp+fn) if tp+fn else 0
    return {'mode':'offline_mock','strategy':strategy,'prompt_version':version,'cases':n,'exact_match':sum(x['correct'] for x in rows)/n,'schema_validity':sum(x['valid'] for x in rows)/n,'precision':p,'recall':r,'f1':2*p*r/(p+r) if p+r else 0,'mean_latency_ms':statistics.mean(x['duration_ms'] for x in rows),'live_requests':0,'inference_cost':None},rows

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default='reports/offline'); args=parser.parse_args(); path=Path(args.output); path.mkdir(parents=True,exist_ok=True); source=Path('evaluations/tasks.json').read_bytes(); cases=json.loads(source); summaries=[]; rows=[]
    for strategy in ['fixed','cheapest','balanced']:
        for version in ['v1','v2']:
            summary,results=evaluate(cases,strategy,version); summary['dataset_sha256']=hashlib.sha256(source).hexdigest(); summaries.append(summary); rows.extend(results)
    (path/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n'); (path/'traces.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    with (path/'results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(json.dumps(summaries,indent=2))
if __name__=='__main__': main()
