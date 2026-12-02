"""Explicit opt-in live smoke test; not part of offline routing or benchmarking."""
import argparse,json,os,time
import httpx
from .core import Request,PROMPTS,validate

FIELDS={'extract':'sku (string), quantity (positive integer)','classify':'status (delayed or on_time)','decision':'action (replenish or no_order)'}
def complete(req, model, key, client):
    if not model.endswith(':free'):
        raise ValueError('Select an explicitly free OpenRouter model identifier')
    start=time.perf_counter()
    response=client.post('https://openrouter.ai/api/v1/chat/completions',headers={'Authorization':f'Bearer {key}'},json={'model':model,'messages':[{'role':'system','content':PROMPTS[req.prompt_version]+' Return {"answer": {...}} with fields: '+FIELDS[req.task]},{'role':'user','content':req.text}],'max_tokens':200})
    response.raise_for_status(); body=response.json(); usage=body.get('usage') or {}
    return {'mode':'live_openrouter','model':body.get('model',model),'answer':validate(body['choices'][0]['message']['content'],req.task),'input_tokens':usage.get('prompt_tokens'),'output_tokens':usage.get('completion_tokens'),'duration_ms':(time.perf_counter()-start)*1000,'inference_cost':usage.get('cost')}
def main():
    p=argparse.ArgumentParser(); p.add_argument('--model',required=True); p.add_argument('--task',choices=list(FIELDS),required=True); p.add_argument('--text',required=True); a=p.parse_args(); key=os.environ.get('OPENROUTER_API_KEY');
    if not key: p.error('Set OPENROUTER_API_KEY first')
    try:
        with httpx.Client(timeout=30,follow_redirects=False) as c: result=complete(Request(task=a.task,text=a.text),a.model,key,c)
    except (ValueError,httpx.HTTPError,KeyError,IndexError,TypeError) as exc: p.exit(1,f'Live request failed: {type(exc).__name__}\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
