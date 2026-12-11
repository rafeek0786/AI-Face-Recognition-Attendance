from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_demo_is_labelled_and_prevents_duplicate_events():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run(timeout=30)
    assert not app.exception
    assert any('not genuine face recognition results' in c.value for c in app.caption)
    button=next(b for b in app.button if b.label=='Record synthetic attendance')
    button.click().run();assert not app.exception and any('No face recognition was performed' in m.value for m in app.success)
    next(b for b in app.button if b.label=='Record synthetic attendance').click().run()
    assert not app.exception and any('Duplicate attendance prevented' in m.value for m in app.info)
