"""Routing policy and deterministic mock providers; no network in default mode."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
import json, re, hashlib, time, uuid

Task = Literal['extract','classify','decision']
Strategy = Literal['fixed','cheapest','fastest','quality','balanced','budget','capability']
PROMPTS = {'v1': 'Return only a JSON object matching the requested fields. Use only supplied facts.', 'v2': 'Return only a JSON object matching the requested fields. Use only supplied facts. Never infer missing values.'}
class Request(BaseModel):
    task: Task
    text: str = Field(min_length=1,max_length=4000)
    strategy: Strategy = 'balanced'
    budget: float = Field(default=0,ge=0,allow_inf_nan=False)
    prompt_version: Literal['v1','v2'] = 'v1'
class Output(BaseModel):
    model_config = ConfigDict(extra='forbid',strict=True)
    answer: dict[str,str | int]
class Model(BaseModel):
    name: str
    tasks: list[Task]
    price_per_request: float
    latency_hint: float
    quality_hint: float
    available: bool = True
    provider: str = 'offline_mock'
    metadata_source: str = 'illustrative_config_not_measured'
MODELS = [Model(name='mock-small',tasks=['extract','classify'],price_per_request=0,latency_hint=1,quality_hint=.70),Model(name='mock-general',tasks=['extract','classify','decision'],price_per_request=0,latency_hint=3,quality_hint=.85),Model(name='mock-specialist',tasks=['extract','classify','decision'],price_per_request=0,latency_hint=5,quality_hint=.95)]

def rank(req: Request, models=MODELS):
    eligible = [m for m in models if m.available and req.task in m.tasks and m.price_per_request<=req.budget]
    if req.strategy=='fixed': eligible=[m for m in eligible if m.name=='mock-general']
    key = {'fixed':lambda m:0,'cheapest':lambda m:(m.price_per_request,m.latency_hint),'budget':lambda m:(m.price_per_request,-m.quality_hint),'fastest':lambda m:m.latency_hint,'quality':lambda m:-m.quality_hint,'balanced':lambda m: .5*(1-m.quality_hint)+.5*m.latency_hint/10+m.price_per_request,'capability':lambda m:(-len(m.tasks),-m.quality_hint)}[req.strategy]
    return sorted(eligible,key=key)

def mock(model: Model, req: Request):
    text=req.text
    if req.task=='extract':
        sku=re.search(r'SKU-\d+',text); qty=re.search(r'quantity\s*[:=]\s*(\d+)',text,re.I)
        if not sku or not qty: raise ValueError('missing_fields')
        answer={'sku':sku.group(), 'quantity':int(qty.group(1))}
    elif req.task=='classify':
        delay=re.search(r'delay_days\s*[:=]\s*(\d+)',text)
        if not delay: raise ValueError('missing_delay')
        answer={'status':'delayed' if int(delay.group(1))>0 else 'on_time'}
    else:
        inv=re.search(r'inventory\s*[:=]\s*(\d+)',text); point=re.search(r'reorder_point\s*[:=]\s*(\d+)',text)
        if not inv or not point: raise ValueError('missing_inventory')
        answer={'action':'replenish' if int(inv.group(1))<int(point.group(1)) else 'no_order'}
    return json.dumps({'answer':answer})

def validate(raw, task):
    answer=Output.model_validate_json(raw).answer
    if task=='extract':
        if set(answer)!={'sku','quantity'} or not isinstance(answer['sku'],str) or not re.fullmatch(r'SKU-\d+',answer['sku']) or type(answer['quantity']) is not int or answer['quantity']<=0: raise ValueError('invalid extraction')
    elif task=='classify':
        if set(answer)!={'status'} or answer['status'] not in ('delayed','on_time'): raise ValueError('invalid classification')
    elif set(answer)!={'action'} or answer['action'] not in ('replenish','no_order'): raise ValueError('invalid decision')
    return answer

def execute(req: Request, models=MODELS, provider=mock):
    start=time.perf_counter(); events=[]; result=None; chosen=None
    for model in rank(req,models):
        tick=time.perf_counter()
        try:
            result=validate(provider(model,req),req.task); chosen=model.name
            events.append({'model':model.name,'status':'ok','duration_ms':(time.perf_counter()-tick)*1000}); break
        except (ValueError,RuntimeError,TimeoutError):
            events.append({'model':model.name,'status':'failed','duration_ms':(time.perf_counter()-tick)*1000})
    return {'trace_id':str(uuid.uuid4()),'mode':'offline_mock','model':chosen,'strategy':req.strategy,'routing_explanation':f'{req.strategy}: eligible task, availability and budget filters; illustrative configuration ranking','task':req.task,'prompt_version':req.prompt_version,'prompt_hash':hashlib.sha256(PROMPTS[req.prompt_version].encode()).hexdigest(),'answer':result,'events':events,'duration_ms':(time.perf_counter()-start)*1000,'input_tokens':None,'output_tokens':None,'actual_inference_cost':None}
