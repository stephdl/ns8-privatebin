#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where a script catches every Exception."""

import io
import runpy
import subprocess

import pytest

import agent
import agent.ldapproxy
from conftest import ROOT


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked():
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_status("x"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.run("module/x", "action"))


def test_ldapproxy_not_faked():
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(agent.ldapproxy.Ldapproxy)


def test_dunder_names_stay_attribute_errors():
    assert not hasattr(agent, "__wrapped__")
    assert not hasattr(agent.tasks, "__wrapped__")


def test_command_not_faked():
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        swallow(lambda: subprocess.run(["true"]))
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        swallow(lambda: subprocess.Popen(["true"]))


def test_config_script_without_the_fake_runs_no_command(state, monkeypatch):
    monkeypatch.setenv("AGENT_INSTALL_DIR", str(ROOT / "imageroot"))
    monkeypatch.setenv("TRAEFIK_HOST", "paste.example.org")
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        runpy.run_path(str(ROOT / "imageroot/bin/privatebin-config"), run_name="__main__")


def test_validation_step_without_the_fakes_calls_no_agent(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO('{"expire_default": "1day", "expire_max": "1day", "ldap_domain": ""}'))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        runpy.run_path(str(ROOT / "imageroot/actions/configure-module/02settings_validation"), run_name="__main__")
