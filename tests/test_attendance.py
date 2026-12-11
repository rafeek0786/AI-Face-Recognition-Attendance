from datetime import datetime,timezone,timedelta
import sqlite3
import cv2,numpy as np,pytest
from attendance.store import Store,AttendanceError
from attendance.vision import Recognizer,faces,decode_image,annotate,scan_camera
from attendance.export import csv_bytes

def patterns(seed=42):
    rng=np.random.default_rng(seed);return [rng.integers(0,256,(128,128),dtype=np.uint8) for _ in range(5)]

@pytest.fixture
def store(tmp_path):
    value=Store(tmp_path/'isolated.sqlite')
    yield value
    value.close()

def test_registration_requires_consent_and_distinct_samples(store):
    images=patterns()
    with pytest.raises(AttendanceError):store.register('TEST','Synthetic fixture',images)
    with pytest.raises(AttendanceError):store.register('TEST','Synthetic fixture',[images[0]]*5,True)
    assert store.students()==[]
    store.register('TEST','Synthetic fixture',images,True)
    assert store.students()[0]['sample_count']==5
    with pytest.raises(AttendanceError):store.register('TEST','No overwrite',images,True)
    assert len(store.students())==1

def test_sql_bound_values_daily_dedup_and_sources(store):
    store.register('TEST',"O'Fixture",patterns(),True)
    day=datetime(2026,1,2,10,tzinfo=timezone.utc)
    assert store.mark('TEST',12.5,now=day)
    assert not store.mark('TEST',11,now=day+timedelta(hours=1))
    assert store.mark('TEST',10,now=day+timedelta(days=1))
    rows=store.history(day.date(),(day+timedelta(days=1)).date())
    assert len(rows)==2 and rows[0]['name']=="O'Fixture" and rows[0]['source']=='webcam'
    with pytest.raises(AttendanceError):store.mark('UNKNOWN',10)
    with pytest.raises(AttendanceError):store.mark('TEST',None)

def test_reopen_preserves_records(tmp_path):
    path=tmp_path/'persistence.sqlite';first=Store(path);first.register('TEST','Synthetic fixture',patterns(),True)
    first.mark('TEST',source='synthetic_demo');first.close()
    second=Store(path)
    assert len(second.students())==1 and len(second.training_samples())==5
    today=datetime.now(timezone.utc).date();assert second.history_count(today,today)==1
    assert second.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert second.db.execute('PRAGMA foreign_key_check').fetchall()==[]
    second.close()

def test_forget_requires_confirmation_and_removes_only_selected_profile(store):
    store.register('ONE','Synthetic one',patterns(1),True);store.register('TWO','Synthetic two',patterns(2),True)
    store.mark('ONE',source='synthetic_demo');store.mark('TWO',source='synthetic_demo')
    with pytest.raises(AttendanceError):store.forget('ONE')
    store.forget('ONE',True)
    assert [s['code'] for s in store.students()]==['TWO']
    assert len(store.training_samples())==5

def test_actual_lbph_pattern_matching_not_a_human_accuracy_claim():
    images=patterns();other=patterns(3);model=Recognizer([('A',a) for a in images]+[('B',b) for b in other],threshold=0)
    code,distance=model.predict(images[0]);assert code=='A' and distance==pytest.approx(0)
    code,distance=model.predict(np.zeros((128,128),dtype=np.uint8));assert code is None and distance>0

def test_detector_rejects_blank_and_invalid_images():
    assert faces(np.zeros((240,320,3),dtype=np.uint8))==[]
    with pytest.raises(AttendanceError):decode_image(b'not an image')
    ok,png=cv2.imencode('.png',np.zeros((100,100,3),dtype=np.uint8));assert ok
    assert decode_image(png.tobytes()).shape==(100,100,3)

def test_camera_is_released_on_callback_failure(monkeypatch):
    class FakeCamera:
        released=False
        def isOpened(self):return True
        def read(self):return True,np.zeros((100,100,3),dtype=np.uint8)
        def release(self):self.released=True
    camera=FakeCamera();monkeypatch.setattr(cv2,'VideoCapture',lambda *a:camera)
    def fail(frame):raise AttendanceError('Injected callback failure')
    with pytest.raises(AttendanceError):scan_camera(fail,seconds=1)
    assert camera.released

def test_unknown_database_schema_is_preserved(tmp_path):
    file=tmp_path/'unrelated.sqlite';connection=sqlite3.connect(file);connection.execute('CREATE TABLE unrelated(value)');connection.commit();connection.close()
    before=file.read_bytes()
    with pytest.raises(AttendanceError):Store(file)
    assert file.read_bytes()==before

def test_export_formula_safety_and_explicit_synthetic_source(store):
    store.register('TEST','=Synthetic',patterns(),True);store.mark('TEST',source='synthetic_demo')
    today=datetime.now(timezone.utc).date();data=csv_bytes(store.history(today,today)).decode()
    assert "'=Synthetic" in data and 'synthetic_demo' in data and 'recorded_at_utc' in data

def test_concurrent_sessions_cannot_duplicate_attendance(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path=tmp_path/'concurrent.sqlite';first=Store(path);first.register('TEST','Synthetic fixture',patterns(),True);second=Store(path)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(lambda value:value.mark('TEST',source='synthetic_demo'),[first,second]))
        assert sorted(outcomes)==[False,True]
    finally:first.close();second.close()
