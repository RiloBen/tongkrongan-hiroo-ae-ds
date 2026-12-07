import json
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ds_api.main import app
from src.pipeline import ROOT, read_csv, prepare, summarize
from src.reservations import summarize_reservations, FIELDS


def reservation_fixture():
    return {
        'reservations':pd.DataFrame([[1,'2026-11-29',40000,'completed'],[2,'2026-11-29',20000,'cancelled'],[3,'2026-11-29',20000,'confirmed']],columns=FIELDS['reservations']),
        'reservation_items':pd.DataFrame([[1,1,1,2,20000,40000],[2,2,1,1,20000,20000],[3,3,1,1,20000,20000]],columns=FIELDS['reservation_items']),
        'reservation_transactions':pd.DataFrame([[1,1,'payment','deposit','cash',20000,20000,0,'2026-11-28 18:00'],[2,1,'payment','settlement','qris',20000,None,0,'2026-11-29 18:00'],[3,2,'payment','deposit','cash',10000,10000,0,'2026-11-29 12:00'],[4,2,'refund',None,'cash',10000,None,0,'2026-11-29 13:00'],[5,3,'payment','deposit','qris',10000,None,0,'2026-11-29 12:00']],columns=FIELDS['reservation_transactions']),
        'reservation_status_history':pd.DataFrame([],columns=FIELDS['reservation_status_history']),
    }


def test_reservation_deposit_and_settlement_dates():
    r=summarize_reservations(reservation_fixture(),'2026-11-29','2026-11-29','synthetic_csv')
    assert r['kpi']=={'total_reservations':3,'completed_reservations':1,'completed_sales':40000,'payments_received':40000,'refunds':10000,'net_cash_flow':30000,'currency':'IDR'}
    assert r['quality']['issues']==0


def test_unpaid_completed_reservation_excluded():
    t=reservation_fixture(); t['reservation_transactions']=t['reservation_transactions'].iloc[1:]
    r=summarize_reservations(t,'2026-11-29','2026-11-29','synthetic_csv')
    assert r['kpi']['completed_sales']==0 and r['quality']['excluded_reservations']==1


def test_empty_reservations():
    t={k:v.iloc[:0] for k,v in reservation_fixture().items()}
    r=summarize_reservations(t,'2026-11-29','2026-11-29','synthetic_csv')
    assert r['kpi']['net_cash_flow']==0 and not r['has_data']


def test_missing_reservation_schema():
    with pytest.raises(ValueError): summarize_reservations({},'2026-11-29','2026-11-29','synthetic_csv')


def test_legacy_api_and_exports(monkeypatch):
    monkeypatch.setenv('DS_API_KEY','test'); monkeypatch.setenv('DS_DATA_SOURCE','demo_csv'); monkeypatch.delenv('DS_DEMO_DIR',raising=False)
    c=TestClient(app); h={'x-service-key':'test'}; q={'start_date':'2026-08-01','end_date':'2026-11-29'}
    expected=json.loads((ROOT/'outputs/demo/kpi_reference.json').read_text())
    dash=c.get('/analytics/dashboard',params=q,headers=h); assert dash.status_code==200
    assert dash.json()==expected
    assert dash.json()['sales_scope']=='pos_orders_only'
    md=c.get('/analytics/menu-daily',params=q,headers=h); assert md.status_code==200
    rows=md.json()['rows']; assert len(rows)==14*121
    assert set(rows[0])=={'date','menu_id','name','category','units_sold','revenue','data_source','is_live_music'}
    pd.testing.assert_frame_equal(pd.DataFrame(rows),pd.read_csv(ROOT/'outputs/demo/menu_daily_reference.csv'),check_dtype=False)
    dr=c.get('/analytics/daily-report',params={'business_date':'2026-11-29'},headers=h); assert dr.status_code==200
    assert sum(t['revenue'] for t in dr.json()['transactions'])==dr.json()['kpi']['total_revenue']
    rs=c.get('/analytics/reservations',params=q,headers=h); assert rs.json()==expected['reservations']
    assert c.get('/analytics/reservations',params=q).status_code==401
    assert c.get('/analytics/menu-daily',params={'start_date':'2026-11-30','end_date':'2026-11-29'},headers=h).status_code==422


def test_catalog_and_synthetic_schema():
    t=read_csv(ROOT/'data/demo'); m=t['menus']; assert m.id.tolist()==list(range(1,15))
    assert m.iloc[-1][['code','name','price']].tolist()==['MAK-03','Dimsum Mentai',25000]
    assert t['order_items'].merge(m[['id','name']],left_on='menu_id',right_on='id').eval('menu_name == name').all()
    assert {'service_type','table_number'}<=set(t['orders'])
    assert t['payments'].order_id.isin(t['orders'].loc[t['orders'].status.isin(['completed','processing']),'id']).all()
    r=summarize_reservations(t,'2026-08-01','2026-11-29','synthetic_csv'); assert r['quality']['issues']==0


def test_db_projection_with_mock(monkeypatch):
    """Exercise DB loader contract without a network or writing a database."""
    import sys, types
    from ds_api.database import load_source
    from src.pipeline import FIELDS as POS_FIELDS
    t=read_csv(ROOT/'data/demo'); calls=[]
    class Cursor:
        def execute(self, sql):
            calls.append(sql)
            if sql.startswith('SELECT'):
                cols,table=sql[7:].split(' FROM ')
                self.rows=list(t[table][cols.split(', ')].itertuples(index=False,name=None))
        def fetchall(self): return self.rows
    class Connection:
        def cursor(self): return Cursor()
        def rollback(self): pass
        def close(self): pass
    connector=types.ModuleType('mysql.connector');connector.connect=lambda **kw: Connection()
    mysql=types.ModuleType('mysql');mysql.connector=connector
    monkeypatch.setitem(sys.modules,'mysql',mysql);monkeypatch.setitem(sys.modules,'mysql.connector',connector)
    for k,v in {'DS_DATA_SOURCE':'demo_db','DB_ENGINE':'mysql','DB_HOST':'localhost','DB_USER':'test','DB_PASSWORD':'','DB_NAME':'hiroo_demo'}.items():monkeypatch.setenv(k,v)
    tables,source,events=load_source()
    assert set(tables)==set(POS_FIELDS)|set(FIELDS) and source=='synthetic_db' and events is None
    assert all('customer_name' not in sql and 'customer_phone' not in sql and 'password_hash' not in sql for sql in calls)
    result,_=summarize(prepare(tables),'2026-08-01','2026-11-29',source)
    assert result['kpi']['total_transactions']==4470
