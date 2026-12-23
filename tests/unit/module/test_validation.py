#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import base64
import io
import json
import runpy

import pytest

import agent
import agent.ldapproxy
from conftest import ROOT

STEP = str(ROOT / "imageroot/actions/configure-module/02settings_validation")
PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff"
LIMIT = 512 * 1024


def b64(data):
    return base64.b64encode(data).decode()


def valid(**changes):
    data = {"expire_default": "1week", "expire_max": "1year", "ldap_domain": "", "logo": ""}
    data.update(changes)
    return data


class Env:
    def __init__(self):
        self.weights = []
        self.statuses = []
        self.domains = ["ad.example.org", "ldap.example.org"]
        self.created = 0
        self.constructor_failure = None
        self.list_failure = None


@pytest.fixture
def env(monkeypatch):
    fake = Env()

    class FakeLdapproxy:
        def __init__(self):
            fake.created += 1
            if fake.constructor_failure:
                raise fake.constructor_failure

        def get_domains_list(self):
            if fake.list_failure:
                raise fake.list_failure
            return fake.domains

    monkeypatch.setattr(agent, "set_weight", lambda name, weight: fake.weights.append((name, weight)))
    monkeypatch.setattr(agent, "set_status", lambda status: fake.statuses.append(status))
    monkeypatch.setattr(agent.ldapproxy, "Ldapproxy", FakeLdapproxy)
    return fake


@pytest.fixture
def step(env, monkeypatch, capsys):
    def run(data):
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(data)))
        try:
            runpy.run_path(STEP, run_name="__main__")
        except SystemExit as exc:
            return exc.code, json.loads(capsys.readouterr().out)
        out = capsys.readouterr()
        assert out.out == "" and out.err == ""
        return None, []
    return run


def error(field, value, code):
    return {"field": field, "parameter": field, "value": value, "error": code}


def test_valid_input_prints_nothing(step, env):
    assert step(valid()) == (None, [])
    assert env.statuses == []


def test_weight_is_zero(step, env):
    step(valid())
    assert env.weights == [("02settings_validation", 0)]


@pytest.mark.parametrize("default, maximum", [
    ("5min", "5min"), ("5min", "never"), ("1week", "1week"), ("1week", "1month"), ("never", "never"),
])
def test_expire_default_up_to_the_max(step, default, maximum):
    assert step(valid(expire_default=default, expire_max=maximum)) == (None, [])


@pytest.mark.parametrize("default, maximum", [
    ("10min", "5min"), ("never", "1year"), ("1week", "1day"), ("1year", "1month"),
])
def test_expire_default_above_the_max(step, env, default, maximum):
    code, errors = step(valid(expire_default=default, expire_max=maximum))
    assert code == 2
    assert errors == [error("expire_default", default, "expire_default_above_max")]
    assert env.statuses == ["validation-failed"]


def test_known_domain(step, env):
    assert step(valid(ldap_domain="ldap.example.org")) == (None, [])
    assert env.created == 1


def test_unknown_domain(step, env):
    code, errors = step(valid(ldap_domain="other.example.org"))
    assert code == 2
    assert errors == [error("ldap_domain", "other.example.org", "ldap_domain_unknown")]
    assert env.statuses == ["validation-failed"]


def test_no_domain_does_not_ask_ldapproxy(step, env):
    step(valid(ldap_domain=""))
    assert env.created == 0


def test_no_domain_is_valid_when_the_list_is_empty(step, env):
    env.domains = []
    assert step(valid(ldap_domain="")) == (None, [])


def test_empty_domain_list_rejects_a_domain(step, env):
    env.domains = []
    code, errors = step(valid(ldap_domain="ad.example.org"))
    assert code == 2
    assert errors == [error("ldap_domain", "ad.example.org", "ldap_domain_unknown")]


def test_ldapproxy_failure_at_the_connection_is_not_a_valid_input(step, env, capsys):
    env.constructor_failure = RuntimeError("no ldapproxy")
    with pytest.raises(RuntimeError):
        step(valid(ldap_domain="ad.example.org"))
    assert capsys.readouterr().out == ""
    assert env.statuses == []


def test_ldapproxy_failure_at_the_list_is_not_a_valid_input(step, env, capsys):
    env.list_failure = RuntimeError("no list")
    with pytest.raises(RuntimeError):
        step(valid(ldap_domain="ad.example.org"))
    assert capsys.readouterr().out == ""
    assert env.statuses == []


@pytest.mark.parametrize("logo", [
    PNG, JPEG, PNG + b"x" * 100, JPEG + b"\xe0" + b"x" * 100,
    PNG + b"x" * (LIMIT - len(PNG)), JPEG + b"x" * (LIMIT - len(JPEG)),
])
def test_valid_logo(step, logo):
    assert step(valid(logo=b64(logo))) == (None, [])


@pytest.mark.parametrize("logo", [None, ""])
def test_no_logo(step, logo):
    assert step(valid(logo=logo)) == (None, [])


def test_missing_logo_key(step):
    data = valid()
    del data["logo"]
    assert step(data) == (None, [])


@pytest.mark.parametrize("logo", [
    "not base64!",
    b64(b"GIF89a" + b"x" * 20),
    b64(b"<svg xmlns='http://www.w3.org/2000/svg'/>"),
    b64(b"\x89PNG"),
    b64(b"\xff\xd8"),
    b64(b"plain text"),
    b64(b" " + PNG),
])
def test_invalid_logo_format(step, env, logo):
    code, errors = step(valid(logo=logo))
    assert code == 2
    assert errors == [error("logo", "", "logo_invalid_format")]
    assert env.statuses == ["validation-failed"]


@pytest.mark.parametrize("logo", [
    PNG + b"x" * (LIMIT - len(PNG) + 1), JPEG + b"x" * (LIMIT - len(JPEG) + 1),
])
def test_logo_too_large(step, logo):
    code, errors = step(valid(logo=b64(logo)))
    assert code == 2
    assert errors == [error("logo", "", "logo_too_large")]


def test_an_oversized_non_image_is_a_format_error(step):
    _, errors = step(valid(logo=b64(b"x" * (LIMIT + 1))))
    assert errors == [error("logo", "", "logo_invalid_format")]


def test_two_errors_together(step):
    code, errors = step(valid(expire_default="never", expire_max="1day", ldap_domain="nope"))
    assert code == 2
    assert errors == [
        error("expire_default", "never", "expire_default_above_max"),
        error("ldap_domain", "nope", "ldap_domain_unknown"),
    ]


def test_all_errors_together(step, env):
    data = valid(expire_default="never", expire_max="1day", ldap_domain="nope", logo="@@")
    code, errors = step(data)
    assert code == 2
    assert [item["error"] for item in errors] == [
        "expire_default_above_max", "ldap_domain_unknown", "logo_invalid_format"]
    assert env.statuses == ["validation-failed"]


def test_domain_and_big_logo(step):
    _, errors = step(valid(ldap_domain="nope", logo=b64(PNG + b"x" * LIMIT)))
    assert [item["error"] for item in errors] == ["ldap_domain_unknown", "logo_too_large"]
