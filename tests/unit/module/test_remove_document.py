#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""The remove-document step, run whole with its commands faked."""

import io
import json
import runpy
import subprocess
import sys

import pytest

import agent
from conftest import ROOT

STEP = str(ROOT / "imageroot/actions/remove-document/20remove")
ID = "6b178026c4d501e2"


class Node:
    """Answers each command: (exit code, stdout, stderr), or an exception to raise."""

    def __init__(self):
        self.exec = (0, f"{ID}\n", "")
        self.ps = (0, "privatebin-app\n", "")
        self.calls = {}
        self.statuses = []

    def run(self, args, **kwargs):
        name = args[1]
        assert args[0] == "podman" and name in ("exec", "ps")
        self.calls[name] = (args, kwargs)
        answer = getattr(self, name)
        if isinstance(answer, Exception):
            raise answer
        return subprocess.CompletedProcess(args, *answer)


@pytest.fixture
def node(monkeypatch):
    fake = Node()
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(agent, "set_status", fake.statuses.append)
    return fake


@pytest.fixture
def remove(node, monkeypatch, capsys):
    def run():
        """Return (exit code, stdout, stderr)."""
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"id": ID})))
        code = 0
        try:
            runpy.run_path(STEP, run_name="__main__")
        except SystemExit as stop:
            code = stop.code
        out = capsys.readouterr()
        return code, out.out, out.err

    return run


def refusal(error):
    return [{"field": "id", "parameter": "id", "value": ID, "error": error}]


def test_removed(node, remove):
    assert remove() == (0, "", "")
    args, kwargs = node.calls["exec"]
    assert args[:4] == ["podman", "exec", "-i", "privatebin-app"]
    assert ID not in " ".join(args)
    assert kwargs["input"] == f"{ID}\n"
    assert kwargs["timeout"] == 60
    assert "ps" not in node.calls


def test_not_found(node, remove):
    node.exec = (6, "", "")
    code, out, err = remove()
    assert (code, json.loads(out), err) == (2, refusal("document_not_found"), "")
    assert node.statuses == ["validation-failed"]
    assert "ps" not in node.calls


@pytest.mark.parametrize("exit_code", [125, 255])
def test_not_running(node, remove, exit_code):
    node.exec = (exit_code, "", "Error: no such container")
    node.ps = (0, "", "")
    code, out, err = remove()
    assert (code, json.loads(out), err) == (2, refusal("privatebin_not_running"), "")
    assert node.statuses == ["validation-failed"]


@pytest.mark.parametrize("answer, ps", [
    ((255, "", ""), (0, "privatebin-app\n", "")),
    ((5, "", ""), (0, "privatebin-app\n", "")),
    ((7, ID, f"error on {ID}"), (0, "privatebin-app\n", "")),
    (subprocess.TimeoutExpired("podman", 60), (0, "", "")),
    (FileNotFoundError(), (0, "", "")),
    ((125, "", ""), (125, "", "Error")),
])
def test_failure(node, remove, answer, ps):
    node.exec = answer
    node.ps = ps
    code, out, err = remove()
    assert (code, out) == (1, "")
    assert err.startswith("<3>")
    assert ID not in err
    assert node.statuses == []
