import pytest
from scrane import server

def test_server_launch_uses_configured_bind_and_port(monkeypatch):
    called = {}
    monkeypatch.setenv("SCRANE_HOST", "0.0.0.0")
    monkeypatch.setenv("SCRANE_PORT", "8123")
    monkeypatch.setenv("SCRANE_LOG_LEVEL", "warning")
    monkeypatch.setattr(server.uvicorn, "run", lambda *args, **kwargs: called.update(args=args, kwargs=kwargs))
    server.main()
    assert called["kwargs"]["host"] == "0.0.0.0"
    assert called["kwargs"]["port"] == 8123

def test_server_rejects_invalid_port(monkeypatch):
    monkeypatch.setenv("SCRANE_PORT", "70000")
    with pytest.raises(SystemExit):
        server.main()
