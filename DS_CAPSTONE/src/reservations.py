"""Reservation analytics, separate from POS revenue until FS agrees on accounting rules."""
import numpy as np
import pandas as pd

FIELDS = {
    'reservations': ['id', 'reservation_date', 'total', 'status'],
    'reservation_items': ['id', 'reservation_id', 'menu_id', 'quantity', 'unit_price', 'subtotal'],
    'reservation_transactions': ['id', 'reservation_id', 'transaction_type', 'payment_stage', 'method', 'amount', 'amount_received', 'change_amount', 'transaction_at'],
    'reservation_status_history': ['id', 'reservation_id', 'old_status', 'new_status', 'changed_at'],
}
STATUSES = ['pending_confirmation', 'confirmed', 'arrived', 'no_show', 'cancelled', 'completed']


def summarize_reservations(tables, start, end, source):
    """Service-date completed sales and transaction-date cash flow are different measures.

    Current status and lifetime net payments determine eligibility; not an as-of report.
    Exclude disputed reservations and their ledger entries, report aggregate issues.
    Deleted menu IDs may be null in reservation_items; not needed for this summary.
    """
    from src.pipeline import records
    if not all(t in tables for t in FIELDS):
        raise ValueError('Reservation tables missing; use the 2026-12-06 schema')
    a, b = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    r, i, t, h = [tables[k][v].copy().drop_duplicates() for k,v in FIELDS.items()]
    invalid = set()
    issues = []

    def flag(df, mask, reason, id_col='reservation_id'):
        for rid in df.loc[mask.fillna(True), id_col]:
            if pd.notna(rid):
                invalid.add(rid)
            issues.append(reason)

    for df, name in [(r,'reservations'), (i,'items'), (t,'transactions'), (h,'history')]:
        ref = 'id' if name == 'reservations' else 'reservation_id'
        for c in ['id'] + ([] if ref == 'id' else [ref]):
            df[c] = pd.to_numeric(df[c], errors='coerce')
            v = df[c]
            flag(df, v.isna() | ~np.isfinite(v) | (v <= 0) | (v % 1 != 0), name+'_invalid_'+c, ref)
        flag(df, df.id.duplicated(keep=False), name+'_duplicate_id', ref)
        if ref != 'id':
            flag(df, ~df[ref].isin(r.id), name+'_orphan', ref)
    for df, cols, ref in [(r,['total'],'id'),(i,['quantity','unit_price','subtotal'],'reservation_id'),(t,['amount','amount_received','change_amount'],'reservation_id')]:
        for c in cols:
            original = df[c]
            v = pd.to_numeric(original, errors='coerce'); df[c] = v
            mask = (~np.isfinite(v) | (v < 0) | ((v*100-(v*100).round()).abs()>1e-6))
            if c == 'amount_received':
                mask &= original.notna()
            if c in ('quantity','amount'): mask |= (v<=0)
            if c == 'quantity': mask |= v%1!=0
            flag(df, mask, 'invalid_'+c, ref)
    r['date'] = pd.to_datetime(r.reservation_date, errors='coerce').dt.normalize()
    t['date'] = pd.to_datetime(t.transaction_at, errors='coerce').dt.normalize()
    flag(r, r.date.isna() | ~r.status.isin(STATUSES), 'invalid_reservation_date_or_status','id')
    flag(i, (i.quantity*i.unit_price-i.subtotal).abs()>.005, 'reservation_subtotal_mismatch')
    sums = r.id.map(i.groupby('reservation_id').subtotal.sum())
    flag(r, sums.isna() | (sums-r.total).abs().gt(.005), 'reservation_total_mismatch','id')
    is_payment = t.transaction_type.eq('payment')
    is_refund = t.transaction_type.eq('refund')
    flag(t, t.date.isna() | ~t.method.isin(['cash','qris']) | ~(is_payment|is_refund) | (is_payment & ~t.payment_stage.isin(['deposit','full_payment','settlement'])) | (is_refund & t.payment_stage.notna()), 'invalid_reservation_transaction')
    flag(t, is_payment & ((t.amount_received.notna() & (t.amount_received-t.change_amount-t.amount).abs().gt(.005)) | (t.method.eq('cash') & t.amount_received.isna()) | (t.method.eq('qris') & t.change_amount.ne(0))), 'reservation_payment_mismatch')
    t['signed_amount'] = t.amount.where(is_payment, -t.amount)
    r['net_paid'] = r.id.map(t.groupby('reservation_id').signed_amount.sum()).fillna(0)
    flag(r, r.net_paid.lt(-.005) | r.net_paid.gt(r.total+.005) | (r.status.eq('completed') & (r.net_paid-r.total).abs().gt(.005)), 'reservation_balance_mismatch','id')
    # Status history validates values and links only, not event ordering or as-of status.
    flag(h, ~h.new_status.isin(STATUSES) | (h.old_status.notna() & ~h.old_status.isin(STATUSES)) | pd.to_datetime(h.changed_at,errors='coerce').isna(), 'invalid_status_history')
    r = r.loc[r.id.notna() & ~r.id.isin(invalid)].copy(); t = t.loc[t.reservation_id.isin(r.id)].copy()
    selected = r.loc[r.date.between(a,b)]; completed = selected.loc[selected.status.eq('completed')]
    tx = t.loc[t.date.between(a,b)].copy()
    days = pd.date_range(a,b)
    daily = pd.DataFrame({'date':days})
    daily['reservations'] = daily.date.map(selected.groupby('date').size()).fillna(0).astype(int)
    daily['completed_reservations'] = daily.date.map(completed.groupby('date').size()).fillna(0).astype(int)
    daily['completed_sales'] = daily.date.map(completed.groupby('date').total.sum()).fillna(0)
    daily['payments_received'] = daily.date.map(tx.loc[tx.transaction_type.eq('payment')].groupby('date').amount.sum()).fillna(0)
    daily['refunds'] = daily.date.map(tx.loc[tx.transaction_type.eq('refund')].groupby('date').amount.sum()).fillna(0)
    daily['net_cash_flow'] = daily.payments_received-daily.refunds
    daily['date'] = daily.date.dt.strftime('%Y-%m-%d'); daily['data_source'] = source
    methods = []
    for method in ['cash','qris']:
        sub = tx.loc[tx.method.eq(method)]
        paid = float(sub.loc[sub.transaction_type.eq('payment'),'amount'].sum()); refunded = float(sub.loc[sub.transaction_type.eq('refund'),'amount'].sum())
        methods.append({'method':method,'payments_received':round(paid,2),'refunds':round(refunded,2),'net_cash_flow':round(paid-refunded,2)})
    kpi = {'total_reservations':len(selected),'completed_reservations':len(completed),'completed_sales':round(float(completed.total.sum()),2),'payments_received':round(float(daily.payments_received.sum()),2),'refunds':round(float(daily.refunds.sum()),2),'net_cash_flow':round(float(daily.net_cash_flow.sum()),2),'currency':'IDR'}
    return {'data_source':source,'is_synthetic':source.startswith('synthetic'),'period':{'start_date':str(a.date()),'end_date':str(b.date())},'scope':'reservations_only; excluded from POS KPI','date_basis':{'completed_sales':'reservation_date (current status and lifetime payment balance)','cash_flow':'transaction_at calendar date; confirm business-date/timezone policy with FS'},'kpi':kpi,'daily':records(daily),'payments':methods,'status_counts':{s:int(selected.status.eq(s).sum()) for s in STATUSES},'quality':{'excluded_reservations':int(len(invalid & set(tables['reservations'].id))),'issues':len(issues),'scope':'loaded dataset'},'has_data':bool(len(selected) or len(tx))}
