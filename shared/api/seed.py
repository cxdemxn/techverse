import json, os, secrets
from datetime import date, timedelta
from .database import *
def seed():
    init()
    with connect() as db:
        if db.execute('SELECT count(*) FROM users').fetchone()[0]: return
        credentials=[]
        accounts=[(f'admin-{i}',f'Admin {i}',f'admin{i}@techverse.local','management_admin') for i in range(1,7)]
        accounts += [(f'creator-{i}',f'Event Creator {i}',f'events{i}@techverse.local','event_creator') for i in range(1,6)]
        accounts += [('housing-admin','Housing Manager','housing@techverse.local','housing_admin'),('tenant-1','Amara Okafor','amara@example.test','tenant'),('tenant-2','Kofi Mensah','kofi@example.test','tenant'),('customer-1','Alex Morgan','alex@example.test','customer')]
        for id,name,email,role in accounts:
            password=secrets.token_urlsafe(15)
            insert(db,'users',dict(id=id,name=name,email=email,role=role,password_hash=password_hash(password),created_at=now(),phone='+229 01 00 00 00 00'))
            credentials.append(dict(email=email,password=password,role=role))
        for id,name in [('global','TechVerse Global'),('housing','TG Housing')]: insert(db,'businesses',dict(id=id,name=name))
        insert(db,'agents',dict(id='agent-1',name='Demo source agent',phone='+229 01 00 00 00 01',notes='Confirm availability before arranging viewings.',commission='To be agreed'))
        samples=[
          ('prop-1','The Palm Residence','2-bedroom','Fidjrossè, Cotonou',150000,2,120,'Available','Direct / Verified','palm'),
          ('prop-2','Light-filled studio in Akpakpa','Self-contained','Akpakpa, Cotonou',65000,1,45,'Pending Verification','Agent-supplied / Unconfirmed','studio'),
          ('prop-3','Mini Service Apartment','Service apartment','Haie Vive, Cotonou',25000,1,60,'Available','Direct / Verified','msa'),
          ('prop-4','A little more room to live','3-bedroom','Calavi, Abomey-Calavi',180000,3,180,'Available','Direct / Verified','villa'),
          ('prop-5','Build your next chapter','Land','Ouidah, Benin',4500000,0,600,'Available','Direct / Verified','land'),
          ('prop-6','The Courtyard House','Complete building','Porto-Novo, Benin',300000,4,240,'Unavailable','Agent-supplied / Unconfirmed','courtyard')]
        for id,title,type,location,price,beds,area,status,source,image in samples:
            insert(db,'properties',dict(id=id,title=title,type=type,location=location,price=price,bedrooms=beds,area=area,description='A thoughtfully selected space with practical amenities and easy access to the city. Request a viewing through TG Housing for current details. This is a sample listing.',availability=status,source=source,agent_id='agent-1' if source.startswith('Agent') else None,last_checked=now(),amenities=json.dumps(['Reliable water','Secure compound','Parking','Natural light']),image=f'/shared/web/images/{image}.svg',created_at=now()))
        for i,status in [(1,'Available'),(2,'Occupied'),(3,'Available')]: insert(db,'units',dict(id=f'unit-{i}',property_id='prop-3',name=f'Room {i}',price=25000,status=status))
        insert(db,'tenancies',dict(id='tenancy-1',user_id='tenant-1',property_id='prop-3',unit_id='unit-2',starts_on='2026-01-01',due_date=str(date.today()+timedelta(days=10)),rent=25000))
        insert(db,'tenancies',dict(id='tenancy-2',user_id='tenant-2',property_id='prop-1',starts_on='2026-02-01',due_date=str(date.today()-timedelta(days=3)),rent=150000))
        resources=[('res-1','Build a smarter inventory system','Computer Science','300 level','Source code',15000,'A documented Python + SQLite learning project covering inventory, transactions, and reporting.'),('res-2','Solar energy monitoring toolkit','Engineering','400 level','Project template',12000,'Explore sensor data, energy dashboards, and a practical electronics project structure.'),('res-3','Small business research starter','Business Administration','200 level','Research guide',5000,'An ethical guide to research questions, fieldwork, analysis, and referencing.'),('res-4','Design systems from the ground up','Design','All levels','Learning guide',8000,'Typography, color, components, and accessible interface patterns for your next project.'),('res-5','Data analysis with Python','Computer Science','All levels','Dataset',6000,'A sample dataset and guided analysis exercises for independent learning.'),('res-6','Your first web application','Computer Science','100 level','Source code',4000,'A beginner-friendly reference for building and understanding a complete web application.')]
        for id,title,department,level,category,price,description in resources:
            fid='file-'+id
            content=f'{title}\n\nTechVerse learning resource — sample preview edition.\n\n{description}\n\nLearning objectives\n1. Define the problem and requirements.\n2. Sketch the data model.\n3. Build an original implementation.\n4. Test and document your work.\n\nUse this material to learn. Do not submit it as your own academic work.\n'.encode()
            (DATA/'files').mkdir(exist_ok=True)
            (DATA/'files'/fid).write_bytes(content)
            insert(db,'files',dict(id=fid,owner_id='admin-1',name=id+'-learning-guide.txt',mime='text/plain',size=len(content),purpose='resource',created_at=now()))
            insert(db,'resources',dict(id=id,title=title,department=department,level=level,category=category,price=price,description=description,preview='Includes learning objectives, a guided outline, and documentation. Demo catalog files are sample learning guides.',tags=json.dumps(['Learning','Practical','Documented']),file_id=fid,created_at=now()))
        for i,title,location in [(1,'Build together. Ship something real.','Cotonou, Benin'),(2,'The community design meetup','Online'),(3,'A better way to find home','Calavi, Benin')]:
            insert(db,'events',dict(id=f'event-{i}',system='housing' if i==3 else 'global',title=title,organizer='TechVerse Community',date=str(date.today()+timedelta(days=7*i))+'T14:00',location=location,description='Meet curious people, share ideas, and take the next step together. Sample event; registration is not yet open.',status='Published',creator_id='creator-1',approved_by='admin-1',created_at=now()))
        for i,title,status,priority in [(1,'Verify new apartment availability','In Progress','High'),(2,'Prepare the next community workshop','Planned','Medium'),(3,'Review monthly operating expenses','Review','High'),(4,'Refresh resource learning guides','Backlog','Low')]:
            insert(db,'tasks',dict(id=f'task-{i}',title=title,status=status,priority=priority,assigned_to=f'admin-{i}',business_id='housing' if i==1 else 'global',due_date=str(date.today()+timedelta(days=i)),created_by='admin-1',created_at=now()))
        for i,amount,direction,category,business,status in [(1,150000,'Income','Rent','housing','Approved'),(2,45000,'Income','Training','global','Approved'),(3,20000,'Expense','Utilities','housing','Approved'),(4,25000,'Income','Rent','housing','Pending Verification')]:
            tid=f'txn-demo-{i}'
            insert(db,'transactions',dict(id=tid,business_id=business,direction=direction,category=category,amount=amount,payer_id='tenant-1' if i==4 else None,payer_name='Amara Okafor' if i==4 else 'Sample record',property_id='prop-3' if i==4 else None,tenancy_id='tenancy-1' if i==4 else None,method='Mobile Money',reference=f'DEMO-{i}',status=status,submitted_by='admin-1',verified_by='admin-2' if status=='Approved' else None,created_at=now(),verified_at=now() if status=='Approved' else None,period=date.today().strftime('%Y-%m')))
            if status=='Approved': insert(db,'receipts',dict(id=f'RCP-DEMO-{i}',transaction_id=tid,created_at=now()))
        audit(db,'admin-1','demo.initialized','system','techverse')
        path=DATA/'demo-credentials.json'
        path.write_text(json.dumps(credentials,indent=2)); path.chmod(0o600)
        print(f'Demo initialized. Individual account credentials: {path}')
if __name__=='__main__': seed()
