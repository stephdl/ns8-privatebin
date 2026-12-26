#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""The search-documents step, run whole with its commands faked."""

import io
import json
import runpy
import subprocess
import sys

import pytest

import privatebin_documents
from conftest import ROOT

STEP = str(ROOT / "imageroot/actions/search-documents/20read")
MOUNTPOINT = "/home/privatebin1/.local/share/containers/storage/volumes/privatebin-data/_data"
DEVICE = "/mnt/disk1/privatebin1/privatebin-data/_data"
ID = "6b178026c4d501e2"
ROW = {"id": ID, "created": 1798288072, "expires": None, "bytes": 1250, "readable": True}


def volume(options=None):
    return {"Name": "privatebin-data", "Mountpoint": MOUNTPOINT, "Options": options}


class Node:
    """Answers each command: (exit code, stdout, stderr), or an exception to raise."""

    def __init__(self):
        self.ls = (0, json.dumps([volume()]), "")
        self.walk = (0, json.dumps({"documents": [ROW], "total": 1}), "")
        self.ps = (0, "privatebin-app\n", "")
        self.calls = {}

    def run(self, args, **kwargs):
        name = {"volume": "ls", "unshare": "walk", "ps": "ps"}[args[1]]
        assert args[0] == "podman"
        self.calls[name] = (args, kwargs)
        answer = getattr(self, name)
        if isinstance(answer, Exception):
            raise answer
        return subprocess.CompletedProcess(args, *answer)


@pytest.fixture
def node(monkeypatch):
    fake = Node()
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


@pytest.fixture
def search(node, monkeypatch, capsys):
    def run(data=None):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data or {})))
        runpy.run_path(STEP, run_name="__main__")
        return json.loads(capsys.readouterr().out)

    return run


def test_list(node, search):
    assert search() == {"documents": [ROW], "total": 1, "running": True}
    args, kwargs = node.calls["walk"]
    assert args == ["podman", "unshare", "timeout", "-k", "5", "60",
                    sys.executable, privatebin_documents.__file__, MOUNTPOINT]
    assert kwargs["timeout"] == 70


@pytest.mark.parametrize("stdout", ["", "privatebin-app-old\n"])
def test_not_running(node, search, stdout):
    node.ps = (0, stdout, "")
    assert search()["running"] is False


def test_container_name_is_exact(node, search):
    search()
    args = node.calls["ps"][0]
    assert "name=^privatebin-app$" in args
    assert "status=running" in args


def test_id_goes_by_stdin(node, search):
    search({"id": ID})
    args, kwargs = node.calls["walk"]
    assert ID not in " ".join(args)
    assert json.loads(kwargs["input"]) == {"id": ID}


def test_additional_disk(node, search):
    node.ls = (0, json.dumps([volume({"device": DEVICE})]), "")
    search()
    assert node.calls["walk"][0][-1] == DEVICE


def test_missing_volume(node, search):
    node.ls = (0, "[]", "")
    node.ps = (0, "", "")
    assert search() == {"documents": [], "total": 0, "running": False}
    assert "walk" not in node.calls


@pytest.mark.parametrize("command, answer", [
    ("ls", (125, "", "Error")),
    ("walk", (1, "", "")),
    ("walk", (3, "", "")),
    ("walk", (124, "", "")),
    ("walk", (125, "", "")),
    ("walk", subprocess.TimeoutExpired("podman", 70)),
    ("walk", FileNotFoundError()),
    ("walk", (0, "not json", "")),
    ("walk", (0, "{}", "")),
    ("ps", (125, "", "Error")),
    ("ps", subprocess.TimeoutExpired("podman", 30)),
])
def test_failure(node, search, capsys, command, answer):
    setattr(node, command, answer)
    with pytest.raises(SystemExit) as stop:
        search({"id": ID})
    assert stop.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("<3>")
    assert ID not in out.err
    assert MOUNTPOINT not in out.err


def test_stderr_of_the_walk_is_not_logged(node, search, capsys):
    node.walk = (1, "", f"Traceback: {MOUNTPOINT}/6b/17/{ID}.php\n")
    with pytest.raises(SystemExit):
        search()
    assert capsys.readouterr().err == "<3>document walk: exit 1\n"
