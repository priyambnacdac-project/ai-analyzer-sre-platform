from app import app


def test_hello_ok():
    r = app.test_client().get("/")
    assert r.status_code == 200
    assert "pod" in r.get_json()


def test_fail_is_500():
    assert app.test_client().get("/fail").status_code == 500


def test_metrics_exposed():
    c = app.test_client()
    c.get("/")
    body = c.get("/metrics").get_data(as_text=True)
    assert "http_requests_total" in body
    assert 'le="0.3"' in body
