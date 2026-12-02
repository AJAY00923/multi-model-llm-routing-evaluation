from fastapi import FastAPI,HTTPException
from pathlib import Path
import json
from .core import MODELS,Request,execute
from .evaluate import evaluate
app=FastAPI(title='Model routing and evaluation lab')
@app.get('/health')
def health(): return {'status':'ok','mode':'offline_mock'}
@app.get('/models')
def models(): return MODELS
@app.post('/route')
def route(req:Request): return execute(req)
@app.get('/benchmarks')
def benchmarks(): return json.loads(Path('evaluations/tasks.json').read_text())
@app.post('/evaluate')
def run_evaluation(): return [evaluate(benchmarks(),s)[0] for s in ['fixed','cheapest','balanced']]
def report(name):
    path=Path('reports/offline')/name
    if not path.exists(): raise HTTPException(404,'Run evaluation CLI first')
    return path.read_text()
@app.get('/metrics')
def metrics(): return json.loads(report('summary.json'))
@app.get('/traces')
def traces(): return [json.loads(x) for x in report('traces.jsonl').splitlines()]
