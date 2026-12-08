"""Generate reproducible POS fixtures; no actual customer data."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from src.generate_reservations import generate_reservations

ROOT = Path(__file__).resolve().parents[1]

def generate(out, start='2026-08-01', end='2026-11-29', seed=42, catalog=ROOT/'data/catalog/menus.csv'):
    out=Path(out); out.mkdir(parents=True, exist_ok=True)
    rng=np.random.default_rng(seed)
    menus=pd.read_csv(catalog)
    if menus.id.duplicated().any() or (menus.price<=0).any(): raise ValueError('Invalid catalog')
    menus=menus.loc[(menus.is_active==1)&(menus.is_available==1)].copy()
    if menus.empty: raise ValueError('No available menus')
    prices=menus.set_index('id').price.to_dict()
    names=menus.set_index('id').name.to_dict()
    ids=menus.id.to_numpy(); weights=1/np.sqrt(np.arange(1,len(ids)+1)); weights/=weights.sum()
    orders=[]; items=[]; payments=[]; shifts=[]; events=[]
    dates=pd.date_range(start,end)
    if dates.empty: raise ValueError('Invalid date range')
    for d in dates:
        day=d.date().isoformat(); sid=len(shifts)+1
        live=bool(d.dayofweek==5 and rng.random()<.7)
        events.append(dict(business_date=day,is_live_music=int(live),event_start='19:00' if live else '',event_end='22:00' if live else '',data_source='synthetic'))
        n=int(rng.poisson(35*(1.25 if d.dayofweek>=5 else 1)*(1.20 if live else 1)))
        hours=np.arange(12,23); prob=np.array([2,2,3,4,5,7,10,12,12,8,4],float)
        if live: prob[(hours>=19)&(hours<=21)]*=1.5
        prob/=prob.sum(); cash_net=0
        for _ in range(n):
            oid=len(orders)+1; h=int(rng.choice(hours,p=prob)); ts=f'{day} {h:02}:{int(rng.integers(0,60)):02}:{int(rng.integers(0,60)):02}'
            status=str(rng.choice(['completed','processing','pending_payment','cancelled'],p=[.91,.04,.03,.02]))
            chosen=rng.choice(ids,size=min(len(ids),int(rng.choice([1,2,3],p=[.6,.32,.08]))),replace=False,p=weights)
            total=0
            for mid in chosen:
                qty=int(rng.choice([1,2,3],p=[.77,.20,.03])); price=float(prices[mid]); sub=round(qty*price,2); total+=sub
                items.append(dict(id=len(items)+1,order_id=oid,menu_id=int(mid),menu_name=names[mid],quantity=qty,unit_price=price,subtotal=sub))
            orders.append(dict(id=oid,order_number=f'DEMO-{oid:06}',idempotency_key=f'demo-{seed}-{oid}',shift_id=sid,business_date=day,cashier_id=3,customer_name=f'Demo {oid:06}',service_type='takeaway' if oid%4==0 else 'dine_in',table_number=None if oid%4==0 else str(oid%10+1),note='SYNTHETIC',total=round(total,2),status=status,cancel_reason='Demo cancellation' if status=='cancelled' else None,cancelled_by=3 if status=='cancelled' else None,cancelled_at=ts if status=='cancelled' else None,created_at=ts,updated_at=ts))
            method=str(rng.choice(['cash','qris'],p=[.55,.45])); paid=status in ('completed','processing')
            ps='paid' if paid else ('pending' if status=='pending_payment' else 'failed')
            received=round(np.ceil(total/10000)*10000,2) if paid and method=='cash' else (total if paid else 0)
            change=round(received-total,2) if paid and method=='cash' else 0
            if paid and method=='cash': cash_net+=received-change
            # Latest backup has no payment row for the cancelled order.
            if paid:
                payments.append(dict(id=len(payments)+1,order_id=oid,method=method,status=ps,amount_paid=received,change_amount=change,paid_at=ts))
        shifts.append(dict(id=sid,shift_code=f'DEMO-{day}',cashier_id=3,business_date=day,started_at=f'{day} 11:00:00',ended_at=f'{day} 23:00:00',opening_cash=100000,expected_cash=100000+cash_net,actual_cash=100000+cash_net,difference=0,status='closed',closed_by=3,note='SYNTHETIC'))
    reservation_tables=generate_reservations(dates,menus,seed)
    ledger=reservation_tables['reservation_transactions']
    cash=ledger.loc[ledger.method.eq('cash')].copy()
    cash['signed']=cash.amount.where(cash.transaction_type.eq('payment'),-cash.amount)
    by_shift=cash.groupby('shift_id').signed.sum()
    for shift in shifts:
        extra=float(by_shift.get(shift['id'],0))
        shift['expected_cash']+=extra; shift['actual_cash']+=extra
    for name,frame in reservation_tables.items(): frame.to_csv(out/f'{name}.csv',index=False)
    for name,frame in [('menus',menus),('orders',pd.DataFrame(orders)),('order_items',pd.DataFrame(items)),('payments',pd.DataFrame(payments)),('shifts',pd.DataFrame(shifts)),('events',pd.DataFrame(events))]: frame.to_csv(out/f'{name}.csv',index=False)
    meta=dict(data_source='synthetic',seed=seed,start=start,end=end,orders=len(orders),reservations=len(reservation_tables['reservations']),catalog='MySQL backup 2026-12-06 (14 database menus, not verified photo menu)',assumptions={'base_orders_per_day':35,'reservation_mean_per_day':2,'reservation_seed':seed+1,'reservation_catalog_note':'All 14 menus assumed available throughout the synthetic period; not historical availability.','weekend_multiplier':1.25,'live_music_multiplier':1.2,'live_music_saturday_probability':.7,'hours':'12:00–22:59','note':'All demand, payment mix, times and event effects are invented for testing. Not Hiroo history.'})
    (out/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8'); return meta

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default=str(ROOT/'data/demo')); p.add_argument('--start',default='2026-08-01'); p.add_argument('--end',default='2026-11-29'); p.add_argument('--seed',type=int,default=42); p.add_argument('--catalog',default=str(ROOT/'data/catalog/menus.csv')); a=p.parse_args(); print(generate(a.output,a.start,a.end,a.seed,a.catalog))
