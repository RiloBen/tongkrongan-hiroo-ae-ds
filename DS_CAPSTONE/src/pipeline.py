"""Canonical POS wrangling and analytics shared by notebooks and API."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from src.reservations import FIELDS as RESERVATION_FIELDS, summarize_reservations

ROOT=Path(__file__).resolve().parents[1]
FIELDS={'menus':['id','name','category','price'], 'orders':['id','business_date','total','status','created_at'], 'order_items':['id','order_id','menu_id','quantity','unit_price','subtotal'], 'payments':['id','order_id','method','status','amount_paid','change_amount']}

def read_csv(folder):
    return {t:pd.read_csv(Path(folder)/f'{t}.csv') for t in {**FIELDS, **RESERVATION_FIELDS}}

def audit(tables):
    records=[]
    for name,cols in FIELDS.items():
        df=tables[name]; missing=set(cols)-set(df.columns)
        if missing: raise ValueError(f'{name}: missing columns {sorted(missing)}')
        for c in cols:
            records.append(dict(table=name,column=c,dtype=str(df[c].dtype),rows=len(df),missing=int(df[c].isna().sum()),blank=int(df[c].astype('string').str.strip().eq('').sum()),distinct=int(df[c].nunique()),exact_duplicate_rows=int(df[cols].duplicated().sum()),duplicate_primary_key=int(df.id.duplicated(keep=False).sum())))
    return pd.DataFrame(records)

def prepare(tables):
    before=audit(tables); data={}; issues=[]; bad_orders=set()
    def mark(t,df,mask,reason):
        mask=pd.Series(mask,index=df.index).fillna(True).astype(bool)
        for _,r in df.loc[mask].iterrows():
            oid=r.get('order_id',r.get('id') if t=='orders' else None)
            if pd.notna(oid) and t!='menus': bad_orders.add(oid)
            issues.append(dict(table=t,row_id=str(r.get('id')),order_id=str(oid) if pd.notna(oid) else '',reason=reason))
        return mask
    for t,cols in FIELDS.items():
        df=tables[t][cols].copy(); exact=df.duplicated();
        for x in df.loc[exact,'id']: issues.append(dict(table=t,row_id=str(x),order_id='',reason='exact_duplicate_removed'))
        df=df.loc[~exact].copy()
        numeric=[c for c in cols if c in ('id','order_id','menu_id','quantity','price','total','unit_price','subtotal','amount_paid','change_amount')]
        for c in numeric: df[c]=pd.to_numeric(df[c],errors='coerce')
        for c in set(cols)-set(numeric)-{'business_date','created_at'}: df[c]=df[c].astype('string').str.strip()
        invalid=pd.Series(False,index=df.index)
        for c in numeric:
            v=df[c]; m=v.isna()|~np.isfinite(v)|(v<0)
            if c in ('id','order_id','menu_id','quantity'): m|=(v<=0)|(v%1!=0)
            if c in ('price','unit_price'): m|=v<=0
            if c in ('price','total','unit_price','subtotal','amount_paid','change_amount'): m|=(v*100-(v*100).round()).abs()>1e-6
            invalid|=mark(t,df,m,f'invalid_{c}')
        for c in set(cols)-set(numeric)-{'business_date','created_at'}: invalid|=mark(t,df,df[c].isna()|df[c].eq(''),f'blank_{c}')
        invalid|=mark(t,df,df.id.duplicated(keep=False),'conflicting_primary_key')
        if t=='orders':
            df['business_date']=pd.to_datetime(df.business_date,errors='coerce').dt.normalize(); df['created_at']=pd.to_datetime(df.created_at,errors='coerce')
            invalid|=mark(t,df,df.business_date.isna()|df.created_at.isna(),'invalid_date')
            invalid|=mark(t,df,~df.status.isin(['completed','processing','pending_payment','cancelled']),'invalid_order_status')
        if t=='payments':
            invalid|=mark(t,df,df.order_id.duplicated(keep=False),'multiple_payments')
            invalid|=mark(t,df,~df.status.isin(['paid','pending','failed'])|~df.method.isin(['cash','qris']),'invalid_payment_status_or_method')
        data[t]=df.loc[~invalid].copy()
    o,i,p,m=(data[t] for t in ('orders','order_items','payments','menus'))
    mark('order_items',i,~i.order_id.isin(o.id)|~i.menu_id.isin(m.id),'orphan_order_or_menu')
    mark('payments',p,~p.order_id.isin(o.id),'orphan_order')
    mark('order_items',i,(i.quantity*i.unit_price-i.subtotal).abs()>.005,'subtotal_mismatch')
    sums=i.groupby('order_id').subtotal.sum(); o=o.copy(); o['item_total']=o.id.map(sums)
    mark('orders',o,o.item_total.isna()|(o.total-o.item_total).abs().gt(.005),'order_total_mismatch_or_no_items')
    j=o.merge(p.rename(columns={'id':'payment_id','status':'payment_status'}),left_on='id',right_on='order_id',how='left',validate='one_to_one')
    eligible=j.status.isin(['completed','processing'])
    mark('orders',j,eligible&~j.payment_status.eq('paid').fillna(False),'eligible_order_without_paid_payment')
    net=j.amount_paid-j.change_amount
    mark('orders',j,eligible&j.payment_status.eq('paid')&((net-j.total).abs().gt(.005)|(j.change_amount>j.amount_paid)|((j.method=='qris')&j.change_amount.ne(0))),'payment_amount_mismatch')
    valid=j.loc[eligible&j.payment_status.eq('paid')&~j.id.isin(bad_orders)].copy()
    valid['hour']=valid.created_at.dt.hour; valid['weekday']=valid.business_date.dt.day_name(); valid['month']=valid.business_date.dt.strftime('%Y-%m'); valid['is_weekend']=valid.business_date.dt.dayofweek.ge(5).astype(int)
    lines=i.loc[i.order_id.isin(valid.id)].merge(m[['id','name','category']],left_on='menu_id',right_on='id',suffixes=('','_menu'),validate='many_to_one').merge(valid[['id','business_date','hour','weekday','month','is_weekend']],left_on='order_id',right_on='id',suffixes=('','_order'),validate='many_to_one')
    for frame in [valid,lines]:
        for c in ['business_date']: frame[c]=pd.to_datetime(frame[c])
    return dict(orders=valid,lines=lines,menus=m,audit=before,issues=pd.DataFrame(issues,columns=['table','row_id','order_id','reason']),input_orders=len(tables['orders']),excluded_orders=int(len(o)-len(valid)),invalid_order_ids=len(bad_orders),all_orders=o)

def records(df):
    return json.loads(df.to_json(orient='records',date_format='iso'))

def summarize(prepared,start,end,source,events=None):
    a,b=pd.Timestamp(start).normalize(),pd.Timestamp(end).normalize()
    if b<a or (b-a).days>366: raise ValueError('Date range must be 1–367 days')
    o=prepared['orders']; o=o.loc[o.business_date.between(a,b)].copy(); l=prepared['lines']; l=l.loc[l.business_date.between(a,b)].copy(); m=prepared['menus'];
    for df in [o,l]: df['date']=df.business_date.dt.strftime('%Y-%m-%d')
    days=pd.date_range(a,b).strftime('%Y-%m-%d'); daily=o.groupby('date').agg(revenue=('total','sum'),transactions=('id','size')).reindex(days,fill_value=0).rename_axis('date').reset_index(); daily['units_sold']=daily.date.map(l.groupby('date').quantity.sum()).fillna(0).astype(int)
    menu=l.groupby(['menu_id','name','category'],as_index=False).agg(units_sold=('quantity','sum'),revenue=('subtotal','sum')); menu=m[['id','name','category']].rename(columns={'id':'menu_id'}).merge(menu,on=['menu_id','name','category'],how='left'); menu[['units_sold','revenue']]=menu[['units_sold','revenue']].fillna(0); menu=menu.sort_values(['units_sold','menu_id'],ascending=[False,True]);
    pay=o.groupby('method').agg(revenue=('total','sum'),transactions=('id','size')).reindex(['cash','qris'],fill_value=0).rename_axis('method').reset_index(); total=round(float(o.total.sum()),2); count=len(o)
    grid=pd.MultiIndex.from_product([days,m.id],names=['date','menu_id']).to_frame(index=False); md=grid.merge(m[['id','name','category']].rename(columns={'id':'menu_id'}),on='menu_id').merge(l.groupby(['date','menu_id'],as_index=False).agg(units_sold=('quantity','sum'),revenue=('subtotal','sum')),on=['date','menu_id'],how='left'); md[['units_sold','revenue']]=md[['units_sold','revenue']].fillna(0); md['units_sold']=md.units_sold.astype(int); md['data_source']=source
    # Zero-fill is an observed sales count, not proof of availability or demand.
    md['is_live_music']=pd.NA
    if events is not None:
        ev=events.copy(); ev['date']=pd.to_datetime(ev.business_date).dt.strftime('%Y-%m-%d'); md=md.drop(columns='is_live_music').merge(ev[['date','is_live_music']],on='date',how='left',validate='many_to_one')
    for df in [daily,menu,pay]: df['data_source']=source
    kpi=dict(total_revenue=total,total_transactions=count,average_order_value=round(total/count,2) if count else 0,units_sold=int(l.quantity.sum()),currency='IDR')
    assert abs(total-float(daily.revenue.sum()))<.005 and abs(total-float(menu.revenue.sum()))<.005 and abs(total-float(pay.revenue.sum()))<.005
    detail=o[['id','date','total','method','status']].rename(columns={'id':'order_id','total':'revenue'}); detail['data_source']=source
    response=dict(data_source=source,is_synthetic=source.startswith('synthetic'),period={'start_date':str(a.date()),'end_date':str(b.date())},kpi=kpi,daily=records(daily),menus=records(menu),payments=records(pay),quality={'input_orders':prepared['input_orders'],'accepted_paid_orders':len(prepared['orders']),'excluded_orders':prepared['excluded_orders'],'issues':len(prepared['issues']),'scope':'loaded dataset; not necessarily selected period'},has_data=bool(count))
    return response,{'daily_reference':daily,'menu_reference':menu,'payment_reference':pay,'menu_daily_reference':md,'transactions_clean':detail,'order_items_clean':l,'data_quality_report':prepared['audit'],'rejected_rows':prepared['issues']}

def run(folder,out):
    folder=Path(folder); out=Path(out); out.mkdir(parents=True,exist_ok=True); tables=read_csv(folder); p=prepare(tables)
    meta=json.loads((folder/'metadata.json').read_text()); assert meta['data_source']=='synthetic'
    ev=pd.read_csv(folder/'events.csv') if (folder/'events.csv').exists() else None
    result,frames=summarize(p,meta['start'],meta['end'],'synthetic_csv',ev)
    result['sales_scope']='pos_orders_only'
    result['reservations']=summarize_reservations(tables,meta['start'],meta['end'],'synthetic_csv')
    frames['reservation_daily_reference']=pd.DataFrame(result['reservations']['daily'])
    for name,frame in frames.items(): frame.to_csv(out/f'{name}.csv',index=False)
    (out/'kpi_reference.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); return result

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--input',default=str(ROOT/'data/demo')); a.add_argument('--output',default=str(ROOT/'outputs/demo')); x=a.parse_args(); print(run(x.input,x.output)['kpi'])
