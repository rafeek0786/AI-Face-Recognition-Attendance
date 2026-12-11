from datetime import datetime,timezone
from pathlib import Path
import hashlib,re,sqlite3,threading
import cv2
import numpy as np

class AttendanceError(ValueError):pass

def validate_identity(code,name,consent):
    if consent is not True:raise AttendanceError('Explicit informed consent is required before saving face templates.')
    code=code.strip();name=name.strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}',code) or not 1<=len(name)<=80 or any(ord(c)<32 for c in name):raise AttendanceError('Use a 1–32 character letter/number/_/- code and a name of 1–80 characters.')
    return code,name

class Store:
    def __init__(self,path):
        self.lock=threading.RLock()
        self.db=sqlite3.connect(str(path),timeout=5,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA busy_timeout=5000')
        version=self.db.execute('PRAGMA user_version').fetchone()[0]
        tables=[row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        if version not in (0,1) or version==0 and tables or version==1 and set(tables)!={'students','samples','attendance'}:
            self.db.close();raise AttendanceError('Unrecognized database schema; existing data was not migrated or reset.')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS students(code TEXT PRIMARY KEY,name TEXT NOT NULL,consented_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS samples(student_code TEXT NOT NULL REFERENCES students(code) ON DELETE CASCADE,digest TEXT NOT NULL,png BLOB NOT NULL,PRIMARY KEY(student_code,digest));
        CREATE TABLE IF NOT EXISTS attendance(student_code TEXT NOT NULL REFERENCES students(code) ON DELETE CASCADE,utc_day TEXT NOT NULL,recorded_at_utc TEXT NOT NULL,source TEXT NOT NULL,distance REAL,PRIMARY KEY(student_code,utc_day));
        CREATE INDEX IF NOT EXISTS ix_attendance_time ON attendance(recorded_at_utc);
        CREATE INDEX IF NOT EXISTS ix_attendance_day ON attendance(utc_day);
        PRAGMA user_version=1;
        ''')

    def students(self):
        with self.lock:return [dict(row) for row in self.db.execute('SELECT code,name,consented_at,(SELECT COUNT(*) FROM samples WHERE student_code=students.code) AS sample_count FROM students ORDER BY code')]

    def register(self,code,name,samples,consent=False):
        code,name=validate_identity(code,name,consent)
        if not 5<=len(samples)<=20:raise AttendanceError('Provide 5–20 distinct detected face samples.')
        encoded={}
        for sample in samples:
            if not isinstance(sample,np.ndarray) or sample.shape!=(128,128) or sample.dtype!=np.uint8:raise AttendanceError('Invalid normalized grayscale face sample.')
            ok,png=cv2.imencode('.png',sample)
            if not ok or png.nbytes>32768:raise AttendanceError('Face sample could not be encoded within bounds.')
            data=png.tobytes();encoded[hashlib.sha256(data).hexdigest()]=data
        if len(encoded)<5:raise AttendanceError('At least five distinct face samples are required; duplicate frames are not sufficient.')
        with self.lock,self.db:
            if len(self.students())>=200:raise AttendanceError('Local registry limit is 200 profiles.')
            try:self.db.execute('INSERT INTO students VALUES(?,?,?)',(code,name,datetime.now(timezone.utc).isoformat()))
            except sqlite3.IntegrityError as error:raise AttendanceError('That student code is already registered. No existing profile was overwritten.') from error
            self.db.executemany('INSERT INTO samples VALUES(?,?,?)',[(code,digest,data) for digest,data in encoded.items()])

    def training_samples(self):
        with self.lock:
            return [(row['student_code'],cv2.imdecode(np.frombuffer(row['png'],dtype=np.uint8),cv2.IMREAD_GRAYSCALE)) for row in self.db.execute('SELECT student_code,png FROM samples ORDER BY student_code,digest')]

    def mark(self,code,distance=None,source='webcam',now=None):
        if source not in {'webcam','consented_photo','synthetic_demo'}:raise AttendanceError('Unsupported attendance source.')
        if source!='synthetic_demo' and (distance is None or not np.isfinite(distance) or not 0<=distance<=10000):raise AttendanceError('An actual finite recognition distance is required.')
        timestamp=now or datetime.now(timezone.utc)
        if timestamp.tzinfo is None:raise AttendanceError('Attendance timestamps must be timezone-aware.')
        timestamp=timestamp.astimezone(timezone.utc)
        with self.lock,self.db:
            if not self.db.execute('SELECT 1 FROM students WHERE code=?',(code,)).fetchone():raise AttendanceError('Unknown or removed student; attendance not recorded.')
            cursor=self.db.execute('INSERT OR IGNORE INTO attendance VALUES(?,?,?,?,?)',(code,timestamp.date().isoformat(),timestamp.isoformat(),source,distance))
            return cursor.rowcount==1

    def history(self,start,end,limit=500):
        if not 1<=limit<=1000 or start>end:raise AttendanceError('Invalid history range or result limit.')
        with self.lock:return [dict(row) for row in self.db.execute('SELECT a.student_code,s.name,a.utc_day,a.recorded_at_utc,a.source,a.distance FROM attendance a JOIN students s ON s.code=a.student_code WHERE a.utc_day BETWEEN ? AND ? ORDER BY a.recorded_at_utc DESC LIMIT ?',(str(start),str(end),limit))]

    def history_count(self,start,end):
        with self.lock:return self.db.execute('SELECT COUNT(*) FROM attendance WHERE utc_day BETWEEN ? AND ?',(str(start),str(end))).fetchone()[0]

    def forget(self,code,confirmed=False):
        if not confirmed:raise AttendanceError('Explicit confirmation is required to remove a profile and its private history.')
        with self.lock,self.db:self.db.execute('DELETE FROM students WHERE code=?',(code,))

    def close(self):self.db.close()
