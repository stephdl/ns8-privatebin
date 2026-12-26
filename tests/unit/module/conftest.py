#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import os
import pathlib
import runpy
import socket
import subprocess
import sys
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/unit/stubs"))
# The core puts this folder in the PYTHONPATH of every action
sys.path.insert(0, str(ROOT / "imageroot/pypkg"))

import agent  # noqa: E402,F401  # a test file that runs alone still needs it in sys.modules
import agent.ldapproxy  # noqa: E402,F401

HOST = "paste.example.org"


def not_faked(*args, **kwargs):
    pytest.fail(f"call not faked by this test: {args}")


@pytest.fixture(autouse=True)
def no_real_call(monkeypatch):
    """A test never runs a command, downloads a file or opens a socket."""
    monkeypatch.setattr(subprocess, "run", not_faked)
    monkeypatch.setattr(subprocess, "Popen", not_faked)
    monkeypatch.setattr(urllib.request, "urlopen", not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", not_faked)


@pytest.fixture
def state(tmp_path, monkeypatch):
    """An empty state directory, as the current directory like in a real action."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


class Config:
    """Runs imageroot/bin/privatebin-config whole, with discover-ldap faked."""

    def __init__(self, state, monkeypatch):
        self.state = state
        self.calls = []
        self.failure = None
        self.files_at_call = None
        monkeypatch.setenv("AGENT_INSTALL_DIR", str(ROOT / "imageroot"))
        monkeypatch.setenv("TRAEFIK_HOST", HOST)
        monkeypatch.delenv("AGENT_STATE_DIR", raising=False)
        monkeypatch.setattr(subprocess, "run", self.fake_run)

    def fake_run(self, args, **kwargs):
        self.calls.append((args, kwargs))
        self.files_at_call = sorted(os.listdir("privatebin"))
        if self.failure:
            raise self.failure
        return subprocess.CompletedProcess(args, 0)

    def settings(self, **values):
        (self.state / "privatebin").mkdir(exist_ok=True)
        (self.state / "privatebin/settings.json").write_text(json.dumps(values))

    def run(self):
        runpy.run_path(str(ROOT / "imageroot/bin/privatebin-config"), run_name="__main__")

    def read(self, name):
        return (self.state / "privatebin" / name).read_text()

    def snapshot(self):
        folder = self.state / "privatebin"
        return {path.name: path.read_bytes() for path in folder.iterdir()}


@pytest.fixture
def config(state, monkeypatch):
    return Config(state, monkeypatch)
