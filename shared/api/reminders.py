"""Run daily. Idempotently creates in-app reminders and SMS outbox records."""
from datetime import date
from .database import *
def run(today=None):
    today=today or date.today(); count=0
    with connect() as db:
        for t in rows(db,"SELECT * FROM tenancies WHERE status='Active'"):
            remaining=(date.fromisoformat(t['due_date'])-today).days
            if remaining not in (10,5,3,0,-1): continue
            paid=db.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE tenancy_id=? AND status='Approved' AND direction='Income' AND period=?",(t['id'],t['due_date'][:7])).fetchone()[0]
            if paid>=t['rent']: continue
            for channel,state in [('in-app','Delivered'),('sms','Unconfigured')]:
                key=f"rent:{t['id']}:{t['due_date']}:{remaining}:{channel}"
                if one(db,'SELECT id FROM notifications WHERE dedupe_key=?',(key,)): continue
                insert(db,'notifications',dict(id=uid('ntf'),user_id=t['user_id'],type='rent_reminder',message=f"Rent of {t['rent']:,} XOF is due on {t['due_date']}. Check your tenant portal.",related_id=t['id'],channel=channel,delivery_state=state,scheduled_at=now(),dedupe_key=key)); count+=1
        if count: audit(db,None,'reminders.scheduled','system','notifications',str(count))
    return count
if __name__=='__main__': init(); print(f'{run()} notification records created')
