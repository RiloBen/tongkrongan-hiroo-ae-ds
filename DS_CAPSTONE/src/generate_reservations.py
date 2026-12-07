"""Generate reservation fixtures with a separate RNG; not inferred customer behavior."""
import numpy as np
import pandas as pd


def generate_reservations(dates, menus, seed):
    rng = np.random.default_rng(seed + 1)
    reservations, items, transactions, history = [], [], [], []
    for sid, date in enumerate(dates, 1):
        day = date.date().isoformat()
        for _ in range(int(rng.poisson(2))):
            rid = len(reservations) + 1
            status = str(rng.choice(['completed','cancelled','no_show','confirmed'], p=[.75,.12,.08,.05]))
            total = 0
            for pos in rng.choice(len(menus), size=min(len(menus),int(rng.integers(1,4))), replace=False):
                menu = menus.iloc[pos]; quantity = int(rng.integers(1,4))
                price = float(menu.price); subtotal = quantity * price; total += subtotal
                items.append(dict(id=len(items)+1,reservation_id=rid,menu_id=int(menu.id),menu_name=menu['name'],quantity=quantity,unit_price=price,subtotal=subtotal))
            created=f'{day} 12:00:00'; confirmed=f'{day} 12:05:00'; ended=f'{day} 20:30:00'
            final_at=confirmed if status=='confirmed' else ended
            reservations.append(dict(id=rid,reservation_number=f'DEMO-RSV-{rid:06}',customer_name=f'Demo reservation {rid:06}',customer_phone='DEMO-NOT-A-PHONE',reservation_date=day,reservation_time='19:00:00',service_type='dine_in',table_number=str(rid%10+1),note='SYNTHETIC',total=total,status=status,created_by=3,updated_by=3,cancelled_by=3 if status=='cancelled' else None,cancelled_at=ended if status=='cancelled' else None,created_at=created,updated_at=final_at))
            def change(old,new,ts):
                history.append(dict(id=len(history)+1,reservation_id=rid,old_status=old,new_status=new,changed_by=3,changed_at=ts,note='SYNTHETIC'))
            change(None,'pending_confirmation',created); change('pending_confirmation','confirmed',confirmed)
            if status=='completed':
                change('confirmed','arrived',f'{day} 19:00:00'); change('arrived','completed',ended)
            elif status!='confirmed': change('confirmed',status,ended)
            def payment(kind,stage,amount,ts,method=None):
                method=method or str(rng.choice(['cash','qris'],p=[.55,.45]))
                transactions.append(dict(id=len(transactions)+1,reservation_id=rid,transaction_type=kind,payment_stage=stage,method=method,amount=amount,amount_received=amount if kind=='payment' and method=='cash' else None,change_amount=0,shift_id=sid,processed_by=3,transaction_at=ts,note='SYNTHETIC'))
                return method
            if status=='completed' and rng.random()<.5:
                payment('payment','full_payment',total,ended)
            elif status=='completed':
                payment('payment','deposit',total/2,confirmed)
                payment('payment','settlement',total/2,ended)
            elif status=='cancelled':
                method=payment('payment','deposit',total/2,confirmed)
                payment('refund',None,total/2,ended,method)
            elif status=='confirmed':
                payment('payment','deposit',total/2,confirmed)
    # Explicit columns make an empty reservation fixture valid too.
    cols = {
        'reservations': 'id reservation_number customer_name customer_phone reservation_date reservation_time service_type table_number note total status created_by updated_by cancelled_by cancelled_at created_at updated_at',
        'reservation_items': 'id reservation_id menu_id menu_name quantity unit_price subtotal',
        'reservation_transactions': 'id reservation_id transaction_type payment_stage method amount amount_received change_amount shift_id processed_by transaction_at note',
        'reservation_status_history': 'id reservation_id old_status new_status changed_by changed_at note',
    }
    return {k:pd.DataFrame(v,columns=cols[k].split()) for k,v in zip(cols,[reservations,items,transactions,history])}
