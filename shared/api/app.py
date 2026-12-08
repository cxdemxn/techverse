"""Shared, same-origin WSGI API. Run behind an HTTPS reverse proxy in production."""
import base64, csv, hashlib, hmac, io, json, mimetypes, os, re, secrets, sqlite3, time, textwrap, zipfile
from datetime import datetime, timedelta, timezone, date
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, unquote
from .database import *

ADMIN=('management_admin',)
HOUSING=('management_admin','housing_admin')
STAFF=HOUSING+('event_creator',)
MAX_BODY=12*1024*1024
class HTTPError(Exception):
    def __init__(self,status,message): self.status,self.message=status,message

def require(condition, message='Forbidden', status=403):
    if not condition: raise HTTPError(status,message)
def required(data,key,maxlen=2000):
    value=data.get(key)
    require(isinstance(value,str) and bool(value.strip()) and len(value)<=maxlen,f'Invalid {key}',400)
    return value.strip()
def choice(value,options,name):
    require(value in options, f'Invalid {name}',400); return value
def integer(value,name,minimum=1,maximum=10**12):
    require(type(value) is int and minimum<=value<=maximum,f'Invalid {name}',400); return value
def valid_date(value):
    try: date.fromisoformat(value)
    except (TypeError,ValueError): raise HTTPError(400,'Use a valid YYYY-MM-DD date')
    return value
def safe_url(value):
    require(not value or re.match(r'^https://[^\s]+$',value),'Use an HTTPS URL',400); return value

def pdf_document(title, lines):
    # Dependency-free, multi-page PDF for receipts and text documents.
    chunks=[]
    for line in lines: chunks.extend(textwrap.wrap(str(line),90) or [''])
    pages=[chunks[i:i+44] for i in range(0,len(chunks),44)] or [[]]
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids=[]
    for chunk in pages:
        page_id=len(objects)+1; stream_id=page_id+1; kids.append(f'{page_id} 0 R')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>'.encode())
        def esc(s): return s.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
        text=f'BT /F1 20 Tf 48 790 Td ({esc(title)}) Tj /F1 11 Tf 0 -36 Td '
        text+=' '.join(f'({esc(line)}) Tj 0 -16 Td' for line in chunk)+' ET'
        stream=text.encode('cp1252','replace')
        objects.append(f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream')
    objects[1]=f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {len(kids)} >>'.encode()
    result=b'%PDF-1.4\n'; offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(result)); result+=f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n'
    xref=len(result)
    result+=f'xref\n0 {len(objects)+1}\n0000000000 65535 f \n'.encode()
    result+=b''.join(f'{offset:010} 00000 n \n'.encode() for offset in offsets[1:])
    return result+f'trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF'.encode()

class API:
    def __init__(self,env,db):
        self.env,self.db=env,db
        self.path=unquote(env.get('PATH_INFO','/')).rstrip('/') or '/'
        self.method=env['REQUEST_METHOD']; self.query=parse_qs(env.get('QUERY_STRING',''))
        self.headers=[]; self.user=None; self.session=None
        cookie=SimpleCookie()
        try: cookie.load(env.get('HTTP_COOKIE',''))
        except Exception: pass
        if cookie.get('tv_session'):
            token=hashlib.sha256(cookie['tv_session'].value.encode()).hexdigest()
            session=one(db,'SELECT * FROM sessions WHERE token_hash=? AND expires_at>?',(token,now()))
            if session:
                self.session=session
                self.user=one(db,'SELECT id,name,email,role,phone FROM users WHERE id=?',(session['user_id'],))
        self.data={}
        if self.method in ('POST','PATCH','DELETE','PUT'):
            if self.path != '/api/webhooks/payment':
                origin=env.get('HTTP_ORIGIN')
                expected=os.environ.get('PUBLIC_ORIGIN') or f"{env.get('wsgi.url_scheme','http')}://{env.get('HTTP_HOST','localhost:8000')}"
                require(not origin or origin==expected,'Cross-origin request denied')
                if self.session: require(hmac.compare_digest(env.get('HTTP_X_CSRF_TOKEN',''),self.session['csrf']),'Invalid CSRF token')
            try: length=int(env.get('CONTENT_LENGTH') or 0)
            except ValueError: raise HTTPError(400,'Invalid body')
            require(0<=length<=MAX_BODY,'Request too large',413)
            self.raw=env['wsgi.input'].read(length)
            try: self.data=json.loads(self.raw or b'{}')
            except (ValueError,UnicodeDecodeError): raise HTTPError(400,'Invalid JSON')
            require(isinstance(self.data,dict),'Expected a JSON object',400)
    def auth(self,roles=None):
        require(self.user is not None,'Please sign in',401)
        if roles: require(self.user['role'] in roles)
        return self.user
    def notify(self,user,message,kind,related=None):
        if user: insert(self.db,'notifications',dict(id=uid('ntf'),user_id=user,type=kind,message=message,related_id=related,scheduled_at=now()))
    def log(self,action,kind,id,details=None): audit(self.db,self.user['id'] if self.user else None,action,kind,id,json.dumps(details or {}))
    def get(self,table,id):
        record=one(self.db,f'SELECT * FROM {table} WHERE id=?',(id,)); require(record is not None,'Record not found',404); return record
    def financial_access(self,record):
        self.auth(); require(self.user['role'] in ADMIN or record['payer_id']==self.user['id'])
    def filtered_transactions(self):
        self.auth(ADMIN)
        where=[]; args=[]
        for key,col in [('business','t.business_id'),('status','t.status'),('category','t.category'),('property','t.property_id')]:
            value=self.query.get(key,[''])[0]
            if value: where.append(col+'=?'); args.append(value)
        search=self.query.get('search',[''])[0]
        if search:
            where.append("lower(t.payer_name || ' ' || t.reference || ' ' || t.category) LIKE ?"); args.append('%'+search.lower()+'%')
        for key,op in [('from','>='),('to','<=')]:
            value=self.query.get(key,[''])[0]
            if value: valid_date(value); where.append(f'substr(t.created_at,1,10){op}?'); args.append(value)
        return rows(self.db,'SELECT t.*,b.name business_name,u.name submitter,v.name verifier,r.id receipt_id FROM transactions t JOIN businesses b ON b.id=t.business_id JOIN users u ON u.id=t.submitted_by LEFT JOIN users v ON v.id=t.verified_by LEFT JOIN receipts r ON r.transaction_id=t.id'+(' WHERE '+' AND '.join(where) if where else '')+' ORDER BY t.created_at DESC',args)
    def approve(self,tx,actor):
        require(tx['status']=='Pending Verification','Transaction already reviewed',409)
        receipt=uid('RCP').upper()
        self.db.execute("UPDATE transactions SET status='Approved',verified_by=?,verified_at=? WHERE id=?",(actor,now(),tx['id']))
        insert(self.db,'receipts',dict(id=receipt,transaction_id=tx['id'],created_at=now()))
        if tx['resource_id']:
            self.db.execute('INSERT OR IGNORE INTO entitlements VALUES (?,?,?)',(tx['payer_id'],tx['resource_id'],tx['id']))
        self.notify(tx['payer_id'],f"Payment {tx['reference']} approved. Your receipt is ready.",'payment',tx['id'])
        audit(self.db,actor,'payment.approved','transaction',tx['id'])
        audit(self.db,actor,'receipt.created','receipt',receipt)
        return {'id':tx['id'],'status':'Approved','receipt_id':receipt}
    def route(self):
        p,m,d,db=self.path,self.method,self.data,self.db
        if p=='/api/health': return {'status':'ok'}
        if p=='/api/config' and m=='GET':
            return {'community_url':os.environ.get('COMMUNITY_URL',''),'support_email':os.environ.get('SUPPORT_EMAIL',''),'payment_instructions':os.environ.get('PAYMENT_INSTRUCTIONS','Payment account details are not configured. Do not send real funds.'),'automated_payments':False,'sms_delivery':False,'demo':(DATA/'demo-credentials.json').exists()}
        if p=='/api/auth/me' and m=='GET': return {'user':self.user,'csrf':self.session['csrf'] if self.session else None}
        if p=='/api/auth/login' and m=='POST':
            email=required(d,'email',254).lower(); password=required(d,'password',256)
            key=self.env.get('REMOTE_ADDR','')+'|'+email; stamp=time.time()
            attempt=one(db,'SELECT * FROM login_attempts WHERE key=?',(key,))
            require(not attempt or stamp-attempt['window_start']>900 or attempt['attempts']<10,'Too many attempts. Try again in 15 minutes.',429)
            user=one(db,'SELECT * FROM users WHERE email=?',(email,))
            if not user or not verify_password(password,user['password_hash']):
                if not attempt or stamp-attempt['window_start']>900: db.execute('INSERT OR REPLACE INTO login_attempts VALUES (?,?,?)',(key,1,stamp))
                else: db.execute('UPDATE login_attempts SET attempts=attempts+1 WHERE key=?',(key,))
                audit(db,None,'login.failed','account',email); db.commit()
                raise HTTPError(401,'Email or password is incorrect')
            db.execute('DELETE FROM login_attempts WHERE key=?',(key,))
            token=secrets.token_urlsafe(48); csrf=secrets.token_urlsafe(32)
            insert(db,'sessions',dict(token_hash=hashlib.sha256(token.encode()).hexdigest(),user_id=user['id'],csrf=csrf,expires_at=(datetime.now(timezone.utc)+timedelta(hours=12)).isoformat()))
            secure='; Secure' if os.environ.get('ENVIRONMENT')=='production' else ''
            self.headers.append(('Set-Cookie',f'tv_session={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=43200{secure}'))
            audit(db,user['id'],'login.success','user',user['id'])
            return {'user':{k:user[k] for k in ['id','name','email','role','phone']},'csrf':csrf}
        if p=='/api/auth/logout' and m=='POST':
            if self.session: db.execute('DELETE FROM sessions WHERE token_hash=?',(self.session['token_hash'],))
            self.headers.append(('Set-Cookie','tv_session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0')); return {'ok':True}
        if p=='/api/auth/register' and m=='POST':
            name=required(d,'name',100); email=required(d,'email',254).lower(); password=required(d,'password',256)
            require(re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$',email),'Invalid email',400)
            require(len(password)>=12,'Use at least 12 characters for your password',400)
            require(not one(db,'SELECT id FROM users WHERE email=?',(email,)),'Email is already registered',409)
            id=uid('usr'); insert(db,'users',dict(id=id,name=name,email=email,password_hash=password_hash(password),role='customer',phone=str(d.get('phone',''))[:40],created_at=now()))
            self.log('account.registered','user',id); return {'id':id}
        if p=='/api/auth/password' and m=='POST':
            self.auth(); old=required(d,'current_password',256); new=required(d,'new_password',256)
            require(len(new)>=12,'Use at least 12 characters',400)
            stored=self.get('users',self.user['id']); require(verify_password(old,stored['password_hash']),'Current password is incorrect',400)
            db.execute('UPDATE users SET password_hash=? WHERE id=?',(password_hash(new),self.user['id']))
            db.execute('DELETE FROM sessions WHERE user_id=? AND token_hash!=?',(self.user['id'],self.session['token_hash']))
            self.log('password.changed','user',self.user['id']); return {'ok':True}
        if p=='/api/resources' and m=='GET':
            result=rows(db,"SELECT id,title,department,level,category,description,tags,year,price,status,preview,created_at FROM resources ORDER BY created_at")
            for r in result: r['entitled']=bool(self.user and one(db,'SELECT * FROM entitlements WHERE user_id=? AND resource_id=?',(self.user['id'],r['id'])))
            return result
        if p=='/api/resources' and m=='POST':
            self.auth(ADMIN); fid=required(d,'file_id'); file=self.get('files',fid); require(file['purpose']=='resource','Select a resource file',400)
            record=dict(id=uid('res'),title=required(d,'title',180),department=required(d,'department',100),level=required(d,'level',60),category=required(d,'category',80),description=required(d,'description'),price=integer(d.get('price'),'price'),preview=str(d.get('preview',''))[:2000],file_id=fid,created_at=now())
            insert(db,'resources',record); self.log('resource.created','resource',record['id']); return record
        if p.startswith('/api/resources/') and p.endswith('/download') and m=='GET':
            self.auth(); rid=p.split('/')[3]; resource=self.get('resources',rid)
            require(self.user['role'] in ADMIN or one(db,'SELECT * FROM entitlements WHERE user_id=? AND resource_id=?',(self.user['id'],rid)),'Purchase must be approved before downloading')
            return self.file_response(resource['file_id'])
        if p=='/api/properties' and m=='GET':
            result=rows(db,'SELECT * FROM properties ORDER BY created_at')
            for prop in result:
                if not self.user or self.user['role'] not in HOUSING: prop.pop('agent_id',None)
                prop['amenities']=json.loads(prop['amenities']); prop['units']=rows(db,'SELECT id,name,price,status FROM units WHERE property_id=?',(prop['id'],))
            return result
        if p=='/api/properties' and m=='POST':
            self.auth(HOUSING)
            source=choice(d.get('source'),('Direct / Verified','Agent-supplied / Unconfirmed'),'source')
            agent=d.get('agent_id') or None
            if source.startswith('Agent'): require(agent is not None,'Agent source required',400); self.get('agents',agent)
            record=dict(id=uid('prop'),title=required(d,'title',180),type=required(d,'type',80),location=required(d,'location',160),description=required(d,'description'),price=integer(d.get('price'),'price'),bedrooms=integer(d.get('bedrooms',0),'bedrooms',0,30),area=integer(d.get('area',0),'area',0,10000000),availability=choice(d.get('availability'),('Available','Pending Verification','Unavailable','Occupied'),'availability'),source=source,agent_id=agent,amenities=json.dumps(d.get('amenities',[])),image='/shared/web/images/palm.svg',video=safe_url(str(d.get('video',''))),created_at=now(),last_checked=now())
            insert(db,'properties',record); self.log('property.created','property',record['id']); return record
        if re.fullmatch('/api/properties/[^/]+/qr',p) and m=='GET':
            self.auth(HOUSING); prop=self.get('properties',p.split('/')[3])
            try:
                from reportlab.pdfgen import canvas
                from reportlab.graphics.barcode.qr import QrCodeWidget
                from reportlab.graphics.shapes import Drawing
                from reportlab.graphics import renderPDF
            except ImportError: raise HTTPError(503,'QR PDF generation requires reportlab. Install requirements.txt.')
            origin=os.environ.get('PUBLIC_ORIGIN','http://localhost:8000').rstrip('/')
            unit_id=self.query.get('unit',[''])[0]
            if unit_id: require(self.get('units',unit_id)['property_id']==prop['id'],'Unit does not belong to property',400)
            url=origin+'/tg-housing/?property='+prop['id']+('&unit='+unit_id if unit_id else '')+'#portal'
            out=io.BytesIO(); page=canvas.Canvas(out,pagesize=(595,842))
            page.setTitle('TG Housing tenant onboarding')
            page.setFont('Helvetica-Bold',24); page.drawString(50,760,'Welcome to TG Housing')
            page.setFont('Helvetica',14); page.drawString(50,720,prop['title'][:65])
            code=QrCodeWidget(url); bounds=code.getBounds(); size=260
            drawing=Drawing(size,size,transform=[size/(bounds[2]-bounds[0]),0,0,size/(bounds[3]-bounds[1]),0,0]); drawing.add(code)
            renderPDF.draw(drawing,page,165,390)
            page.setFont('Helvetica',12); page.drawString(50,340,'Scan to sign in or request tenant onboarding.')
            page.setFont('Helvetica',10); page.drawString(50,310,'Your identity and tenancy must still be verified by your housing manager.')
            page.drawString(50,280,'Property reference: '+prop['id']+(' / Unit: '+unit_id if unit_id else ''))
            for i,line in enumerate(textwrap.wrap(url,90)): page.drawString(50,250-i*16,line)
            page.save(); self.log('qr.generated','property',prop['id'])
            return (out.getvalue(),'application/pdf',prop['id']+'-onboarding.pdf')
        if re.fullmatch('/api/properties/[^/]+',p) and m=='PATCH':
            self.auth(HOUSING); prop=self.get('properties',p.split('/')[-1]); state=choice(d.get('availability'),('Available','Pending Verification','Unavailable','Occupied'),'availability')
            db.execute('UPDATE properties SET availability=?,last_checked=? WHERE id=?',(state,now(),prop['id'])); self.log('property.availability','property',prop['id'],{'before':prop['availability'],'after':state}); return {'ok':True}
        if p=='/api/agents':
            self.auth(HOUSING)
            if m=='GET': return rows(db,'SELECT * FROM agents')
            if m=='POST':
                record=dict(id=uid('agent'),name=required(d,'name',100),phone=required(d,'phone',40),notes=str(d.get('notes',''))[:2000],commission=str(d.get('commission',''))[:200])
                insert(db,'agents',record); self.log('agent.created','agent',record['id']); return record
        if p=='/api/units' and m=='POST':
            self.auth(HOUSING); prop=self.get('properties',required(d,'property_id'))
            record=dict(id=uid('unit'),property_id=prop['id'],name=required(d,'name',100),price=integer(d.get('price'),'price'),status='Available')
            insert(db,'units',record); self.log('unit.created','unit',record['id']); return record
        if re.fullmatch('/api/tenancies/[^/]+',p) and m=='PATCH':
            self.auth(HOUSING); tenancy=self.get('tenancies',p.split('/')[-1])
            due=valid_date(d.get('due_date',tenancy['due_date'])); rent=integer(d.get('rent',tenancy['rent']),'rent')
            status=choice(d.get('status',tenancy['status']),('Active','Ended'),'status')
            if status=='Active' and tenancy['status']=='Ended' and tenancy['unit_id']:
                require(self.get('units',tenancy['unit_id'])['status']=='Available','Unit is not available',409)
            db.execute('UPDATE tenancies SET due_date=?,rent=?,status=?,ends_on=? WHERE id=?',(due,rent,status,date.today().isoformat() if status=='Ended' else None,tenancy['id']))
            if tenancy['unit_id']: db.execute('UPDATE units SET status=? WHERE id=?',('Available' if status=='Ended' else 'Occupied',tenancy['unit_id']))
            self.log('tenancy.updated','tenancy',tenancy['id'],{'due_date':due,'rent':rent,'status':status}); return {'ok':True}
        if re.fullmatch('/api/units/[^/]+',p) and m=='PATCH':
            self.auth(HOUSING); unit=self.get('units',p.split('/')[-1]); state=choice(d.get('status'),('Available','Occupied','Maintenance'),'status')
            if state!='Occupied': require(not one(db,"SELECT id FROM tenancies WHERE unit_id=? AND status='Active'",(unit['id'],)),'Unit has an active tenancy',409)
            db.execute('UPDATE units SET status=? WHERE id=?',(state,unit['id'])); self.log('unit.status','unit',unit['id'],{'status':state}); return {'ok':True}
        if p=='/api/requests':
            self.auth()
            if m=='POST':
                ids=d.get('property_ids',[]); require(isinstance(ids,list) and 1<=len(ids)<=10 and all(isinstance(x,str) for x in ids) and len(set(ids))==len(ids),'Choose 1–10 distinct properties',400)
                for id in ids: require(self.get('properties',id)['availability'] not in ('Unavailable','Occupied'),'A selected property is no longer available',409)
                record=dict(id=uid('req'),user_id=self.user['id'],notes=str(d.get('notes',''))[:2000],contact_method=choice(d.get('contact_method'),('Email','Phone','WhatsApp'),'contact method'),created_at=now())
                insert(db,'property_requests',record)
                for id in ids: insert(db,'request_properties',dict(request_id=record['id'],property_id=id))
                self.log('request.submitted','request',record['id']); return record
            if m=='GET':
                staff=self.user['role'] in HOUSING
                result=rows(db,'SELECT r.*,u.name customer,u.email,u.phone FROM property_requests r JOIN users u ON u.id=r.user_id'+('' if staff else ' WHERE user_id=?')+' ORDER BY created_at DESC',() if staff else (self.user['id'],))
                for r in result: r['properties']=rows(db,'SELECT p.id,p.title,p.availability,rp.outcome FROM request_properties rp JOIN properties p ON p.id=rp.property_id WHERE rp.request_id=?',(r['id'],))
                return result
        if re.fullmatch('/api/requests/[^/]+',p) and m=='PATCH':
            self.auth(HOUSING); r=self.get('property_requests',p.split('/')[-1]); state=choice(d.get('status'),('Submitted','Reviewing','Availability Checking','Options Confirmed','Partially Available','None Available','Customer Contacted','Closed'),'status')
            db.execute('UPDATE property_requests SET status=? WHERE id=?',(state,r['id'])); self.notify(r['user_id'],f'Your housing request is now: {state}','request',r['id']); self.log('request.updated','request',r['id'],{'status':state}); return {'ok':True}
        if p=='/api/events':
            if m=='GET':
                public=self.query.get('public',[''])[0]=='1'
                if public or not self.user or self.user['role'] not in STAFF: return rows(db,"SELECT * FROM events WHERE status='Published' ORDER BY date")
                return rows(db,'SELECT * FROM events'+(' WHERE creator_id=?' if self.user['role']=='event_creator' else '')+' ORDER BY date',(self.user['id'],) if self.user['role']=='event_creator' else ())
            if m=='POST':
                self.auth(STAFF); event_date=required(d,'date',32)
                try: datetime.fromisoformat(event_date)
                except ValueError: raise HTTPError(400,'Invalid event date')
                record=dict(id=uid('event'),system=choice(d.get('system'),('global','housing'),'system'),title=required(d,'title',180),organizer=required(d,'organizer',100),date=event_date,location=required(d,'location',180),description=required(d,'description'),link=safe_url(str(d.get('link',''))),status=choice(d.get('status','Draft'),('Draft','Pending Review'),'status'),creator_id=self.user['id'],created_at=now())
                insert(db,'events',record); self.log('event.created','event',record['id']); return record
        if re.fullmatch('/api/events/[^/]+',p) and m=='PATCH':
            self.auth(STAFF); event=self.get('events',p.split('/')[-1]); state=d.get('status')
            if self.user['role']=='event_creator':
                require(event['creator_id']==self.user['id']); require(event['status'] in ('Draft','Rejected'),'Submitted events are locked pending review',409)
                choice(state,('Draft','Pending Review'),'status')
            else:
                choice(state,('Draft','Pending Review','Published','Rejected'),'status')
                if state in ('Published','Rejected'): require(event['status']=='Pending Review','Only submitted events may be reviewed',409)
            reason=str(d.get('reason',''))[:2000]
            if state=='Rejected': require(bool(reason),'Rejection reason required',400)
            db.execute('UPDATE events SET status=?,approved_by=?,reason=?,title=?,description=? WHERE id=?',(state,self.user['id'] if state=='Published' else None,reason,str(d.get('title',event['title']))[:180],str(d.get('description',event['description']))[:2000],event['id']))
            self.log('event.'+state.lower().replace(' ','_'),'event',event['id']); return {'ok':True}
        if p=='/api/payments' and m=='POST':
            self.auth(); require(self.user['role'] not in ('event_creator',),'Event creators cannot submit financial records')
            tid=uid('txn'); resource_id=d.get('resource_id'); tenancy_id=d.get('tenancy_id'); is_admin=self.user['role'] in ADMIN
            require(not(resource_id and tenancy_id),'Choose a single payment context',400)
            property_id=None; business='global'; payer=self.user['id']; name=self.user['name']; category='Resource sale'; direction='Income'
            if resource_id:
                resource=self.get('resources',resource_id); require(resource['status']=='Available','Resource unavailable',409); amount=resource['price']
                require(not one(db,'SELECT * FROM entitlements WHERE user_id=? AND resource_id=?',(payer,resource_id)),'You already own this resource',409)
            elif tenancy_id:
                tenancy=self.get('tenancies',tenancy_id); require(is_admin or tenancy['user_id']==self.user['id']); require(tenancy['status']=='Active','Tenancy is not active',409)
                payer=tenancy['user_id']; name=self.get('users',payer)['name']; amount=integer(d.get('amount'),'amount'); property_id=tenancy['property_id']; business='housing'; category='Rent'
            else:
                self.auth(ADMIN); amount=integer(d.get('amount'),'amount'); business=required(d,'business_id'); self.get('businesses',business); category=required(d,'category',100); direction=choice(d.get('direction'),('Income','Expense'),'direction'); name=required(d,'payer_name',100); payer=None; property_id=d.get('property_id') or None
                if property_id: self.get('properties',property_id)
            if tenancy_id: require(bool(re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',str(d.get('period','')))),'Specify the rent period as YYYY-MM',400)
            reference=required(d,'reference',150); method=choice(d.get('method','Mobile Money'),('Mobile Money','Bank transfer','Cash','Other'),'method')
            require(not one(db,'SELECT id FROM transactions WHERE reference=? AND submitted_by=? AND status!=?',(reference,self.user['id'],'Rejected')),'This reference has already been submitted',409)
            evidence=d.get('evidence_id') or None
            if evidence:
                file=self.get('files',evidence); require(file['owner_id']==self.user['id'] and file['purpose']=='evidence','Invalid payment evidence',400)
            if not is_admin: require(evidence is not None,'Upload payment evidence for review',400)
            correction=d.get('correction_of') or None
            if correction: self.auth(ADMIN); require(self.get('transactions',correction)['status']=='Approved','Only approved records can be adjusted',400)
            record=dict(id=tid,business_id=business,direction=direction,category=category,amount=amount,payer_id=payer,payer_name=name,property_id=property_id,tenancy_id=tenancy_id,resource_id=resource_id,period=str(d.get('period',''))[:100],method=method,reference=reference,evidence_id=evidence,status='Pending Verification',submitted_by=self.user['id'],notes=str(d.get('notes',''))[:2000],created_at=now(),correction_of=correction)
            insert(db,'transactions',record); self.log('payment.submitted','transaction',tid); return record
        if p=='/api/transactions' and m=='GET': return self.filtered_transactions()
        if p=='/api/my/payments' and m=='GET':
            self.auth(); return rows(db,'SELECT t.*,r.id receipt_id FROM transactions t LEFT JOIN receipts r ON r.transaction_id=t.id WHERE payer_id=? ORDER BY created_at DESC',(self.user['id'],))
        if re.fullmatch('/api/transactions/[^/]+/review',p) and m=='POST':
            self.auth(ADMIN); tx=self.get('transactions',p.split('/')[3]); decision=choice(d.get('decision'),('Approved','Rejected'),'decision')
            require(tx['status']=='Pending Verification','Transaction already reviewed',409)
            if decision=='Approved': return self.approve(tx,self.user['id'])
            reason=required(d,'reason'); db.execute("UPDATE transactions SET status='Rejected',verified_by=?,verified_at=?,rejection_reason=? WHERE id=?",(self.user['id'],now(),reason,tx['id']))
            self.notify(tx['payer_id'],f'Payment rejected: {reason}','payment',tx['id']); self.log('payment.rejected','transaction',tx['id'],{'reason':reason}); return {'ok':True}
        if re.fullmatch('/api/receipts/[^/]+',p) and m=='GET':
            receipt=self.get('receipts',p.split('/')[-1]); tx=self.get('transactions',receipt['transaction_id']); self.financial_access(tx)
            business=self.get('businesses',tx['business_id']); prop=self.get('properties',tx['property_id'])['title'] if tx['property_id'] else 'Not applicable'
            return (pdf_document(business['name']+' | Payment receipt',[f"Receipt: {receipt['id']}",f"Transaction: {tx['id']}",f"Payer: {tx['payer_name']}",f"Property: {prop}",f"Amount: {tx['amount']:,} {tx['currency']}",f"Period: {tx['period'] or 'Not specified'}",f"Method: {tx['method']}",f"Reference: {tx['reference']}",f"Approved: {tx['verified_at'] or receipt['created_at']}",f"Verified by: {self.get('users',tx['verified_by'])['name'] if tx['verified_by'] else 'Provider'}",'', 'This receipt is linked to a verified transaction.']), 'application/pdf', receipt['id']+'.pdf')
        if p=='/api/files' and m=='POST':
            self.auth(); purpose=choice(d.get('purpose'),('evidence','document','resource'),'purpose')
            if purpose=='resource': self.auth(ADMIN)
            if purpose=='document': self.auth(HOUSING+('tenant',))
            try: content=base64.b64decode(required(d,'content',MAX_BODY),validate=True)
            except ValueError: raise HTTPError(400,'Invalid file encoding')
            require(0<len(content)<=8*1024*1024,'File must be under 8 MB',400)
            mime=d.get('mime'); allowed={'application/pdf':b'%PDF-','image/png':b'\x89PNG\r\n\x1a\n','image/jpeg':b'\xff\xd8\xff'}
            if purpose=='resource' and mime in ('application/zip','application/x-zip-compressed'):
                try:
                    with zipfile.ZipFile(io.BytesIO(content)) as archive:
                        entries=archive.infolist()
                        require(0<len(entries)<=200 and sum(x.file_size for x in entries)<=50*1024*1024,'Archive exceeds the 200-file / 50 MB expanded limit',400)
                        require(all(not x.filename.startswith(('/', '\\')) and '..' not in x.filename.replace('\\','/').split('/') and not x.flag_bits&1 for x in entries),'Unsafe or encrypted archive',400)
                        require(archive.testzip() is None,'Corrupt archive',400)
                    mime='application/zip'
                except (zipfile.BadZipFile,RuntimeError,NotImplementedError): raise HTTPError(400,'Invalid ZIP archive')
            else:
                require(mime in allowed and content.startswith(allowed[mime]),'Upload a PDF, PNG, JPEG, or a resource ZIP with matching file content',400)
            fid=uid('file'); name=re.sub(r'[^a-zA-Z0-9._ -]','_',required(d,'name',180))
            insert(db,'files',dict(id=fid,owner_id=self.user['id'],name=name,mime=mime,size=len(content),purpose=purpose,created_at=now()))
            (DATA/'files').mkdir(exist_ok=True); (DATA/'files'/fid).write_bytes(content); self.log('file.uploaded','file',fid); return {'id':fid,'name':name}
        if re.fullmatch('/api/files/[^/]+',p) and m=='GET':
            self.auth(); file=self.get('files',p.split('/')[-1]); allowed=self.user['role'] in ADMIN or file['owner_id']==self.user['id']
            if file['purpose']=='document': allowed=allowed or self.user['role'] in HOUSING or bool(one(db,'SELECT id FROM documents WHERE file_id=? AND tenant_id=?',(file['id'],self.user['id'])))
            require(allowed); return self.file_response(file['id'])
        if p=='/api/tenant' and m=='GET':
            self.auth(); tenancies=rows(db,'SELECT t.*,p.title property_title,p.location,u.name unit_name FROM tenancies t JOIN properties p ON p.id=t.property_id LEFT JOIN units u ON u.id=t.unit_id WHERE t.user_id=?',(self.user['id'],))
            return {'profile':self.user,'tenancies':tenancies,'onboarding':rows(db,'SELECT * FROM onboarding WHERE user_id=?',(self.user['id'],)),'documents':rows(db,'SELECT * FROM documents WHERE tenant_id=?',(self.user['id'],))}
        if p=='/api/tenants' and m=='GET':
            self.auth(HOUSING); return rows(db,"SELECT u.id,u.name,u.email,u.phone,t.id tenancy_id,t.property_id,t.unit_id,t.due_date,t.rent,t.status,p.title property_title FROM users u LEFT JOIN tenancies t ON t.user_id=u.id LEFT JOIN properties p ON p.id=t.property_id WHERE u.role='tenant'")
        if p=='/api/onboarding':
            self.auth()
            if m=='POST':
                prop=self.get('properties',required(d,'property_id')); unit_id=d.get('unit_id') or None
                if unit_id: require(self.get('units',unit_id)['property_id']==prop['id'],'Unit does not belong to this property',400)
                require(not one(db,"SELECT id FROM onboarding WHERE user_id=? AND status='Pending'",(self.user['id'],)),'You already have an onboarding request awaiting review',409)
                record=dict(id=uid('onboard'),user_id=self.user['id'],property_id=prop['id'],unit_id=unit_id,notes=str(d.get('notes',''))[:2000],created_at=now())
                insert(db,'onboarding',record); self.log('onboarding.submitted','onboarding',record['id']); return record
            self.auth(HOUSING); return rows(db,'SELECT o.*,u.name,u.email,p.title property_title FROM onboarding o JOIN users u ON u.id=o.user_id JOIN properties p ON p.id=o.property_id ORDER BY o.created_at DESC')
        if re.fullmatch('/api/onboarding/[^/]+/review',p) and m=='POST':
            self.auth(HOUSING); req=self.get('onboarding',p.split('/')[3]); require(req['status']=='Pending','Already reviewed',409)
            decision=choice(d.get('decision'),('Approved','Rejected'),'decision')
            if decision=='Approved':
                user=self.get('users',req['user_id']); require(user['role'] in ('customer','tenant'),'Staff cannot be converted into tenants',409)
                if req['unit_id']: require(self.get('units',req['unit_id'])['status']=='Available','Unit is not available',409)
                tid=uid('tenancy'); insert(db,'tenancies',dict(id=tid,user_id=req['user_id'],property_id=req['property_id'],unit_id=req['unit_id'],starts_on=valid_date(d.get('starts_on')),due_date=valid_date(d.get('due_date')),rent=integer(d.get('rent'),'rent')))
                db.execute("UPDATE users SET role='tenant' WHERE id=?",(req['user_id'],))
                if req['unit_id']: db.execute("UPDATE units SET status='Occupied' WHERE id=?",(req['unit_id'],))
            db.execute('UPDATE onboarding SET status=? WHERE id=?',(decision,req['id'])); self.log('onboarding.reviewed','onboarding',req['id'],{'decision':decision}); self.notify(req['user_id'],f'Your tenancy onboarding was {decision.lower()}.','onboarding',req['id']); return {'ok':True}
        if p=='/api/documents' and m=='POST':
            self.auth(HOUSING); tenant=self.get('users',required(d,'tenant_id')); require(tenant['role']=='tenant','Select a tenant',400)
            fid=d.get('file_id') or None
            if fid: require(self.get('files',fid)['purpose']=='document','Invalid document file',400)
            record=dict(id=uid('doc'),tenant_id=tenant['id'],title=required(d,'title',180),file_id=fid,content=str(d.get('content',''))[:20000],signature=None,created_at=now())
            require(fid or record['content'],'Upload a document or enter its content',400); insert(db,'documents',record); self.log('document.created','document',record['id']); self.notify(tenant['id'],'A new document is available in your portal.','document',record['id']); return record
        if re.fullmatch('/api/documents/[^/]+',p):
            self.auth(); doc=self.get('documents',p.split('/')[-1]); require(self.user['role'] in HOUSING or doc['tenant_id']==self.user['id'])
            if m=='POST':
                require(doc['tenant_id']==self.user['id']); require(not doc['signature'],'Document already acknowledged',409)
                db.execute('UPDATE documents SET signature=? WHERE id=?',(required(d,'signature',180)+' | '+now(),doc['id'])); self.log('document.acknowledged','document',doc['id']); return {'ok':True}
            if m=='GET':
                if doc['file_id']: return self.file_response(doc['file_id'])
                return (pdf_document(doc['title'],[doc['content'],'',f"Acknowledgment: {doc['signature'] or 'Pending'}",'Typed acknowledgment; not a certified electronic signature.']),'application/pdf',doc['id']+'.pdf')
        if p=='/api/notifications' and m=='GET':
            self.auth(); return rows(db,'SELECT * FROM notifications WHERE user_id=? ORDER BY scheduled_at DESC',(self.user['id'],))
        if re.fullmatch('/api/notifications/[^/]+/read',p) and m=='POST':
            self.auth(); n=self.get('notifications',p.split('/')[3]); require(n['user_id']==self.user['id']); db.execute('UPDATE notifications SET read_at=? WHERE id=?',(now(),n['id'])); return {'ok':True}
        if p=='/api/tasks':
            self.auth(ADMIN)
            if m=='GET': return rows(db,'SELECT t.*,u.name assignee FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to ORDER BY t.created_at DESC')
            if m=='POST':
                assignee=d.get('assigned_to') or None
                if assignee: require(self.get('users',assignee)['role']=='management_admin','Assign a management admin',400)
                record=dict(id=uid('task'),title=required(d,'title',180),description=str(d.get('description',''))[:2000],priority=choice(d.get('priority'),('Low','Medium','High'),'priority'),assigned_to=assignee,due_date=valid_date(d['due_date']) if d.get('due_date') else None,status='Backlog',business_id=d.get('business_id') or None,created_by=self.user['id'],created_at=now())
                insert(db,'tasks',record); self.log('task.created','task',record['id']); return record
        if re.fullmatch('/api/tasks/[^/]+',p) and m=='PATCH':
            self.auth(ADMIN); task=self.get('tasks',p.split('/')[-1]); state=choice(d.get('status'),('Backlog','Planned','In Progress','Blocked','Review','Completed','Cancelled'),'status'); db.execute('UPDATE tasks SET status=? WHERE id=?',(state,task['id'])); self.log('task.updated','task',task['id'],{'status':state}); return {'ok':True}
        if p=='/api/comments':
            self.auth(ADMIN); kind=d.get('object_type') if m=='POST' else self.query.get('type',[''])[0]; id=d.get('object_id') if m=='POST' else self.query.get('id',[''])[0]
            table={'transaction':'transactions','task':'tasks','property':'properties','tenant':'users'}.get(kind); require(table is not None,'Invalid comment target',400); self.get(table,id)
            if m=='GET': return rows(db,'SELECT c.*,u.name author FROM comments c JOIN users u ON u.id=c.author_id WHERE object_type=? AND object_id=? ORDER BY created_at',(kind,id))
            if m=='POST':
                record=dict(id=uid('comment'),object_type=kind,object_id=id,author_id=self.user['id'],content=required(d,'content'),created_at=now()); insert(db,'comments',record); self.log('comment.created',kind,id); return record
        if p=='/api/admins' and m=='GET':
            self.auth(ADMIN); return rows(db,"SELECT id,name,email,role FROM users WHERE role='management_admin'")
        if p=='/api/businesses':
            self.auth(ADMIN)
            if m=='GET': return rows(db,'SELECT * FROM businesses')
            if m=='POST':
                r=dict(id=uid('biz'),name=required(d,'name',100)); insert(db,'businesses',r); self.log('business.created','business',r['id']); return r
        if p=='/api/audit' and m=='GET':
            self.auth(ADMIN); return rows(db,'SELECT a.*,u.name actor FROM audit_logs a LEFT JOIN users u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 500')
        if p=='/api/reports.csv' and m=='GET':
            result=self.filtered_transactions(); out=io.StringIO(); fields=['id','business_name','direction','category','amount','currency','payer_name','status','reference','submitter','verifier','created_at']
            writer=csv.DictWriter(out,fieldnames=fields,extrasaction='ignore'); writer.writeheader()
            for record in result:
                writer.writerow({k:("'"+str(record.get(k,'')) if str(record.get(k,'')).startswith(('=','+','-','@','\t','\r')) else record.get(k,'')) for k in fields})
            return (out.getvalue().encode(),'text/csv','techverse-transactions.csv')
        if p=='/api/insights' and m=='GET':
            result=self.filtered_transactions(); income=sum(t['amount'] for t in result if t['status']=='Approved' and t['direction']=='Income'); expense=sum(t['amount'] for t in result if t['status']=='Approved' and t['direction']=='Expense')
            return {'income':income,'expenses':expense,'net':income-expense,'pending':sum(t['status']=='Pending Verification' for t in result),'sources':[t['id'] for t in result if t['status']=='Approved'],'description':'Deterministic, read-only analysis of the filtered ledger. No language model is configured.'}
        if p=='/api/inquiries':
            if m=='POST':
                r=dict(id=uid('inq'),name=required(d,'name',100),email=required(d,'email',254),topic=required(d,'topic',100),message=required(d,'message'),created_at=now()); insert(db,'inquiries',r); self.log('inquiry.created','inquiry',r['id']); return {'id':r['id']}
            self.auth(ADMIN); return rows(db,'SELECT * FROM inquiries ORDER BY created_at DESC')
        if p=='/api/webhooks/payment': raise HTTPError(503,'Payment provider integration is not configured; no automated payments are accepted')
        raise HTTPError(404,'Endpoint not found')
    def file_response(self,fid):
        file=self.get('files',fid); path=DATA/'files'/file['id']; require(path.is_file(),'File unavailable',404)
        return (path.read_bytes(),file['mime'],file['name'])

def application(env,start_response):
    headers=[('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','same-origin'),('Cache-Control','no-store'),('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; media-src 'self' https:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"),('Permissions-Policy','camera=(), microphone=(), geolocation=()')]
    if os.environ.get('ENVIRONMENT')=='production': headers.append(('Strict-Transport-Security','max-age=31536000; includeSubDomains'))
    status=200; content_type='application/json; charset=utf-8'; db=None
    try:
        if env.get('PATH_INFO','').startswith('/api/'):
            db=connect(); db.execute('BEGIN IMMEDIATE') if env['REQUEST_METHOD']!='GET' else None
            api=API(env,db); result=api.route(); db.commit(); headers+=api.headers
            if isinstance(result,tuple):
                body,content_type,name=result; headers.append(('Content-Disposition','attachment; filename="'+re.sub(r'[^\w. -]','_',name)+'"'))
            else: body=json.dumps(result).encode()
        else:
            require(env['REQUEST_METHOD']=='GET','Method not allowed',405)
            path=unquote(env.get('PATH_INFO','/'))
            if path=='/':
                status=302; headers.append(('Location','/techverse-global/')); body=b''
            else:
                parts=path.strip('/').split('/'); allowed=parts[0] in ('techverse-global','tg-housing','tg-management') or parts[:2]==['shared','web']
                require(allowed,'Not found',404)
                base=ROOT/parts[0] if parts[0]!='shared' else ROOT/'shared'/'web'
                target=(ROOT/path.lstrip('/')).resolve()
                require(target.is_relative_to(base.resolve()),'Not found',404)
                if target.is_dir(): target=target/'index.html'
                require(target.is_file() and target.suffix in ('.html','.js','.css','.svg','.png','.jpg','.jpeg','.webp','.ttf','.woff2','.webmanifest','.ico'),'Not found',404)
                body=target.read_bytes(); content_type=mimetypes.guess_type(str(target))[0] or 'application/octet-stream'
    except HTTPError as error: status=error.status; body=json.dumps({'error':error.message}).encode()
    except sqlite3.IntegrityError:
        status=409; body=json.dumps({'error':'The operation conflicts with an existing record or a data integrity rule.'}).encode()
    except Exception:
        import traceback; traceback.print_exc(); status=500; body=json.dumps({'error':'An unexpected error occurred. Please try again.'}).encode()
    finally:
        if db: db.close()
    headers.extend([('Content-Type',content_type),('Content-Length',str(len(body)))])
    phrases={200:'OK',302:'Found',400:'Bad Request',401:'Unauthorized',403:'Forbidden',404:'Not Found',405:'Method Not Allowed',409:'Conflict',413:'Payload Too Large',429:'Too Many Requests',500:'Internal Server Error',503:'Service Unavailable'}
    start_response(f'{status} {phrases.get(status,"Error")}',headers); return [body]
