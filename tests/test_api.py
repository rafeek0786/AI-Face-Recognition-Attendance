"""Synthetic fixtures only. No physical camera or real biometric database access."""
from datetime import date, datetime, timedelta, timezone
import threading
import time
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from attendance import api
from attendance.store import Store

@pytest.fixture
def client(tmp_path):
    app=api.create_app(private_store_factory=lambda:Store(tmp_path/'isolated.sqlite'))
    with TestClient(app,base_url='http://127.0.0.1:8603',client=('127.0.0.1',23456)) as value:
        state=value.get('/api/state').json();value.headers['X-CSRF-Token']=state['csrf_token']
        yield value

def private(client):
    response=client.post('/api/workspace',json={'mode':'private','consent':True})
    assert response.status_code==200
    sessions=client.app.state.sessions
    return next(iter(sessions.sessions.values()))

def textures(seed=42):
    rng=np.random.default_rng(seed)
    return [rng.integers(0,256,(128,128),dtype=np.uint8) for _ in range(5)]

def png(image):return cv2.imencode('.png',image)[1].tobytes()

def test_default_never_opens_private_store():
    def forbidden():raise AssertionError('Private storage was accessed')
    app=api.create_app(private_store_factory=forbidden)
    assert app.state.sessions.sessions=={}
    with TestClient(app,base_url='http://localhost:8603',client=('127.0.0.1',1)) as c:
        response=c.get('/api/state');state=response.json()
        assert state['mode']=='demo' and len(state['profiles'])==2
        assert state['job']=={'status':'idle'} and state['summary']['total']==0
        assert 'HttpOnly' in response.headers['set-cookie'] and 'SameSite=strict' in response.headers['set-cookie']
        assert response.headers['cache-control']=='no-store'
        assert "frame-ancestors 'none'" in response.headers['content-security-policy']

@pytest.mark.parametrize('headers',[{'Host':'attacker.test'},{'Origin':'https://attacker.test'},{'X-Forwarded-For':'127.0.0.1'},{'Forwarded':'for=127.0.0.1'},{'Sec-Fetch-Site':'cross-site'}])
def test_loopback_boundary(client,headers):assert client.get('/api/state',headers=headers).status_code==403

def test_csrf_precedes_multipart(client,monkeypatch):
    async def forbidden(*args,**kwargs):raise AssertionError('Parsed unauthenticated upload')
    monkeypatch.setattr(api,'memory_upload',forbidden)
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/enroll?code=T&name=Test&consent=true',content=b'bad multipart').status_code==403
    assert client.post('/api/recognize?consent=true',content=b'bad multipart').status_code==403

def test_actual_total_bound_without_content_length(client,monkeypatch):
    private(client)
    monkeypatch.setattr(api,'MAX_REQUEST',128)
    # Malformed declared length cannot bypass the streaming body bound.
    response=client.post('/api/recognize?consent=true',headers={'Content-Length':'1','Content-Type':'multipart/form-data; boundary=fixture'},content=iter([b'--fixture\r\nContent-Disposition: form-data; name="file"; filename="x.png"\r\nContent-Type: image/png\r\n\r\n'+b'a'*200+b'\r\n--fixture--\r\n']))
    assert response.status_code==413

def test_demo_dedup_search_history_calendar_export_and_forget(client):
    first=client.post('/api/demo/check-in',json={'code':'DEMO-A'}).json()
    assert first['created'] and first['source']=='synthetic_demo'
    assert not client.post('/api/demo/check-in',json={'code':'DEMO-A'}).json()['created']
    assert client.get('/api/profiles?search=profile%20A').json()['total']==1
    rows=client.get('/api/history?source=synthetic_demo&search=DEMO-A&page_size=1').json()
    assert rows['total']==1 and rows['items'][0]['distance'] is None
    state=client.get('/api/state').json();assert state['summary']['total']==1 and state['calendar'][0]['count']==1
    csv=client.get('/api/export.csv');assert csv.status_code==200 and 'synthetic_demo' in csv.text
    assert client.request('DELETE','/api/profiles/DEMO-A',json={'confirmation':'wrong'}).status_code==422
    session=next(iter(client.app.state.sessions.sessions.values()));session.job['observations']=[{'code':'DEMO-A','distance':12.0}];session.preview=b'isolated synthetic preview'
    assert client.request('DELETE','/api/profiles/DEMO-A',json={'confirmation':'DEMO-A'}).status_code==200
    assert not session.job.get('observations') and session.preview is None
    assert client.get('/api/history').json()['total']==0

def test_private_requires_explicit_consent_and_preserves_existing_store(client):
    assert client.post('/api/workspace',json={'mode':'private'}).status_code==403
    s=private(client);s.db.register('T','Synthetic fixture',textures(),True);s.db.mark('T',source='synthetic_demo')
    assert client.post('/api/demo/check-in',json={'code':'T'}).status_code==403
    client.post('/api/workspace',json={'mode':'demo'})
    state=client.post('/api/workspace',json={'mode':'private','consent':True}).json()
    assert state['profiles'][0]['code']=='T' and state['summary']['total']==1
    assert client.get('/api/preview').status_code==404

def test_empty_csv_and_exact_export_preflight(client):
    assert client.get('/api/export.csv').text.strip()=='student_code,name,utc_day,recorded_at_utc,source,distance'
    s=next(iter(client.app.state.sessions.sessions.values()))
    start=datetime(2020,1,1,tzinfo=timezone.utc)
    for i in range(1001):s.db.mark('DEMO-A',source='synthetic_demo',now=start+timedelta(days=i))
    assert client.get('/api/history?page=11&page_size=100').json()['total']==1001
    assert client.get('/api/export.csv').status_code==409
    assert client.get('/api/export.csv?end=2022-09-26').status_code==200
    assert client.get('/api/history?start=2026-12-01&end=2026-01-01').status_code==422
    assert client.get('/api/history?source=unknown').status_code==422

def test_calendar_oldest_month_is_not_truncated_by_state_preview(client):
    s=next(iter(client.app.state.sessions.sessions.values()))
    start=datetime(2020,1,1,tzinfo=timezone.utc)
    for i in range(400):s.db.mark('DEMO-A',source='synthetic_demo',now=start+timedelta(days=i))
    state=client.get('/api/state').json()
    assert state['summary']['total']==400 and state['calendar_preview_limit']==366
    assert len(state['calendar'])==366 and '2020-01-01' not in [row['utc_day'] for row in state['calendar']]
    response=client.get('/api/calendar?month=2020-01')
    assert response.status_code==200
    value=response.json();assert value['month']=='2020-01' and value['timezone']=='UTC'
    assert value['items']==[{'utc_day':str((start+timedelta(days=i)).date()),'count':1} for i in range(31)]
    assert client.get('/api/calendar?month=2020-02').json()['items'][-1]['utc_day']=='2020-02-29'
    assert client.get('/api/calendar?month=9999-12').json()['items']==[]
    client.delete('/api/session')
    assert client.get('/api/calendar?month=2020-01').status_code==401

@pytest.mark.parametrize('month',['2020-1','2020-00','2020-13','0000-01','20-01','2020-01-01','2020-01x','２０２０-01','2020-01\n'])
def test_calendar_requires_strict_month(client,month):
    assert client.get('/api/calendar',params={'month':month}).status_code==422

def test_enrollment_memory_parser_and_native_photo_distance(client,monkeypatch):
    private(client)
    monkeypatch.setattr(api,'detector',lambda:object())
    monkeypatch.setattr(api,'faces',lambda frame,cascade:[(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(0,0,128,128))])
    samples=textures();files=[('files',(f'fixture{i}.png',png(image),'image/png')) for i,image in enumerate(samples)]
    original=api.MultiPartParser
    parsers=[]
    def parser(*a,**kw):
        instance=original(*a,**kw);parsers.append(instance);return instance
    monkeypatch.setattr(api,'MultiPartParser',parser)
    response=client.post('/api/enroll?code=T&name=Synthetic&consent=true',files=files)
    assert response.status_code==200 and response.json()['profiles'][0]['sample_count']==5
    assert parsers[0].spool_max_size>api.MAX_REQUEST
    assert all(not f._rolled for f in parsers[0]._files_to_close_on_error)
    response=client.post('/api/recognize?consent=true&threshold=0',files={'file':('fixture.png',png(samples[0]),'image/png')})
    assert response.status_code==200
    result=response.json();assert result['observations'][0]['code']=='T'
    assert result['observations'][0]['distance']==pytest.approx(0)
    assert result['new_entries']==1 and result['distance_kind']=='native LBPH dissimilarity'
    assert client.get('/api/preview').headers['content-type']=='image/jpeg'

def test_enrollment_validation_and_distinctness(client,monkeypatch):
    s=private(client);monkeypatch.setattr(api,'detector',lambda:object())
    sample=textures()[0]
    monkeypatch.setattr(api,'faces',lambda *a:[(sample,(0,0,128,128))])
    files=[('files',('texture.png',png(sample),'image/png'))]*5
    assert client.post('/api/enroll?code=T&name=Synthetic&consent=true',files=files).status_code==422
    assert s.db.students()==[]
    assert client.post('/api/enroll?code=T&name=Synthetic&consent=true',files=files[:4]).status_code==422
    assert client.post('/api/recognize?consent=false',files={'file':('x',b'bad')}).status_code==403

@pytest.mark.parametrize('action',['stop','forget','clear','expire'])
def test_camera_cancellation_never_marks_after_invalidation(client,monkeypatch,action):
    s=private(client);images=textures();s.db.register('T','Synthetic fixture',images,True)
    entered=threading.Event();release=threading.Event();finished=threading.Event()
    monkeypatch.setattr(api,'detector',lambda:object())
    monkeypatch.setattr(api,'faces',lambda *a:[(images[0],(0,0,128,128))])
    def fake_camera(callback,index,seconds):
        entered.set();assert release.wait(3)
        try:assert callback(np.zeros((128,128,3),dtype=np.uint8)) is False
        finally:finished.set()
        return {'frames':1,'elapsed_seconds':0.1}
    monkeypatch.setattr(api,'scan_camera',fake_camera)
    assert client.post('/api/camera',json={'consent':True}).status_code==200
    assert entered.wait(2)
    assert client.post('/api/camera',json={'consent':True}).status_code==409
    revision=s.revision;job=s.job;cancel=s.cancel
    # A rejected photo must not cancel the existing camera or replace its job.
    assert client.post('/api/recognize?consent=true',files={'file':('texture.png',png(images[0]),'image/png')}).status_code==409
    assert s.revision==revision and s.job is job and s.cancel is cancel
    assert s.job['status']=='running' and not cancel.is_set()
    if action=='stop':client.post('/api/camera/stop')
    elif action=='forget':client.request('DELETE','/api/profiles/T',json={'confirmation':'T'})
    elif action=='clear':client.delete('/api/session')
    else:
        s.touched-=2000
        assert client.get('/api/job').status_code==401
    release.set();assert finished.wait(2)
    if action in ('stop','forget'):assert s.db.history_count(date(1970,1,1),date(9999,1,1))==0

def test_session_preview_isolation_and_clear(client):
    s=next(iter(client.app.state.sessions.sessions.values()));s.preview=b'private preview'
    # Reuse the running app without starting a second application lifespan.
    other=TestClient(client.app,base_url='http://127.0.0.1:8603',client=('127.0.0.1',9))
    try:
        assert other.get('/api/preview').status_code==401
        other.get('/api/state');assert other.get('/api/preview').status_code==404
    finally:other.close()
    assert client.delete('/api/session').status_code==200
    assert client.get('/api/preview').status_code==401

def test_photo_native_preparation_and_observation_run_off_event_loop(client,monkeypatch):
    s=private(client);images=textures();s.db.register('T','Synthetic fixture',images,True)
    loop_thread=[];native_threads={}
    upload=api.memory_upload
    async def recorded_upload(*args,**kwargs):
        loop_thread.append(threading.get_ident())
        return await upload(*args,**kwargs)
    monkeypatch.setattr(api,'memory_upload',recorded_upload)
    def record(name,function):
        def wrapped(*args,**kwargs):
            native_threads[name]=threading.get_ident()
            return function(*args,**kwargs)
        return wrapped
    monkeypatch.setattr(s.db,'training_samples',record('training_samples',s.db.training_samples))
    monkeypatch.setattr(api,'Recognizer',record('Recognizer',api.Recognizer))
    monkeypatch.setattr(api,'detector',record('detector',lambda:object()))
    monkeypatch.setattr(api,'decode_image',record('decode_image',api.decode_image))
    monkeypatch.setattr(api,'faces',record('faces',lambda *args:[(images[0],(0,0,128,128))]))
    monkeypatch.setattr(api,'annotate',record('annotate',api.annotate))
    response=client.post('/api/recognize?consent=true&threshold=0',files={'file':('texture.png',png(images[0]),'image/png')})
    assert response.status_code==200 and response.json()['new_entries']==1
    assert set(native_threads)=={'training_samples','Recognizer','detector','decode_image','faces','annotate'}
    assert all(thread!=loop_thread[0] for thread in native_threads.values())
