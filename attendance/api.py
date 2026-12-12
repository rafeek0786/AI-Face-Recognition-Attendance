"""Local, consent-based adapter. Originals and private storage policy are unchanged."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from calendar import monthrange
from pathlib import Path
import ipaddress, math, secrets, threading, time, sqlite3, re
from urllib.parse import urlsplit
import cv2
import numpy as np
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartParser, MultiPartException
from .store import Store, AttendanceError, validate_identity
from .storage import private_home
from .vision import decode_image, faces, detector, Recognizer, scan_camera, annotate
from .export import csv_bytes

MAX_BYTES=50*1024*1024
MAX_REQUEST=MAX_BYTES+256*1024
COOKIE='presence_session'
LIMITATIONS=['Demo check-ins are synthetic actions, not recognition.', 'LBPH distance is native dissimilarity, not a calibrated probability; lower is stricter. Default 55 is an educational heuristic.', 'No liveness, anti-spoofing or real-world accuracy claim. Review possible mistaken matches.', 'UTC daily deduplication: one record per profile per UTC day.', 'Physical camera availability is checked only after explicit start. Unknown photographs and camera previews are never persisted.']

class BodyTooLarge(Exception):pass

class LocalBoundary:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type'] not in ('http','websocket'):return await self.app(scope,receive,send)
        if scope['type']=='websocket':return await send({'type':'websocket.close','code':1008})
        pairs=scope['headers'];headers={k.decode('latin1').lower():v.decode('latin1') for k,v in pairs}
        host=headers.get('host','')
        try:
            parsed=urlsplit('http://'+host)
            valid=parsed.hostname in ('localhost','127.0.0.1','::1') and not parsed.path and not parsed.query and not parsed.fragment and parsed.username is None and parsed.password is None and (parsed.port is None or 1<=parsed.port<=65535)
            valid=valid and ipaddress.ip_address(scope.get('client',('',0))[0]).is_loopback
        except (ValueError,TypeError):valid=False
        error=None
        if sum(k.lower()==b'host' for k,v in pairs)!=1 or not valid:error='Loopback host and client required.'
        elif any(k.startswith('x-forwarded-') or k=='forwarded' for k in headers):error='Proxy headers are not trusted.'
        elif headers.get('origin') is not None and headers['origin']!=scope.get('scheme','http')+'://'+host:error='Same-origin requests only.'
        elif headers.get('sec-fetch-site')=='cross-site':error='Cross-site requests refused.'
        if error:return await JSONResponse({'detail':error},status_code=403)(scope,receive,send)
        try:
            length=int(headers.get('content-length','0'))
            if length<0:raise ValueError()
            if length>MAX_REQUEST:return await JSONResponse({'detail':'Request exceeds 50 MB plus bounded multipart overhead.'},status_code=413)(scope,receive,send)
        except ValueError:return await JSONResponse({'detail':'Invalid content length.'},status_code=400)(scope,receive,send)
        total=0;started=False
        async def bounded():
            nonlocal total
            event=await receive()
            if event['type']=='http.request':
                total+=len(event.get('body',b''))
                if total>MAX_REQUEST:raise BodyTooLarge()
            return event
        async def secured(event):
            nonlocal started
            if event['type']=='http.response.start':
                started=True
                extra=[(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),(b'referrer-policy',b'no-referrer'),(b'content-security-policy',b"default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'")]
                if scope['path'].startswith('/api/'):extra.append((b'cache-control',b'no-store'))
                event={**event,'headers':list(event.get('headers',[]))+extra}
            await send(event)
        try:return await self.app(scope,bounded,secured)
        except BodyTooLarge:
            if not started:return await JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)(scope,receive,secured)

@dataclass
class Session:
    db:Store
    sid:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    csrf:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    touched:float=field(default_factory=time.monotonic)
    mode:str='demo'
    revision:int=0
    job:dict=field(default_factory=lambda:{'status':'idle'})
    preview:bytes|None=None
    cancel:threading.Event=field(default_factory=threading.Event)

class Workspace(BaseModel):
    model_config=ConfigDict(extra='forbid')
    mode:str
    consent:bool=False

class Code(BaseModel):
    model_config=ConfigDict(extra='forbid')
    code:str=Field(max_length=32)

class Forget(BaseModel):
    model_config=ConfigDict(extra='forbid')
    confirmation:str=Field(max_length=32)

class Camera(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    consent:bool=False
    index:int=Field(0,ge=0,le=2,strict=True)
    seconds:int=Field(10,ge=1,le=15,strict=True)
    threshold:float=Field(55,ge=0,le=150)

class Sessions:
    def __init__(self,max_sessions,ttl,store_factory,private_factory):
        if not 1<=max_sessions<=4 or not 1<=ttl<=1800:raise ValueError('Session bounds: 1–4 sessions, TTL 1–1800 seconds.')
        self.max_sessions=max_sessions;self.ttl=ttl;self.factory=store_factory;self.private_factory=private_factory
        self.sessions={};self.lock=threading.RLock();self.worker=threading.Lock();self.upload=threading.Lock()
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='presence-camera')
    def demo(self):
        db=self.factory(':memory:');rng=np.random.default_rng(42)
        for code,name in [('DEMO-A','Demo profile A'),('DEMO-B','Demo profile B')]:db.register(code,name,[rng.integers(0,256,(128,128),dtype=np.uint8) for _ in range(5)],True)
        return db
    def invalidate(self,s):
        s.cancel.set();s.revision+=1;s.preview=None
        if s.job.get('status')=='running':s.job={**s.job,'status':'cancelled','detail':'Cancellation requested; camera release pending.'}
    def drop(self,s):
        self.invalidate(s);self.sessions.pop(s.sid,None);s.db.close()
    def sweep(self):
        for s in list(self.sessions.values()):
            if time.monotonic()-s.touched>self.ttl:self.drop(s)
    def get(self,request,create=False):
        self.sweep();s=self.sessions.get(request.cookies.get(COOKIE))
        if s is None and create:
            if len(self.sessions)>=self.max_sessions:raise HTTPException(429,'Local session limit reached; wait for idle expiry.')
            s=Session(self.demo());self.sessions[s.sid]=s
        if s is None:raise HTTPException(401,'Workspace expired. Reload to create a local session.')
        s.touched=time.monotonic()
        if request.method not in ('GET','HEAD','OPTIONS') and not secrets.compare_digest(request.headers.get('x-csrf-token',''),s.csrf):raise HTTPException(403,'Missing or invalid CSRF token.')
        return s
    def active(self,s,revision):
        return self.sessions.get(s.sid) is s and s.revision==revision and not s.cancel.is_set() and time.monotonic()-s.touched<=self.ttl

def private_store():
    # Only called after explicit private workspace intent and consent.
    return Store(private_home()/'attendance.sqlite')

def payload(s):
    today=datetime.now(timezone.utc).date()
    with s.db.lock:
        total=s.db.db.execute('SELECT COUNT(*) FROM attendance').fetchone()[0]
        calendar=[dict(r) for r in s.db.db.execute('SELECT utc_day,COUNT(*) AS count FROM attendance GROUP BY utc_day ORDER BY utc_day DESC LIMIT 366')]
    profiles=s.db.students()
    return {'csrf_token':s.csrf,'mode':s.mode,'profiles':profiles,'summary':{'profiles':len(profiles),'today':s.db.history_count(today,today),'total':total},'calendar':calendar,'calendar_preview_limit':366,'job':dict(s.job),'limits':{'profiles':200,'samples_min':5,'samples_max':20,'upload_bytes':MAX_BYTES,'image_bytes':8*1024*1024,'image_pixels':12000000,'export_rows':1000,'threshold_default':55,'camera_seconds':15},'limitations':LIMITATIONS}

def filters(start,end,source,search):
    if start>end or len(search)>100 or source not in ('','webcam','consented_photo','synthetic_demo'):raise AttendanceError('Use ordered dates, search up to 100 characters and a supported source.')
    sql=' FROM attendance a JOIN students s ON s.code=a.student_code WHERE a.utc_day BETWEEN ? AND ?';args=[str(start),str(end)]
    if source:sql+=' AND a.source=?';args.append(source)
    if search:
        sql+=' AND (instr(lower(s.code),lower(?))>0 OR instr(lower(s.name),lower(?))>0)';args.extend([search,search])
    return sql,args

def history_rows(s,start,end,source,search,page,page_size,export=False):
    if not 1<=page<=1000000 or not 1<=page_size<=100:raise AttendanceError('Use positive page and page size 1–100.')
    sql,args=filters(start,end,source,search)
    with s.db.lock:
        count=s.db.db.execute('SELECT COUNT(*)'+sql,args).fetchone()[0]
        if export and count>1000:raise HTTPException(409,'Export exceeds 1000 records; narrow the filters. No truncated export was created.')
        limit,offset=(1000,0) if export else (page_size,(page-1)*page_size)
        rows=[dict(r) for r in s.db.db.execute('SELECT a.student_code,s.name,a.utc_day,a.recorded_at_utc,a.source,a.distance'+sql+' ORDER BY a.recorded_at_utc DESC,a.student_code LIMIT ? OFFSET ?',args+[limit,offset])]
    return {'items':rows,'total':count,'page':page,'page_size':page_size,'pages':math.ceil(count/page_size)}

async def memory_upload(request,multiple=False):
    if request.headers.get('content-type','').split(';',1)[0].strip().lower()!='multipart/form-data':raise HTTPException(415,'Use multipart image upload.')
    parser=MultiPartParser(request.headers,request.stream(),max_files=20 if multiple else 1,max_fields=0,max_part_size=8192)
    parser.spool_max_size=MAX_REQUEST+1
    form=None
    try:
        form=await parser.parse();key='files' if multiple else 'file';parts=list(form.multi_items())
        if not parts or any(k!=key or not isinstance(v,UploadFile) for k,v in parts) or not ((5<=len(parts)<=20) if multiple else len(parts)==1):raise AttendanceError('Use 5–20 files fields for enrollment, or exactly one file for recognition.')
        output=[];total=0
        for _,file in parts:
            data=await file.read(8*1024*1024+1);total+=len(data)
            if not data or len(data)>8*1024*1024 or total>MAX_BYTES:raise HTTPException(413,'Use nonempty images up to 8 MB each and 50 MB combined.')
            output.append(data)
        return output
    except MultiPartException as error:raise HTTPException(422,'Invalid multipart image fields.') from error
    except BaseException:
        # Starlette closes on multipart errors; close any partial RAM files on cancellation too.
        for file in getattr(parser,'_files_to_close_on_error',[]):file.close()
        raise
    finally:
        if form is not None:await form.close()

def require_private(s,consent):
    if s.mode!='private' or consent is not True:raise HTTPException(403,'Select private workspace and confirm everyone being scanned has consented.')

def create_app(*,max_sessions=4,ttl=1800,frontend_dir=None,store_factory=Store,private_store_factory=private_store):
    sessions=Sessions(max_sessions,ttl,store_factory,private_store_factory)
    @asynccontextmanager
    async def lifespan(app):
        yield
        with sessions.lock:
            for s in list(sessions.sessions.values()):sessions.drop(s)
        sessions.executor.shutdown(wait=True,cancel_futures=True)
    app=FastAPI(title='Presence local API',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.sessions=sessions;app.add_middleware(LocalBoundary)
    @app.exception_handler(AttendanceError)
    async def invalid(request,error):return JSONResponse({'detail':str(error)},status_code=422)
    @app.exception_handler(BodyTooLarge)
    async def oversized(request,error):return JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)
    @app.exception_handler(cv2.error)
    async def vision_error(request,error):return JSONResponse({'detail':'Local vision operation failed; no substitute recognition result is presented.'},status_code=422)
    @app.exception_handler(sqlite3.Error)
    async def db_error(request,error):return JSONResponse({'detail':'Local database operation failed; existing records were preserved.'},status_code=409)
    @app.get('/api/health')
    def health():return {'status':'ready','mode':'loopback_only','default_storage':'RAM demo','camera':'not started'}
    @app.get('/api/state')
    def state(request:Request,response:Response):
        with sessions.lock:
            s=sessions.get(request,True);response.set_cookie(COOKIE,s.sid,httponly=True,samesite='strict',path='/api',max_age=ttl,secure=False);return payload(s)
    @app.post('/api/workspace')
    def workspace(body:Workspace,request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if body.mode not in ('demo','private'):raise AttendanceError('Select demo or private workspace.')
            if body.mode=='private' and body.consent is not True:raise HTTPException(403,'Explicit consent is required before opening local private biometric records.')
            if body.mode==s.mode:return payload(s)
            if body.mode=='private' and any(v.mode=='private' for v in sessions.sessions.values() if v is not s):raise HTTPException(409,'Private workspace is already open in another local session.')
            try:new=sessions.private_factory() if body.mode=='private' else sessions.demo()
            except (RuntimeError,OSError,ValueError) as error:raise HTTPException(409,'Private storage validation failed; run the existing private-storage installer and review its ACL policy.') from error
            sessions.invalidate(s);s.db.close();s.db=new;s.mode=body.mode;s.job={'status':'idle'};return payload(s)
    @app.get('/api/profiles')
    def profiles(request:Request,search:str='',page:int=1,page_size:int=12):
        if len(search)>100 or not 1<=page<=1000 or not 1<=page_size<=100:raise AttendanceError('Bound search to 100 characters and page size to 1–100.')
        with sessions.lock:
            s=sessions.get(request);rows=[p for p in s.db.students() if search.casefold() in (p['code']+' '+p['name']).casefold()]
            return {'items':rows[(page-1)*page_size:page*page_size],'total':len(rows),'page':page,'page_size':page_size,'pages':math.ceil(len(rows)/page_size)}
    @app.post('/api/demo/check-in')
    def demo_check(body:Code,request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if s.mode!='demo':raise HTTPException(403,'Synthetic actions are available only in demo mode.')
            created=s.db.mark(body.code,source='synthetic_demo');return {'created':created,'source':'synthetic_demo','detail':'Synthetic check-in; no face recognition performed.','state':payload(s)}
    @app.delete('/api/profiles/{code}')
    def forget(code:str,body:Forget,request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if body.confirmation!=code:raise HTTPException(422,'Type the exact profile code to confirm irreversible deletion of its templates and attendance history.')
            if code not in [p['code'] for p in s.db.students()]:raise HTTPException(404,'Profile not found.')
            sessions.invalidate(s);s.job.pop('observations',None);s.db.forget(code,True);return payload(s)
    @app.get('/api/history')
    def history(request:Request,start:date=date(1970,1,1),end:date=date(9999,12,31),source:str='',search:str='',page:int=1,page_size:int=20):
        with sessions.lock:return history_rows(sessions.get(request),start,end,source,search,page,page_size)
    @app.get('/api/calendar')
    def calendar_month(request:Request,month:str):
        with sessions.lock:
            s=sessions.get(request)
            if not re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])',month):raise AttendanceError('Use month YYYY-MM with year 0001–9999.')
            year,number=map(int,month.split('-'))
            if year==0:raise AttendanceError('Use month YYYY-MM with year 0001–9999.')
            start=date(year,number,1);end=date(year,number,monthrange(year,number)[1])
            with s.db.lock:
                items=[dict(row) for row in s.db.db.execute('SELECT utc_day,COUNT(*) AS count FROM attendance WHERE utc_day BETWEEN ? AND ? GROUP BY utc_day ORDER BY utc_day',(str(start),str(end)))]
            return {'month':month,'items':items,'timezone':'UTC'}
    @app.get('/api/export.csv')
    def export(request:Request,start:date=date(1970,1,1),end:date=date(9999,12,31),source:str='',search:str=''):
        with sessions.lock:rows=history_rows(sessions.get(request),start,end,source,search,1,100,True)['items']
        return Response(csv_bytes(rows),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="presence-attendance.csv"'})
    @app.post('/api/enroll')
    async def enroll(request:Request,code:str,name:str,consent:bool=False):
        with sessions.lock:s=sessions.get(request);require_private(s,consent);revision=s.revision;validate_identity(code,name,consent)
        if not sessions.upload.acquire(False):raise HTTPException(409,'An image upload is already in progress.')
        if not sessions.worker.acquire(False):sessions.upload.release();raise HTTPException(409,'One vision operation is already running.')
        try:
            raw=await memory_upload(request,True)
            def extract():
                samples=[];cascade=detector()
                for data in raw:
                    detected=faces(decode_image(data),cascade)
                    if len(detected)!=1:raise AttendanceError('Each enrollment photograph must contain exactly one detected face.')
                    samples.append(detected[0][0])
                return samples
            samples=await run_in_threadpool(extract)
            with sessions.lock:
                if sessions.sessions.get(s.sid) is not s or s.revision!=revision or time.monotonic()-s.touched>sessions.ttl:raise HTTPException(409,'Workspace changed or expired; upload discarded.')
                sessions.invalidate(s);s.db.register(code,name,samples,consent);return payload(s)
        finally:sessions.worker.release();sessions.upload.release()
    def observe(s,revision,model,cascade,frame,source):
        observations=[];marks=0;unknown=0
        for crop,box in faces(frame,cascade):
            code,distance=model.predict(crop);observations.append((code,distance,box));unknown+=int(code is None)
            with sessions.lock:
                if not sessions.active(s,revision):return None
                if code:marks+=int(s.db.mark(code,distance,source))
        view=annotate(frame,observations);h,w=view.shape[:2]
        if max(h,w)>800:view=cv2.resize(view,None,fx=800/max(h,w),fy=800/max(h,w))
        ok,jpeg=cv2.imencode('.jpg',view,[cv2.IMWRITE_JPEG_QUALITY,75])
        with sessions.lock:
            if not sessions.active(s,revision):return None
            s.preview=jpeg.tobytes() if ok and jpeg.nbytes<=2*1024*1024 else None
        return {'faces':len(observations),'unknown':unknown,'new_entries':marks,'observations':[{'code':c,'distance':d if np.isfinite(d) else None,'box':list(b)} for c,d,b in observations]}
    @app.post('/api/recognize')
    async def recognize(request:Request,consent:bool=False,threshold:float=55):
        if not np.isfinite(threshold) or not 0<=threshold<=150:raise AttendanceError('Threshold must be 0–150; lower is stricter.')
        with sessions.lock:
            s=sessions.get(request);require_private(s,consent)
            if not sessions.upload.acquire(False):raise HTTPException(409,'An image upload is already in progress.')
            if not sessions.worker.acquire(False):sessions.upload.release();raise HTTPException(409,'One vision operation is already running.')
            sessions.invalidate(s);s.cancel=threading.Event();revision=s.revision
        try:
            raw=await memory_upload(request)
            def process_photo():
                # Decode stored samples while holding the ownership lock so a clear
                # cannot close this database during the snapshot. Native model and
                # image preparation then run on the worker, outside the event loop.
                with sessions.lock:
                    if not sessions.active(s,revision):return None
                    samples=s.db.training_samples()
                model=Recognizer(samples,threshold)
                cascade=detector();frame=decode_image(raw[0])
                with sessions.lock:
                    if not sessions.active(s,revision):return None
                return observe(s,revision,model,cascade,frame,'consented_photo')
            result=await run_in_threadpool(process_photo)
            if result is None:raise HTTPException(409,'Workspace changed; photo discarded.')
            return {**result,'source':'consented_photo','threshold':threshold,'distance_kind':'native LBPH dissimilarity'}
        finally:sessions.worker.release();sessions.upload.release()
    @app.post('/api/camera')
    def camera(body:Camera,request:Request):
        with sessions.lock:
            s=sessions.get(request);require_private(s,body.consent)
            if not sessions.worker.acquire(False):raise HTTPException(409,'One vision operation is already running.')
            try:model=Recognizer(s.db.training_samples(),body.threshold);cascade=detector()
            except BaseException:sessions.worker.release();raise
            sessions.invalidate(s);s.cancel=threading.Event();revision=s.revision
            job={'id':secrets.token_hex(12),'status':'running','source':'webcam','frames':0,'faces':0,'unknown':0,'new_entries':0,'threshold':body.threshold,'distance_kind':'native LBPH dissimilarity'};s.job=job
            def run():
                try:
                    def frame_callback(frame):
                        with sessions.lock:
                            if not sessions.active(s,revision):return False
                        result=observe(s,revision,model,cascade,frame,'webcam')
                        if result is None:return False
                        with sessions.lock:
                            if not sessions.active(s,revision):return False
                            for key in ('faces','unknown','new_entries'):job[key]+=result[key]
                            job['frames']+=1;job['observations']=result['observations']
                        return True
                    measured=scan_camera(frame_callback,body.index,body.seconds)
                    with sessions.lock:
                        if sessions.active(s,revision):job.update(status='completed',elapsed_seconds=measured['elapsed_seconds'],frames=measured['frames'])
                except Exception as error:
                    with sessions.lock:
                        if sessions.active(s,revision):job.update(status='failed',detail=str(error) if isinstance(error,AttendanceError) else 'Camera scan failed; device released.')
                finally:
                    with sessions.lock:
                        if s.job.get('id')==job['id']:s.job['camera_released']=True
                    sessions.worker.release()
            try:sessions.executor.submit(run)
            except RuntimeError:sessions.worker.release();job['status']='failed';raise HTTPException(503,'Camera worker unavailable.')
            return dict(job)
    @app.get('/api/job')
    def job(request:Request):
        with sessions.lock:return dict(sessions.get(request).job)
    @app.post('/api/camera/stop')
    def stop(request:Request):
        with sessions.lock:
            s=sessions.get(request);sessions.invalidate(s);return dict(s.job)
    @app.get('/api/preview')
    def preview(request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if s.preview is None:raise HTTPException(404,'No current private observation preview.')
            return Response(s.preview,media_type='image/jpeg')
    @app.delete('/api/session')
    def clear(request:Request,response:Response):
        with sessions.lock:s=sessions.get(request);sessions.drop(s)
        response.delete_cookie(COOKIE,path='/api');return {'status':'cleared','detail':'RAM session, preview and pending scan cancelled. Existing private database records are retained.'}
    build=Path(frontend_dir) if frontend_dir else Path(__file__).resolve().parents[1]/'frontend'/'dist'
    if (build/'assets').is_dir():app.mount('/assets',StaticFiles(directory=build/'assets'),name='assets')
    @app.get('/{path:path}')
    def frontend(path:str):
        if path=='api' or path.startswith('api/') or '..' in Path(path).parts or '\\' in path:raise HTTPException(404,'Unknown path.')
        if not (build/'index.html').is_file():return JSONResponse({'detail':'Build the frontend first.'},status_code=503)
        candidate=(build/path).resolve()
        if build.resolve() in candidate.parents and candidate.is_file():return FileResponse(candidate)
        return FileResponse(build/'index.html',headers={'Cache-Control':'no-cache'})
    return app

app=create_app()
