import pandas as pd
def csv_bytes(rows):
    frame=pd.DataFrame(rows,columns=['student_code','name','utc_day','recorded_at_utc','source','distance'])
    for name in frame.select_dtypes(include=['object','string']):
        frame[name]=frame[name].map(lambda v:"'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v)
    return frame.to_csv(index=False).encode('utf-8')
