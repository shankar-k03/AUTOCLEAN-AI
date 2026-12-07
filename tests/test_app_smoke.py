from streamlit.testing.v1 import AppTest


def test_app_starts_without_uploaded_dataset():
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.title) > 0
