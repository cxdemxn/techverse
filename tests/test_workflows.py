import base64, io, json, os, tempfile, unittest, sqlite3
from datetime import date, timedelta
_temp=tempfile.TemporaryDirectory(); os.environ['TECHVERSE_DATA_DIR']=_temp.name
from shared.api.app import application
from shared.api.database import connect, one, rows, DATA, now
from shared.api.seed import seed
from shared.api.reminders import run as reminders

class Client:
    def __init__(self): self.cookie='';self.csrf=''
    def request(self,path,method='GET',body=None,headers=None):
        route,_,query=path.partition('?'); raw=json.dumps(body or {}).encode()
        env={'REQUEST_METHOD':method,'PATH_INFO':route,'QUERY_STRING':query,'CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'wsgi.url_scheme':'http','HTTP_HOST':'localhost:8000','REMOTE_ADDR':'127.0.0.1','HTTP_COOKIE':self.cookie,'HTTP_X_CSRF_TOKEN':self.csrf}
        env.update(headers or {}); result={}
        def start(status,headers): result['status']=int(status.split()[0]);result['headers']=dict(headers)
        content=b''.join(application(env,start)); result['body']=content
        if 'Set-Cookie' in result['headers']: self.cookie=result['headers']['Set-Cookie'].split(';')[0]
        if result['headers']['Content-Type'].startswith('application/json'):
            result['data']=json.loads(content)
            if isinstance(result['data'],dict) and result['data'].get('csrf'): self.csrf=result['data']['csrf']
        return result
    def login(self,email):
        c=next(c for c in credentials if c['email']==email); response=self.request('/api/auth/login','POST',c); assert response['status']==200,response; return self
    def upload(self):
        return self.request('/api/files','POST',{'name':'evidence.pdf','mime':'application/pdf','purpose':'evidence','content':base64.b64encode(b'%PDF-1.4\nTest evidence').decode()})['data']['id']
seed();credentials=json.loads((DATA/'demo-credentials.json').read_text())
class Workflows(unittest.TestCase):
    def setUp(self):
        self.admin=Client().login('admin1@techverse.local');self.tenant=Client().login('amara@example.test');self.other=Client().login('kofi@example.test');self.creator=Client().login('events1@techverse.local');self.customer=Client().login('alex@example.test')
    def payment(self,client=None,**extra):
        client=client or self.tenant
        import uuid
        data={'tenancy_id':'tenancy-1','amount':25000,'period':date.today().strftime('%Y-%m'),'reference':'TEST-'+uuid.uuid4().hex,'method':'Mobile Money','evidence_id':client.upload()};data.update(extra)
        return client.request('/api/payments','POST',data)
    def test_tenant_isolation(self):
        data=self.tenant.request('/api/tenant')['data']; self.assertEqual({t['user_id'] for t in data['tenancies']},{'tenant-1'})
        self.assertEqual(self.tenant.request('/api/tenants')['status'],403)
        self.assertEqual(self.payment(self.other)['status'],403)
        self.assertEqual(Client().request('/api/tenant')['status'],401)
    def test_payment_to_management_receipt_and_idempotency(self):
        submitted=self.payment();self.assertEqual(submitted['status'],200);id=submitted['data']['id']
        self.assertTrue(any(t['id']==id for t in self.admin.request('/api/transactions')['data']))
        self.assertEqual(self.tenant.request(f'/api/transactions/{id}/review','POST',{'decision':'Approved'})['status'],403)
        review=self.admin.request(f'/api/transactions/{id}/review','POST',{'decision':'Approved'}); self.assertEqual(review['status'],200)
        rid=review['data']['receipt_id']; receipt=self.tenant.request('/api/receipts/'+rid)
        self.assertTrue(receipt['body'].startswith(b'%PDF-1.4'));self.assertEqual(self.other.request('/api/receipts/'+rid)['status'],403)
        self.assertEqual(self.admin.request(f'/api/transactions/{id}/review','POST',{'decision':'Approved'})['status'],409)
        with connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM receipts WHERE transaction_id=?',(id,)).fetchone()[0],1)
            with self.assertRaises(sqlite3.IntegrityError):db.execute('UPDATE transactions SET amount=1 WHERE id=?',(id,))
            actions=[r['action'] for r in rows(db,'SELECT action FROM audit_logs WHERE object_id=?',(id,))];self.assertIn('payment.approved',actions)
    def test_resource_entitlement(self):
        self.assertEqual(self.customer.request('/api/resources/res-2/download')['status'],403)
        payment=self.payment(self.customer,tenancy_id=None,resource_id='res-2',amount=1);self.assertEqual(payment['data']['amount'],12000)
        id=payment['data']['id'];self.admin.request(f'/api/transactions/{id}/review','POST',{'decision':'Approved'})
        self.assertEqual(self.customer.request('/api/resources/res-2/download')['status'],200)
        self.assertEqual(self.tenant.request('/api/resources/res-2/download')['status'],403)
    def test_event_creator_separation_and_publication(self):
        self.assertEqual(self.creator.request('/api/transactions')['status'],403);self.assertEqual(self.creator.request('/api/tenants')['status'],403)
        event=self.creator.request('/api/events','POST',dict(title='Test workshop',organizer='Creator',system='housing',date='2027-01-01T12:00',location='Cotonou',description='Learn together',status='Pending Review'))
        id=event['data']['id']; self.assertNotIn(id,[e['id'] for e in Client().request('/api/events')['data']])
        self.assertEqual(self.creator.request('/api/events/'+id,'PATCH',{'status':'Published'})['status'],409)
        other=Client().login('events2@techverse.local');self.assertEqual(other.request('/api/events/'+id,'PATCH',{'status':'Draft'})['status'],403)
        self.assertEqual(self.admin.request('/api/events/'+id,'PATCH',{'status':'Published'})['status'],200)
        self.assertIn(id,[e['id'] for e in Client().request('/api/events')['data']])
    def test_private_sources_and_files(self):
        public=Client().request('/api/properties')['data'];self.assertTrue(all('agent_id' not in p for p in public))
        self.assertEqual(self.customer.request('/api/agents')['status'],403)
        fid=self.tenant.upload();self.assertEqual(self.other.request('/api/files/'+fid)['status'],403);self.assertEqual(self.admin.request('/api/files/'+fid)['status'],200)
        self.assertEqual(Client().request('/shared/data/demo-credentials.json')['status'],404)
        self.assertEqual(Client().request('/techverse-global/../shared/data/demo-credentials.json')['status'],404)
        self.assertEqual(self.tenant.request('/api/files','POST',{'name':'evil.html','mime':'image/png','purpose':'evidence','content':base64.b64encode(b'<script>alert(1)</script>').decode()})['status'],400)
    def test_csrf_and_validation(self):
        self.assertEqual(self.tenant.request('/api/requests','POST',{'property_ids':['prop-1'],'contact_method':'Email'},headers={'HTTP_X_CSRF_TOKEN':''})['status'],403)
        self.assertEqual(self.tenant.request('/api/requests','POST',{},headers={'HTTP_ORIGIN':'https://evil.example'})['status'],403)
        self.assertEqual(self.payment(amount=-5)['status'],400)
        self.assertEqual(self.tenant.request('/api/requests','POST',{'property_ids':['prop-6'],'contact_method':'Email'})['status'],409)
    def test_property_basket(self):
        result=self.customer.request('/api/requests','POST',dict(property_ids=['prop-1','prop-2','prop-3'],contact_method='Email',notes='Three options'))
        self.assertEqual(result['status'],200);id=result['data']['id']
        self.assertEqual(self.customer.request('/api/requests/'+id,'PATCH',{'status':'Closed'})['status'],403)
        self.assertEqual(self.admin.request('/api/requests/'+id,'PATCH',{'status':'Options Confirmed'})['status'],200)
        req=next(r for r in self.customer.request('/api/requests')['data'] if r['id']==id);self.assertEqual(len(req['properties']),3)
    def test_equal_admins_and_fixed_creators(self):
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM users WHERE role='management_admin'").fetchone()[0],6)
            self.assertEqual(db.execute("SELECT count(*) FROM users WHERE role='event_creator'").fetchone()[0],5)
        for i in range(1,7):self.assertEqual(Client().login(f'admin{i}@techverse.local').request('/api/transactions')['status'],200)
        registration=Client().request('/api/auth/register','POST',{'name':'Attempted escalation','email':'new@example.test','password':'a-strong-password-here','role':'management_admin'})
        self.assertEqual(registration['status'],200)
        with connect() as db:self.assertEqual(one(db,'SELECT role FROM users WHERE id=?',(registration['data']['id'],))['role'],'customer')
    def test_immutable_audit(self):
        with connect() as db:
            with self.assertRaises(sqlite3.IntegrityError):db.execute("UPDATE audit_logs SET action='tampered'")
            with self.assertRaises(sqlite3.IntegrityError):db.execute('DELETE FROM audit_logs')
    def test_onboarding_requires_verification(self):
        client=Client();client.request('/api/auth/register','POST',dict(name='New tenant',email='newtenant@example.test',password='secure-test-password'))
        client.request('/api/auth/login','POST',dict(email='newtenant@example.test',password='secure-test-password'))
        req=client.request('/api/onboarding','POST',dict(property_id='prop-3',unit_id='unit-1'))
        self.assertEqual(req['status'],200);id=req['data']['id'];self.assertEqual(client.request('/api/tenant')['data']['tenancies'],[])
        self.assertEqual(client.request('/api/onboarding/'+id+'/review','POST',{'decision':'Approved'})['status'],403)
        result=self.admin.request('/api/onboarding/'+id+'/review','POST',dict(decision='Approved',starts_on='2026-10-01',due_date='2026-11-01',rent=25000));self.assertEqual(result['status'],200)
        self.assertEqual(len(client.request('/api/tenant')['data']['tenancies']),1)
        self.assertEqual(self.admin.request('/api/units/unit-1','PATCH',{'status':'Available'})['status'],409)
    def test_reminder_deduplication(self):
        with connect() as db:db.execute("UPDATE tenancies SET due_date=? WHERE id='tenancy-2'",(str(date.today()+timedelta(days=5)),))
        first=reminders();second=reminders();self.assertGreaterEqual(first,2);self.assertEqual(second,0)
        with connect() as db:self.assertTrue(all(n['delivery_state']=='Unconfigured' for n in rows(db,"SELECT * FROM notifications WHERE channel='sms'")))
    def test_rent_partial_payment_does_not_suppress_reminder(self):
        from datetime import timedelta
        due=date.today()+timedelta(days=3)
        with connect() as db: db.execute("UPDATE tenancies SET due_date=?,rent=500000 WHERE id='tenancy-1'",(str(due),))
        payment=self.payment(amount=1000,period=str(due)[:7]);id=payment['data']['id']
        self.admin.request('/api/transactions/'+id+'/review','POST',{'decision':'Approved'})
        reminders()
        with connect() as db: self.assertIsNotNone(one(db,"SELECT * FROM notifications WHERE dedupe_key=?",(f'rent:tenancy-1:{due}:3:in-app',)))
    def test_unit_creation_and_tenancy_management(self):
        unit=self.admin.request('/api/units','POST',dict(property_id='prop-3',name='Test new room',price=27000))
        self.assertEqual(unit['status'],200)
        self.assertEqual(self.creator.request('/api/units','POST',dict(property_id='prop-3',name='Forbidden room',price=100))['status'],403)
        self.assertEqual(self.tenant.request('/api/tenancies/tenancy-2','PATCH',{'status':'Ended'})['status'],403)
        result=self.admin.request('/api/tenancies/tenancy-2','PATCH',{'due_date':'2027-01-05','rent':175000})
        self.assertEqual(result['status'],200)
        with connect() as db: self.assertEqual(one(db,"SELECT * FROM tenancies WHERE id='tenancy-2'")['rent'],175000)
    def test_resource_archives_are_private_and_validated(self):
        import zipfile
        content=io.BytesIO()
        with zipfile.ZipFile(content,'w') as archive: archive.writestr('learning/main.py','print("Learn independently")')
        data=dict(name='course.zip',mime='application/zip',purpose='resource',content=base64.b64encode(content.getvalue()).decode())
        uploaded=self.admin.request('/api/files','POST',data)
        self.assertEqual(uploaded['status'],200)
        self.assertEqual(self.customer.request('/api/files/'+uploaded['data']['id'])['status'],403)
        content=io.BytesIO()
        with zipfile.ZipFile(content,'w') as archive: archive.writestr('../escape.txt','invalid')
        data['content']=base64.b64encode(content.getvalue()).decode()
        self.assertEqual(self.admin.request('/api/files','POST',data)['status'],400)
    def test_reports_and_disabled_provider(self):
        r=self.admin.request('/api/reports.csv?business=housing&status=Approved');self.assertEqual(r['status'],200);self.assertIn(b'TG Housing',r['body']);self.assertNotIn(b'TechVerse Global',r['body'])
        self.assertEqual(Client().request('/api/webhooks/payment','POST',{})['status'],503)
    def test_pwa_and_product_boundaries(self):
        for app in ['techverse-global','tg-housing','tg-management']:
            self.assertEqual(Client().request('/'+app+'/')['status'],200)
            r=Client().request('/'+app+'/manifest.webmanifest');manifest=json.loads(r['body']);self.assertEqual(manifest['scope'],'/'+app+'/')
            self.assertEqual(Client().request('/'+app+'/sw.js')['status'],200)
            self.assertTrue(Client().request('/'+app+'/icon-192.png')['body'].startswith(b'\x89PNG'))
    def test_design_assets_stay_inside_public_boundary(self):
        client=Client()
        self.assertEqual(client.request('/shared/web/fonts/font-0.ttf')['status'],200)
        self.assertTrue(client.request('/shared/web/images/cadjehoun.jpg')['body'].startswith(b'\xff\xd8'))
        self.assertEqual(client.request('/shared/data/demo-credentials.json')['status'],404)
        self.assertEqual(client.request('/shared/web/../data/demo-credentials.json')['status'],404)
        self.assertEqual(client.request('/shared/web/../../api/app.py')['status'],404)
    def test_documents_scoped_and_acknowledged(self):
        doc=self.admin.request('/api/documents','POST',dict(tenant_id='tenant-1',title='Terms',content='Sample terms'))['data']
        self.assertEqual(self.other.request('/api/documents/'+doc['id'])['status'],403)
        self.assertEqual(self.tenant.request('/api/documents/'+doc['id'],'POST',{'signature':'Amara Okafor'})['status'],200)
        self.assertEqual(self.tenant.request('/api/documents/'+doc['id'],'POST',{'signature':'Changed'})['status'],409)
        self.assertTrue(self.tenant.request('/api/documents/'+doc['id'])['body'].startswith(b'%PDF'))
if __name__=='__main__':unittest.main()
