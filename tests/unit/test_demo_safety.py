"""Safety rules of the demo seed. Behavioural: no network is used, and each test would fail loudly
if a guard let a hosted URL, the published local password or a non-demo identity through.
"""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[2] / "tools" / "demo"
sys.path.insert(0, str(DEMO))

import people  # noqa: E402
import seed  # noqa: E402
import verify  # noqa: E402

STRONG = "a-long-private-password-1"
HOSTED_AUTH = "https://proj.supabase.co"
HOSTED_API = "https://api.example.invalid"
LOCAL_AUTH = "http://127.0.0.1:54421"
LOCAL_API = "http://127.0.0.1:8010"


class NetworkUsed(AssertionError):
    pass


@pytest.fixture
def no_network(monkeypatch):
    """Any attempt to build an HTTP client fails the test: guards must stop the run first."""

    def boom(*a, **k):
        raise NetworkUsed("an HTTP client was created")

    monkeypatch.setattr(seed.httpx, "Client", boom)
    monkeypatch.setattr(verify.httpx, "Client", boom)


# ---- URL classification ------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:54421",
        "http://127.0.0.1:8010/api",
        "http://localhost:8010",
        "https://localhost",
        "http://LOCALHOST:1",
        "http://[::1]:8010/",
        "http://127.0.0.2:8010",
    ],
)
def test_genuine_local_urls_are_local(url):
    assert seed.is_local_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        # hosted
        "https://proj.supabase.co",
        "https://proj.supabase.co/auth/v1",
        "https://untold-api-y6vz.onrender.com",
        "http://0.0.0.0:8010",  # bind-all, not loopback
        # deceptive hostnames
        "http://localhost.evil.com",
        "http://127.0.0.1.evil.com",
        "http://evil.com/localhost",
        "http://evil.com/?127.0.0.1",
        "http://evil.com#@127.0.0.1",
        "http://evil.com#localhost",
        "http://localhost.:8010",
        "http://notlocalhost",
        "http://127.0.0.1x",
        # URL parsing edge cases: user info, backslashes, whitespace, control characters
        "http://127.0.0.1@evil.com",
        "http://localhost@evil.com",
        "http://evil.com@127.0.0.1",
        "http://evil.com\\@127.0.0.1",
        "http://evil.com:80\\@localhost",
        "http://127.0.0.1\\.evil.com",
        " http://127.0.0.1",
        "http://127.0.0.1 ",
        "http://127.0.0.1\t.evil.com",
        "http://127.0.0.1\n.evil.com",
        "http://127.0.0.1\x00.evil.com",
        # malformed
        "http://127.0.0.1:notaport",
        "http://127.0.0.1:99999999",
        "http://[::1",
        "127.0.0.1:54421",  # no scheme
        "localhost",
        "//127.0.0.1",
        "ftp://127.0.0.1",
        "file://localhost/etc",
        "",
        None,
        123,
    ],
)
def test_everything_else_is_not_local(url):
    assert seed.is_local_url(url) is False


# ---- --local and --reset -----------------------------------------------------------------------
def test_local_and_reset_accept_only_two_local_urls():
    seed.check_targets(LOCAL_AUTH, LOCAL_API, local=True, reset=False)
    seed.check_targets(LOCAL_AUTH, LOCAL_API, local=False, reset=True)
    seed.check_targets(LOCAL_AUTH, LOCAL_API, local=True, reset=True)
    seed.check_targets(HOSTED_AUTH, HOSTED_API, local=False, reset=False)  # a plain hosted run


@pytest.mark.parametrize("flag", ["local", "reset"])
@pytest.mark.parametrize(
    ("auth", "api"),
    [
        (HOSTED_AUTH, LOCAL_API),
        (LOCAL_AUTH, HOSTED_API),  # --local / --reset with a hosted API URL
        (HOSTED_AUTH, HOSTED_API),
        ("http://localhost.evil.com", LOCAL_API),
        (LOCAL_AUTH, "http://127.0.0.1@evil.com"),
        (LOCAL_AUTH, "http://evil.com\\@127.0.0.1"),
    ],
)
def test_local_and_reset_refuse_any_non_local_url(flag, auth, api):
    with pytest.raises(SystemExit):
        seed.check_targets(auth, api, local=flag == "local", reset=flag == "reset")


def _run_main(monkeypatch, argv, env=None):
    monkeypatch.setattr(sys, "argv", ["seed.py", *argv])
    for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY", "API_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    return seed.main()


def test_reset_against_a_hosted_url_is_refused_whatever_the_password(monkeypatch, no_network):
    for password in (STRONG, seed.LOCAL_PASSWORD, "x" * 40):
        with pytest.raises(SystemExit) as e:
            _run_main(
                monkeypatch,
                ["--reset", "--auth-url", HOSTED_AUTH, "--api-url", HOSTED_API],
                {"DEMO_PASSWORD": password},
            )
        assert "--reset" in str(e.value)
    with pytest.raises(SystemExit):  # hosted API behind a local-looking auth URL
        _run_main(
            monkeypatch,
            ["--reset", "--auth-url", LOCAL_AUTH, "--api-url", HOSTED_API],
            {"DEMO_PASSWORD": STRONG},
        )
    with pytest.raises(SystemExit):  # the default API URL is local, the auth URL is not
        _run_main(
            monkeypatch,
            ["--reset", "--auth-url", HOSTED_AUTH],
            {"DEMO_PASSWORD": STRONG},
        )


def test_local_flag_with_a_hosted_api_url_is_refused(monkeypatch, no_network):
    with pytest.raises(SystemExit) as e:
        _run_main(monkeypatch, ["--local", "--auth-url", LOCAL_AUTH, "--api-url", HOSTED_API])
    assert "--local" in str(e.value)
    with pytest.raises(SystemExit):
        _run_main(monkeypatch, ["--local", "--auth-url", HOSTED_AUTH, "--api-url", LOCAL_API])


def test_a_local_reset_is_not_blocked_by_the_guards(monkeypatch, no_network):
    """The guards stop the dangerous runs and nothing else: a legitimate local reset gets as far
    as creating its HTTP client."""
    with pytest.raises(NetworkUsed):
        _run_main(
            monkeypatch,
            ["--reset", "--local", "--auth-url", LOCAL_AUTH, "--api-url", LOCAL_API],
        )
    with pytest.raises(NetworkUsed):
        _run_main(
            monkeypatch,
            [
                "--reset",
                "--auth-url",
                "http://localhost:54421",
                "--api-url",
                "http://localhost:8010",
            ],
            {"DEMO_PASSWORD": STRONG},
        )


def test_the_plan_flag_needs_no_arguments_and_contacts_nothing(monkeypatch, no_network, capsys):
    assert _run_main(monkeypatch, ["--plan"]) == 0
    assert "Nothing was contacted" in capsys.readouterr().out


# ---- the destructive and creating calls guard themselves too -----------------------------------
def _seed_object(local: bool):
    s = object.__new__(seed.Seed)  # no HTTP client, no network
    s.local = local
    calls = []
    s.call = lambda token, method, path, **kw: calls.append(path)
    return s, calls


def test_delete_account_needs_a_local_stack_and_an_exact_demo_identity():
    s, calls = _seed_object(local=True)
    s.delete_account("t", people.KEYS["mira"])
    assert calls == ["/api/account/delete"]

    hosted, hosted_calls = _seed_object(local=False)
    with pytest.raises(seed.DemoSafetyError):
        hosted.delete_account("t", people.KEYS["mira"])
    assert hosted_calls == []

    for bad in (
        {"key": "mira", "email": "someone@example.com"},
        {"key": "nobody", "email": "x@demo.untold.example"},
        {"key": "mira", "email": "oren@demo.untold.example"},  # a real key, someone else's email
        {"key": "mira", "email": "mira@demo.untold.example.evil.com"},
        {},
    ):
        with pytest.raises(seed.DemoSafetyError):
            s.delete_account("t", bad)
    assert calls == ["/api/account/delete"]  # nothing else was sent


def test_create_user_only_creates_exact_demo_identities():
    s, _ = _seed_object(local=True)
    s.service = s.anon = ""
    for bad in ({"key": "mira", "email": "x@example.com"}, {"key": "zzz", "email": "a@b.c"}):
        with pytest.raises(seed.DemoSafetyError):
            s.create_user(bad)


# ---- verify.py shares the same classification --------------------------------------------------
def _run_verify(monkeypatch, argv, env=None):
    monkeypatch.setattr(sys, "argv", ["verify.py", *argv])
    for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "API_URL", "DEMO_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    return verify.main()


def test_verify_reuses_the_seed_classification():
    assert verify.check_targets is seed.check_targets
    assert verify.check_password is seed.check_password


@pytest.mark.parametrize(
    "auth",
    ["https://localhost.evil.com", "http://127.0.0.1.evil.com", "http://evil.com#@127.0.0.1"],
)
def test_verify_refuses_the_local_password_against_a_deceptive_host(monkeypatch, no_network, auth):
    with pytest.raises(SystemExit):
        _run_verify(
            monkeypatch,
            ["--auth-url", auth, "--api-url", LOCAL_API],
            {"DEMO_PASSWORD": seed.LOCAL_PASSWORD},
        )
    with pytest.raises(SystemExit):
        _run_verify(monkeypatch, ["--local", "--auth-url", auth, "--api-url", LOCAL_API])


def test_verify_local_flag_with_a_hosted_api_is_refused(monkeypatch, no_network):
    with pytest.raises(SystemExit):
        _run_verify(monkeypatch, ["--local", "--auth-url", LOCAL_AUTH, "--api-url", HOSTED_API])


def test_verify_still_runs_against_a_real_local_stack(monkeypatch, no_network):
    with pytest.raises(NetworkUsed):  # got past the guards to the first request
        _run_verify(monkeypatch, ["--local", "--auth-url", LOCAL_AUTH, "--api-url", LOCAL_API])


# ---- the rules hold under python -O ------------------------------------------------------------
OPTIMIZED = r"""
import sys
sys.path.insert(0, {demo!r})
try:
    assert False
    asserts_active = False
except AssertionError:
    asserts_active = True
print("asserts_active", asserts_active)

import seed, people

def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except (SystemExit, seed.DemoSafetyError):
        return True
    return False

print("reset_hosted_refused", refused(seed.check_targets, "https://proj.supabase.co",
      "https://api.example.invalid", local=False, reset=True))
print("local_hosted_api_refused", refused(seed.check_targets, "http://127.0.0.1:1",
      "https://api.example.invalid", local=True, reset=False))
print("local_password_refused", refused(seed.check_password, seed.LOCAL_PASSWORD,
      "https://proj.supabase.co", False))
print("short_password_refused", refused(seed.check_password, "short", "https://proj.supabase.co", False))
s = object.__new__(seed.Seed); s.local = False
s.call = lambda *a, **k: print("REQUEST SENT")
print("delete_on_hosted_refused", refused(s.delete_account, "t", people.KEYS["mira"]))
s.local = True
print("delete_stranger_refused", refused(s.delete_account, "t", {{"key": "mira", "email": "a@b.c"}}))
print("deceptive_host_not_local", not seed.is_local_url("http://evil.com\\@127.0.0.1"))
"""


def test_every_safety_check_stays_active_under_optimized_python():
    code = OPTIMIZED.format(demo=str(DEMO))
    out = subprocess.run(
        [sys.executable, "-O", "-c", code],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    seen = dict(line.split(" ", 1) for line in out.stdout.strip().splitlines())
    assert seen.pop("asserts_active") == "False", "-O did not disable asserts: test is invalid"
    assert "REQUEST SENT" not in out.stdout
    assert seen and all(v == "True" for v in seen.values()), seen


@pytest.mark.parametrize("name", ["seed.py", "verify.py", "people.py", "judge_replies.py"])
def test_no_assert_statements_in_the_demo_tools(name):
    tree = ast.parse((DEMO / name).read_text(encoding="utf-8"))
    asserts = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    assert asserts == [], f"{name} uses assert for control flow at lines {asserts}"
