from datetime import datetime,timezone,timedelta
import hashlib,sqlite3
import cv2,numpy as np,pandas as pd,streamlit as st
from attendance.store import Store,AttendanceError,validate_identity
from attendance.vision import faces,detector,decode_image,Recognizer,scan_camera,annotate
from attendance.export import csv_bytes
from attendance.storage import private_home

cv2.setNumThreads(2)
st.set_page_config(page_title='Presence · Face Attendance',page_icon='◎',layout='wide')
st.markdown('''<style>.stApp{background:#f7f5fb}header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{background:#302344}[data-testid="stSidebar"] *{color:#f1eafa}[data-testid="stSidebar"] input,[data-testid="stSidebar"] button,[data-testid="stSidebar"] button *{color:#302344}
.hero{background:linear-gradient(115deg,#302344,#7958a1);color:white;padding:30px 34px;border-radius:18px;margin:8px 0 20px}.hero h1{color:white;font-size:38px}.hero p{color:#ede2fa;max-width:760px}.tag{font-size:12px;letter-spacing:2px;font-weight:700;color:#e2ccfb}
[data-testid="stMetric"]{background:white;border:1px solid #e4ddec;padding:18px;border-radius:14px}[data-testid="stMetricValue"]{font-size:30px}
[data-testid="stCaptionContainer"] p{color:#655776 !important}[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:#dbcce9 !important}
[data-testid="stSidebar"] [data-testid="stAlert"] *{color:#493719 !important}
</style>''',unsafe_allow_html=True)
with st.sidebar:
    st.title('◎ Presence');st.caption('LOCAL FACE ATTENDANCE');st.divider()
    mode=st.radio('Workspace',['Synthetic demonstration','Private workspace'])
    st.caption('No cloud biometric API · CPU only\n\nRebuilt portfolio edition')
    st.warning('Educational assistance, not security authentication. No liveness or anti-spoofing protection.')

if st.session_state.get('mode')!=mode:
    if mode=='Private workspace':
        try:destination=private_home()/'attendance.sqlite'
        except (RuntimeError,OSError,ValueError) as error:st.error('Private workspace unavailable: '+str(error));st.stop()
    else:destination=':memory:'
    previous=st.session_state.get('store')
    if previous:previous.close()
    store=Store(destination)
    if mode=='Synthetic demonstration':
        rng=np.random.default_rng(42)
        for code,name in [('DEMO-A','Demo profile A'),('DEMO-B','Demo profile B')]:
            store.register(code,name,[rng.integers(0,256,(128,128),dtype=np.uint8) for _ in range(5)],consent=True)
    st.session_state.store=store;st.session_state.mode=mode;st.session_state.notice=None
store=st.session_state.store;synthetic=mode=='Synthetic demonstration'
today=datetime.now(timezone.utc).date();students=store.students();today_count=store.history_count(today,today)
st.markdown('<div class="hero"><div class="tag">PRESENCE · PRIVACY-FIRST ATTENDANCE</div><h1>Recognize responsibly.<br>Keep records locally.</h1><p>Consent-based enrollment, measured face matching, and transparent attendance history. Your biometric records stay on this computer.</p></div>',unsafe_allow_html=True)
st.caption('Synthetic demo profiles and events only — not genuine face recognition results' if synthetic else 'Private local workspace · Actual camera/photo observations · UTC attendance days')
a,b,c,d=st.columns(4);a.metric('Demo profiles' if synthetic else 'Consented profiles',len(students));b.metric('Today’s recorded entries',today_count);c.metric('Duplicate policy','1 / day');d.metric('Biometric API calls','None')
tabs=st.tabs(['Attendance desk','Register with consent','History & export','Privacy & methods'])

def notify(kind,message):
    st.session_state.notice=(kind,message);st.rerun()

with tabs[0]:
    st.subheader('An attendance desk with clear boundaries')
    if st.session_state.get('notice'):
        kind,message=st.session_state.notice;getattr(st,kind)(message)
    if synthetic:
        st.info('Demo profiles contain generated texture fixtures, not real faces. Synthetic events demonstrate history and duplicate prevention; they are never labelled webcam measurements.')
        code=st.selectbox('Synthetic profile',[s['code'] for s in students])
        if st.button('Record synthetic attendance',type='primary'):
            if store.mark(code,source='synthetic_demo'):notify('success','Synthetic attendance recorded. No face recognition was performed.')
            else:notify('info','Already recorded today. Duplicate attendance prevented.')
        st.caption('Switch to Private workspace for actual camera/photo recognition after verifying private storage and obtaining consent.')
    else:
        threshold=st.slider('Maximum LBPH distance (lower is stricter)',0,150,55)
        st.caption('Distance is a native dissimilarity score, not a probability. Default 55 is an educational heuristic; validate locally. No real-world recognition accuracy is claimed.')
        consent=st.checkbox('Everyone being scanned has consented; I will review attendance for mistaken matches.')
        camera=st.selectbox('Local server webcam index',[0,1,2])
        preview=st.empty();outcome=st.empty()
        def recognize(frame,source):
            model=st.session_state.scan_model;observations=[];new=0;unknown=0
            for crop,box in faces(frame,st.session_state.cascade):
                code,distance=model.predict(crop);observations.append((code,distance,box))
                if code:new+=int(store.mark(code,distance,source))
                else:unknown+=1
            preview.image(cv2.cvtColor(annotate(frame,observations),cv2.COLOR_BGR2RGB),caption='Actual local observation; unknown face images are not retained',width='stretch')
            outcome.caption(f'Detected faces: {len(observations)} · Unknown: {unknown} · New entries this frame: {new}')
        disabled=not consent or not students
        if disabled:st.info('Prerequisites: register consented profiles and confirm scan consent. Physical webcam availability is checked only when you start.')
        if st.button('Scan webcam for 10 seconds',disabled=disabled,type='primary'):
            try:
                st.session_state.scan_model=Recognizer(store.training_samples(),threshold);st.session_state.cascade=detector()
                measured=scan_camera(lambda frame:recognize(frame,'webcam'),camera)
                notify('success',f"Scan finished; camera released. {measured['frames']} actual frames in {measured['elapsed_seconds']:.2f} s.")
            except (AttendanceError,cv2.error,sqlite3.Error) as error:st.error('Scan stopped: '+str(error))
        photo=st.file_uploader('Optional consented photograph (one or more faces)',type=['jpg','jpeg','png'],key='recognize')
        if st.button('Recognize consented photograph',disabled=disabled or photo is None):
            try:
                st.session_state.scan_model=Recognizer(store.training_samples(),threshold);st.session_state.cascade=detector();recognize(decode_image(photo.getvalue()),'consented_photo')
            except (AttendanceError,cv2.error,sqlite3.Error) as error:st.error(str(error))

with tabs[1]:
    st.subheader('Enrollment starts with consent')
    st.write('Save only normalized grayscale face crops in private local SQLite. No raw full photographs, public uploads or remote embedding service. Provide at least five distinct, clear views of the same consenting person.')
    if synthetic:st.info('Actual biometric enrollment is disabled in the synthetic demonstration. Use Private workspace for consented registration.')
    else:
        code=st.text_input('Student code',max_chars=32);name=st.text_input('Display name',max_chars=80)
        granted=st.checkbox('I have this person’s explicit informed consent to store local face templates and attendance records.')
        files=st.file_uploader('5–20 consented face photographs',type=['jpg','jpeg','png'],accept_multiple_files=True)
        if st.button('Validate photographs and register',disabled=not granted):
            try:
                code,name=validate_identity(code,name,granted)
                if not 5<=len(files)<=20 or sum(f.size for f in files)>50*1024*1024:raise AttendanceError('Use 5–20 images totaling no more than 50 MB.')
                samples=[];cascade=detector()
                for file in files:
                    found=faces(decode_image(file.getvalue()),cascade)
                    if len(found)!=1:raise AttendanceError('Each registration photograph must contain exactly one detectable face. Nothing was registered.')
                    samples.append(found[0][0])
                store.register(code,name,samples,granted);notify('success','Consented profile registered locally. No existing profile overwritten.')
            except (AttendanceError,cv2.error,sqlite3.Error) as error:st.error(str(error))
        camera=st.selectbox('Enrollment webcam index',[0,1,2])
        if st.button('Capture webcam samples and register',disabled=not granted):
            try:
                code,name=validate_identity(code,name,granted)
                samples=[];seen=set();live=st.empty();cascade=detector()
                def collect(frame):
                    found=faces(frame,cascade);live.image(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB),caption='Consented local enrollment; no full frames saved',width='stretch')
                    if len(found)==1:
                        digest=hashlib.sha256(found[0][0].tobytes()).hexdigest()
                        if digest not in seen:seen.add(digest);samples.append(found[0][0])
                    return len(samples)<20
                scan_camera(collect,camera);store.register(code,name,samples,granted);notify('success','Consented webcam profile registered locally.')
            except (AttendanceError,cv2.error,sqlite3.Error) as error:st.error(str(error))

with tabs[2]:
    st.subheader('Recorded history, with its source')
    left,right=st.columns(2);start=left.date_input('Start UTC date',today-timedelta(days=30));end=right.date_input('End UTC date',today)
    try:
        if start>end:raise AttendanceError('Start date must not follow end date.')
        count=store.history_count(start,end);rows=store.history(start,end,500)
        st.caption(f"{count} matching {'record' if count==1 else 'records'} · preview at most 500 · UTC timestamps · synthetic and actual sources remain distinct")
        st.dataframe(pd.DataFrame(rows,columns=['student_code','name','utc_day','recorded_at_utc','source','distance']),hide_index=True,width='stretch')
        if count>1000:st.warning('CSV export limit is 1,000 records. Narrow the dates; no silent truncation.')
        else:st.download_button('Download attendance CSV',csv_bytes(store.history(start,end,1000)),file_name='attendance.csv',mime='text/csv',on_click='ignore')
    except AttendanceError as error:st.error(str(error))

with tabs[3]:
    st.subheader('Private by design, limited by evidence')
    st.write('Haar cascade face localization plus OpenCV LBPH recognition. Native distance threshold is not calibrated identity confidence. Lighting, pose, demographic variation and spoofed photos can cause errors. Human review is required; never use this as sole access control or punitive evidence.')
    st.write('One record per profile per UTC day is enforced by the database primary key. Unknown detections are not marked or saved. Templates are private personal data; filesystem permissions are not encryption against an administrator or malware.')
    if not synthetic and students:
        removal=st.selectbox('Profile to forget',[s['code'] for s in students]);confirm=st.text_input('Type the profile code to confirm deletion')
        st.warning('Forgetting a profile permanently removes its local face crops and associated attendance history. No automatic retention deletion occurs.')
        if st.button('Forget consented profile',disabled=confirm!=removal):store.forget(removal,confirmed=True);st.success('Profile and associated private records removed.');st.rerun()
    with st.expander('Registered profile metadata'):st.dataframe(pd.DataFrame(students),hide_index=True,width='stretch')
st.divider();st.caption('PRESENCE · Rebuilt portfolio edition · Local records, informed consent, human review')
