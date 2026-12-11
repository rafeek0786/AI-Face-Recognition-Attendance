import time
from io import BytesIO
import cv2
import numpy as np
from PIL import Image
from .store import AttendanceError

def detector():
    cascade=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    if cascade.empty():raise AttendanceError('Bundled OpenCV face detector is unavailable.')
    return cascade

def decode_image(payload):
    if not payload or len(payload)>8*1024*1024:raise AttendanceError('Use a nonempty face image up to 8 MB.')
    try:
        with Image.open(BytesIO(payload)) as header:
            if header.width*header.height>12_000_000:raise AttendanceError('Image exceeds 12 megapixels; resize before upload.')
    except (OSError,Image.DecompressionBombError) as error:raise AttendanceError('Invalid or oversized image header.') from error
    image=cv2.imdecode(np.frombuffer(payload,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise AttendanceError('Image could not be decoded.')
    if image.shape[0]*image.shape[1]>12_000_000:raise AttendanceError('Image exceeds 12 megapixels; resize before upload.')
    return image

def faces(frame,cascade=None):
    if frame is None or frame.ndim!=3:raise AttendanceError('A valid BGR camera frame is required.')
    height,width=frame.shape[:2];factor=min(1,800/max(height,width))
    scaled=cv2.resize(frame,None,fx=factor,fy=factor) if factor<1 else frame
    gray=cv2.cvtColor(scaled,cv2.COLOR_BGR2GRAY)
    rectangles=(cascade or detector()).detectMultiScale(gray,scaleFactor=1.1,minNeighbors=6,minSize=(60,60))
    output=[]
    for x,y,w,h in list(rectangles)[:10]:
        crop=cv2.equalizeHist(cv2.resize(gray[y:y+h,x:x+w],(128,128),interpolation=cv2.INTER_AREA))
        output.append((crop,tuple(int(v/factor) for v in (x,y,w,h))))
    return output

class Recognizer:
    def __init__(self,samples,threshold=55):
        if not 0<=threshold<=150:raise AttendanceError('Distance threshold must be 0–150; lower is stricter.')
        if not samples:raise AttendanceError('Register consented face samples before recognition.')
        self.threshold=threshold;self.codes=sorted({code for code,_ in samples})
        mapping={code:i for i,code in enumerate(self.codes)}
        self.model=cv2.face.LBPHFaceRecognizer_create()
        self.model.train([image for _,image in samples],np.array([mapping[code] for code,_ in samples],dtype=np.int32))

    def predict(self,crop):
        label,distance=self.model.predict(crop)
        return (self.codes[label] if 0<=label<len(self.codes) and np.isfinite(distance) and distance<=self.threshold else None),float(distance)

def scan_camera(on_frame,index=0,seconds=10):
    if index not in (0,1,2) or not 1<=seconds<=15:raise AttendanceError('Use camera 0–2 and scan 1–15 seconds.')
    camera=cv2.VideoCapture(index,cv2.CAP_DSHOW) if hasattr(cv2,'CAP_DSHOW') and __import__('os').name=='nt' else cv2.VideoCapture(index)
    try:
        if not camera.isOpened():raise AttendanceError('Webcam unavailable or permission denied. No substitute video is presented.')
        start=time.monotonic();frames=0
        while time.monotonic()-start<seconds and frames<150:
            ok,frame=camera.read()
            if not ok:raise AttendanceError('Camera frame unavailable; scan stopped.')
            keep_going=on_frame(frame);frames+=1
            if keep_going is False:break
            time.sleep(.08)
        return {'frames':frames,'elapsed_seconds':time.monotonic()-start}
    finally:camera.release()

def annotate(frame,observations):
    out=frame.copy()
    for code,distance,(x,y,w,h) in observations:
        color=(70,170,30) if code else (50,65,215)
        cv2.rectangle(out,(x,y),(x+w,y+h),color,2)
        cv2.putText(out,(code or 'Unknown')+f' | distance {distance:.1f}',(x,max(20,y-8)),cv2.FONT_HERSHEY_SIMPLEX,.5,color,1)
    return out
