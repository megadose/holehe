"""Bulk email checking (issue #183), with mocked modules: no network."""
import sys

import pytest
import trio

from holehe import core


def test_parse_emails_space_and_comma_separated():
    assert core.parse_emails(["a@example.com", "b@example.com"]) == [
        "a@example.com", "b@example.com"]
    assert core.parse_emails(["a@example.com,b@example.com"]) == [
        "a@example.com", "b@example.com"]
    assert core.parse_emails(["a@example.com, b@example.com", "c@example.com"]) == [
        "a@example.com", "b@example.com", "c@example.com"]
    assert core.parse_emails(["a@example.com,,", ""]) == ["a@example.com"]
    assert core.parse_emails([]) == []


def test_read_emails_file(tmp_path):
    path = tmp_path / "emails.txt"
    path.write_text(
        "# targets\n"
        "a@example.com\n"
        "\n"
        "b@example.com,c@example.com\n"
        "  d@example.com  \n",
        encoding="utf8",
    )
    assert core.read_emails_file(str(path)) == [
        "a@example.com", "b@example.com", "c@example.com", "d@example.com"]


@pytest.fixture
def checked(monkeypatch):
    """Replace the website modules with one fake, recording checked emails."""
    seen = []

    async def fake_site(email, client, out):
        seen.append(email)
        out.append({
            "name": "fake",
            "domain": "fake.example",
            "rateLimit": False,
            "exists": True,
            "emailrecovery": None,
            "phoneNumber": None,
            "others": None,
        })

    class FakeClient:
        def __init__(self, timeout=None):
            pass

        async def aclose(self):
            pass

    monkeypatch.setattr(core.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(core, "check_update", lambda: None)
    monkeypatch.setattr(core, "import_submodules", lambda package: {})
    monkeypatch.setattr(core, "get_functions", lambda modules, args: [fake_site])
    return seen


def run_cli(monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", ["holehe"] + argv)
    trio.run(core.maincore)


def test_bulk_checks_every_email_in_order(checked, monkeypatch, capsys):
    run_cli(monkeypatch, ["--no-color", "a@example.com,b@example.com",
                          "c@example.com"])
    assert checked == ["a@example.com", "b@example.com", "c@example.com"]
    out = capsys.readouterr().out
    for email in checked:
        assert "   " + email in out  # per-email result header
    assert out.index("a@example.com") < out.index("b@example.com") \
        < out.index("c@example.com")
    # The terminal must not be cleared between emails, or earlier
    # results would be erased before they can be read.
    assert "\033[H\033[J" not in out


def test_bulk_from_file(checked, monkeypatch, tmp_path, capsys):
    path = tmp_path / "emails.txt"
    path.write_text("a@example.com\nb@example.com\n", encoding="utf8")
    run_cli(monkeypatch, ["--no-color", "--file", str(path)])
    assert checked == ["a@example.com", "b@example.com"]
    out = capsys.readouterr().out
    assert "   a@example.com" in out
    assert "   b@example.com" in out


def test_single_email_unchanged(checked, monkeypatch, capsys):
    run_cli(monkeypatch, ["--no-color", "--no-clear", "a@example.com"])
    assert checked == ["a@example.com"]
    out = capsys.readouterr().out
    assert out.count("   a@example.com") == 1
    assert "[+] fake.example" in out
    assert "1 websites checked in" in out


def test_invalid_email_in_bulk_checks_nothing(checked, monkeypatch):
    with pytest.raises(SystemExit):
        run_cli(monkeypatch, ["a@example.com", "not-an-email"])
    assert checked == []


def test_bulk_csv_exports_every_email(checked, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    run_cli(monkeypatch, ["--no-color", "--csv",
                          "a@example.com", "b@example.com"])
    assert checked == ["a@example.com", "b@example.com"]
    assert len(list(tmp_path.glob("holehe_*_results.csv"))) == 2


def test_single_csv_still_exits_with_message(checked, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        run_cli(monkeypatch, ["--no-color", "--csv", "a@example.com"])
    assert str(excinfo.value).startswith("All results have been exported to ")
    assert len(list(tmp_path.glob("holehe_*_results.csv"))) == 1
