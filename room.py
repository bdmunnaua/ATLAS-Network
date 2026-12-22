"""Private supplier room. Integer cents, same-day local delivery, one complete order."""
import json,re
from pathlib import Path
DEFAULT={'item':'Tomatoes','kg':20,'deadline':'09:00','budget_cents':5000,
'offers':[
{'supplier':'A','cents_per_kg':160,'delivery_cents':900,'arrival':'08:45','stock_kg':30},
{'supplier':'B','cents_per_kg':140,'delivery_cents':200,'arrival':'09:30','stock_kg':50},
{'supplier':'C','cents_per_kg':180,'delivery_cents':0,'arrival':'08:30','stock_kg':20}]}
def money(c):return f'€{c//100}.{c%100:02}'
def clock(v):
    if not isinstance(v,str) or not re.fullmatch('(?:[01][0-9]|2[0-3]):[0-5][0-9]',v):raise ValueError()
    return v
def number(x,minimum=0):
    if type(x)!=int or not minimum<=x<=100000000:raise ValueError()
    return x
def label(x):
    if not isinstance(x,str) or not x.strip() or len(x)>80:raise ValueError()
    return x.strip()
def evaluate(req):
    kg=number(req['kg'],1)
    deadline=clock(req['deadline'])
    cap=number(req['budget_cents'])
    rows=[]
    if not isinstance(req['offers'],list) or not 1<=len(req['offers'])<=100:raise ValueError()
    names=set()
    for offer in req['offers']:
        name=label(offer['supplier'])
        if name.casefold() in names:raise ValueError()
        names.add(name.casefold())
        arrival=clock(offer['arrival'])
        total=kg*number(offer['cents_per_kg'])+number(offer['delivery_cents'])
        issues=[]
        if arrival>deadline:issues.append('late')
        if number(offer['stock_kg'])<kg:issues.append('short stock')
        if total>cap:issues.append('over budget')
        rows.append(dict(name=name,total=total,arrival=arrival,issues=issues))
    valid=sorted((r for r in rows if not r['issues']),key=lambda r:(r['total'],r['arrival'],r['name']))
    best=valid[0] if valid else None
    outcome='No qualifying offer. Request new quotes.'
    if best:
        outcome=f"Supplier {best['name']} · {money(best['total'])} delivered by {best['arrival']}"
        if len(valid)>1:outcome+=f" · {money(valid[1]['total']-best['total'])} less than the next eligible offer"
    return dict(request=f"{kg} kg {label(req['item'])} by {deadline} · budget {money(cap)}",offers=rows,result=outcome)
def load():
    p=Path('request.json')
    try:
        req=json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else DEFAULT
        return dict(source='Local request' if p.exists() else 'Simulated example',**evaluate(req))
    except (ValueError,TypeError,KeyError,OSError):
        return dict(source='Invalid request',request='Check request.json',offers=[],result='No recommendation')
if __name__=='__main__':
    Path('example-request.json').write_text(json.dumps(DEFAULT,indent=2))
