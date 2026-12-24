from app.main import SERVICE, handle


def test_health():
    assert handle("/healthz") == (200, {"status": "ok"})


def test_root_names_the_service():
    status, body = handle("/")
    assert status == 200 and body["service"] == SERVICE


def test_unknown_path():
    assert handle("/nope")[0] == 404
