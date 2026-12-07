import pandas as pd
import pytest
from src.pipeline import prepare,summarize,read_csv,ROOT
from ds_api.main import app
from fastapi.testclient import TestClient

def fixture():
    return {'menus':pd.DataFrame([[1,'Coffee','Kopi',10000],[2,'Tea','Non-Kopi',5000]],columns=['id','name','category','price']), 'orders':pd.DataFrame([[1,'2026-11-29',25000,'completed','2026-11-29 18:00:00'],[2,'2026-11-29',5000,'cancelled','2026-11-29 19:00:00'],[3,'2026-11-29',5000,'pending_payment','2026-11-29 19:00:00']],columns=['id','business_date','total','status','created_at']), 'order_items':pd.DataFrame([[1,1,1,2,10000,20000],[2,1,2,1,5000,5000],[3,2,2,1,5000,5000],[4,3,2,1,5000,5000]],columns=['id','order_id','menu_id','quantity','unit_price','subtotal']), 'payments':pd.DataFrame([[1,1,'cash','paid',30000,5000],[2,2,'qris','failed',0,0],[3,3,'cash','pending',0,0]],columns=['id','order_id','method','status','amount_paid','change_amount'])}

def calc(t):return summarize(prepare(t),'2026-11-29','2026-11-29','synthetic_csv')[0]
def test_multiline_and_cash_change():
    r=calc(fixture()); assert r['kpi']==dict(total_revenue=25000,total_transactions=1,average_order_value=25000,units_sold=3,currency='IDR')
def test_invalid_subtotal():
    t=fixture();t['order_items'].loc[0,'subtotal']=1; assert calc(t)['kpi']['total_revenue']==0
def test_duplicate_payment():
    t=fixture();r=t['payments'].iloc[[0]].copy();r['id']=99;t['payments']=pd.concat([t['payments'],r],ignore_index=True);assert calc(t)['kpi']['total_transactions']==0
def test_exact_duplicate():
    t=fixture();t['orders']=pd.concat([t['orders'],t['orders'].iloc[[0]]]); assert calc(t)['kpi']['total_transactions']==1
def test_empty():
    t=fixture();t={k:v.iloc[:0] if k!='menus' else v for k,v in t.items()};assert calc(t)['kpi']['total_revenue']==0
def test_orphan_menu():
    t=fixture();t['order_items'].loc[0,'menu_id']=99;assert calc(t)['kpi']['total_transactions']==0
def test_api(monkeypatch):
    monkeypatch.setenv('DS_API_KEY','test');monkeypatch.setenv('DS_DATA_SOURCE','demo_csv');c=TestClient(app);url='/analytics/dashboard?start_date=2026-11-29&end_date=2026-11-29';assert c.get(url).status_code==401;r=c.get(url,headers={'x-service-key':'test'});assert r.status_code==200 and r.json()['is_synthetic']
def test_full_dataset():
    t=read_csv(ROOT/'data/demo');p=prepare(t);assert len(p['issues'])==0;assert len(p['orders'])==4470; assert len(t['menus'])==14
