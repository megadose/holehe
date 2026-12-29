import httpx
import pytest

from holehe import core


def test_check_update_survives_network_error(monkeypatch):
    def boom(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(core.httpx, "get", boom)
    # Must not raise when PyPI is unreachable.
    assert core.check_update() is None


def test_check_update_survives_bad_payload(monkeypatch):
    class Resp:
        def json(self):
            return {"unexpected": True}

    monkeypatch.setattr(core.httpx, "get", lambda *a, **k: Resp())
    assert core.check_update() is None


def test_check_update_noop_when_up_to_date(monkeypatch):
    class Resp:
        def json(self):
            return {"info": {"version": core.__version__}}

    monkeypatch.setattr(core.httpx, "get", lambda *a, **k: Resp())
    assert core.check_update() is None


@pytest.mark.parametrize("version", [None, 3, "", ["1.0"]])
def test_check_update_ignores_unusable_version(monkeypatch, version):
    class Resp:
        def json(self):
            return {"info": {"version": version}}

    def no_upgrade(*args, **kwargs):
        raise AssertionError("pip must not be started for an unusable version")

    monkeypatch.setattr(core.httpx, "get", lambda *a, **k: Resp())
    monkeypatch.setattr(core, "Popen", no_upgrade)
    assert core.check_update() is None
