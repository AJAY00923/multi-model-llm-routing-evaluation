import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from llm_router.core import Request,rank,execute,validate,MODELS
from llm_router.evaluate import evaluate
from llm_router.api import app

def req(**kw): return Request(**({'task':'extract','text':'SKU-001 quantity: 25'}|kw))
def test_cheapest(): assert rank(req(strategy='cheapest'))[0].name=='mock-small'
def test_quality(): assert rank(req(strategy='quality'))[0].name=='mock-specialist'
def test_capability(): assert all(m.name!='mock-small' for m in rank(req(task='decision')))
def test_budget(): assert not rank(req(),[MODELS[0].model_copy(update={'price_per_request':1})])
def test_invalid():
    with pytest.raises(ValueError): validate('{"answer":{"sku":"SKU-001","quantity":-1}}','extract')
def test_fallback():
    def provider(m,r):
        if m.name=='mock-small': raise TimeoutError()
        return '{"answer":{"sku":"SKU-001","quantity":25}}'
    out=execute(req(strategy='cheapest'),provider=provider); assert out['model']=='mock-general' and out['events'][0]['status']=='failed'
def test_invalid_json_fallback():
    out=execute(req(),provider=lambda m,r:'bad json'); assert out['answer'] is None and len(out['events'])==3
def test_evaluation():
    cases=json.loads(Path('evaluations/tasks.json').read_text()); report,_=evaluate(cases); assert report['cases']==30 and report['exact_match']==1
    cases[0]['expected']['quantity']=-1; assert evaluate(cases)[0]['exact_match']<1
def test_prompt_hash(): assert execute(req())['prompt_hash']!=execute(req(prompt_version='v2'))['prompt_hash']
def test_api():
    with TestClient(app) as c:
        assert c.get('/health').status_code==200
        assert c.post('/route',json=req().model_dump()).json()['answer']['quantity']==25
        assert c.post('/route',json={'task':'bad'}).status_code==422
        assert len(c.post('/evaluate').json())==3
def test_openrouter_protocol():
    import httpx
    from llm_router.openrouter import complete
    def handler(request):
        assert request.url.host=='openrouter.ai'
        assert json.loads(request.content)['model']=='example:free'
        return httpx.Response(200,json={'choices':[{'message':{'content':'{"answer":{"sku":"SKU-001","quantity":25}}'}}],'usage':{'prompt_tokens':10,'completion_tokens':8}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result=complete(req(),'example:free','test-key',client); assert result['answer']['quantity']==25 and result['input_tokens']==10
        with pytest.raises(ValueError): complete(req(),'paid-model','test-key',client)
