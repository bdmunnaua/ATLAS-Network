import json,os,room
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def cents(prompt):
    from decimal import Decimal
    import re
    v=input(prompt).strip().replace(',','.')
    if not re.fullmatch(r'[0-9]{1,7}(?:[.][0-9]{1,2})?',v):raise ValueError()
    return int(Decimal(v)*100)
def main():
    request=dict(item=input('Product: '),kg=int(input('Whole kilograms: ')),deadline=input('Deadline HH:MM: '),budget_cents=cents('Maximum total EUR: '),offers=[])
    n=int(input('Number of quotes (1-100): '))
    if not 1<=n<=100:raise ValueError()
    for i in range(n):
        print('Quote',i+1)
        request['offers'].append(dict(supplier=input('Supplier name: '),cents_per_kg=cents('EUR per kg including tax: '),delivery_cents=cents('Delivery fee EUR: '),stock_kg=int(input('Available whole kg: ')),arrival=input('Arrival HH:MM: ')))
    case=room.evaluate(request)
    print(case['result'])
    if input('Replace the current private request? Type YES to save: ')=='YES':
        p=Path('request.tmp')
        p.write_text(json.dumps(request,indent=2),encoding='utf8')
        p.replace('request.json')
        print('Saved locally. Refresh the dashboard. No order sent.')
if __name__=='__main__':
    try:main()
    except (ValueError,EOFError):print('Invalid entry. Previous request unchanged.')
