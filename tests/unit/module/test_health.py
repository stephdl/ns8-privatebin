#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""The get-health step, run whole with its commands faked."""

import json
import runpy
import subprocess

import pytest

from conftest import ROOT

STEP = str(ROOT / "imageroot/actions/get-health/20read")
MOUNTPOINT = "/home/privatebin1/.local/share/containers/storage/volumes/privatebin-data/_data"
DEVICE = "/mnt/disk1/privatebin1/privatebin-data/_data"
DOCUMENT = "f468483c313401e8"

# Output of "systemctl show" with TZ=UTC, taken from systemd 252 and 257
SERVICE_IDLE = "\nId=privatebin-purge.service\nActiveState=inactive\n"
SERVICE_FAILED = "\nId=privatebin-purge.service\nActiveState=failed\n"


def timer(state="active", last="Sat 2026-12-26 16:51:43 UTC"):
    return f"LastTriggerUSec={last}\nId=privatebin-purge.timer\nActiveState={state}\n"


def volume(name="privatebin-data", options=None, mountpoint=MOUNTPOINT):
    return {"Name": name, "Driver": "local", "Mountpoint": mountpoint, "Options": options}


class Node:
    """Answers each command: (exit code, stdout, stderr), or an exception to raise."""

    def __init__(self):
        self.ls = (0, json.dumps([volume()]), "")
        self.du = (0, f"163860480\t{MOUNTPOINT}\n", "")
        self.show = (0, timer() + SERVICE_IDLE, "")
        self.calls = {}

    def run(self, args, **kwargs):
        if args[:3] == ["podman", "volume", "ls"]:
            name = "ls"
        elif args[:3] == ["podman", "unshare", "timeout"]:
            name = "du"
        else:
            assert args[:3] == ["systemctl", "--user", "show"]
            name = "show"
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
def health(node, capsys):
    def run():
        runpy.run_path(STEP, run_name="__main__")
        out = capsys.readouterr()
        run.log = out.err
        return json.loads(out.out)

    return run


HEALTHY = {"scheduled": True, "last_run": 1798303903, "failed": False}


def test_default_disk(node, health):
    assert health() == {"used_bytes": 163860480, "cleanup": HEALTHY}
    assert node.calls["du"][0][-1] == MOUNTPOINT
    assert health.log == ""


def test_additional_disk(node, health):
    node.ls = (0, json.dumps([volume(options={"device": DEVICE, "type": "bind"}, mountpoint="/empty")]), "")
    assert health()["used_bytes"] == 163860480
    assert node.calls["du"][0][-1] == DEVICE


@pytest.mark.parametrize("volumes", [[], [volume(name="privatebin-data-old")]])
def test_missing_volume(node, health, volumes):
    node.ls = (0, json.dumps(volumes), "")
    assert health()["used_bytes"] == 0
    assert "du" not in node.calls


@pytest.mark.parametrize("answer", [
    (125, "", "Error: something"),
    subprocess.TimeoutExpired("podman", 30),
    FileNotFoundError(),
    (0, "not json", ""),
    (0, '[{"Name": "privatebin-data"}]', ""),
])
def test_volume_not_readable(node, health, answer):
    node.ls = answer
    assert health() == {"used_bytes": None, "cleanup": HEALTHY}
    assert "podman volume ls: " in health.log
    assert "du" not in node.calls


def test_du_limit_is_inside_unshare(node, health):
    health()
    args, kwargs = node.calls["du"]
    assert args[:6] == ["podman", "unshare", "timeout", "-k", "5", "30"]
    assert kwargs["timeout"] == 40
    assert kwargs["env"]["LC_ALL"] == "C"


@pytest.mark.parametrize("answer", [
    (124, "", ""),
    subprocess.TimeoutExpired("podman", 40),
    (125, "", "Error: cannot set up namespace"),
    (1, f"4096\t{MOUNTPOINT}\n", f"du: cannot read directory '{MOUNTPOINT}/data': Input/output error\n"),
    (1, "", f"du: cannot access '{DEVICE}': No such file or directory\n"),
    (1, f"4096\t{MOUNTPOINT}\n", ""),
])
def test_size_not_readable(node, health, answer):
    node.du = answer
    assert health() == {"used_bytes": None, "cleanup": HEALTHY}
    assert "du: " in health.log


def test_file_deleted_during_the_walk(node, health):
    node.du = (1, f"8192\t{MOUNTPOINT}\n",
               f"du: cannot access '{MOUNTPOINT}/data/f4/68/{DOCUMENT}.php': No such file or directory\n")
    assert health()["used_bytes"] == 8192


def test_no_document_id_in_output_or_log(node, health):
    node.du = (1, f"8192\t{MOUNTPOINT}\n", f"du: cannot read '{DOCUMENT}.php': Permission denied\n")
    result = health()
    assert DOCUMENT not in json.dumps(result)
    assert DOCUMENT not in health.log
    assert MOUNTPOINT not in health.log


@pytest.mark.parametrize("stdout, expected", [
    (timer(last="") + SERVICE_IDLE, {"scheduled": True, "last_run": 0, "failed": False}),
    (timer(state="inactive") + SERVICE_IDLE, {"scheduled": False, "last_run": 1798303903, "failed": False}),
    (timer(last="n/a") + SERVICE_IDLE, {"scheduled": True, "last_run": 0, "failed": False}),
    (timer(last="0") + SERVICE_IDLE, {"scheduled": True, "last_run": 0, "failed": False}),
    (timer() + SERVICE_FAILED, {"scheduled": True, "last_run": 1798303903, "failed": True}),
    (timer(last="yesterday") + SERVICE_IDLE, None),
    (timer(), None),
    ("", None),
])
def test_cleanup(node, health, stdout, expected):
    node.show = (0, stdout, "")
    assert health() == {"used_bytes": 163860480, "cleanup": expected}


def test_skipped_run_is_not_a_failure(node, health):
    # A run refused by ExecCondition leaves the service inactive
    node.show = (0, timer() + SERVICE_IDLE, "")
    assert health()["cleanup"]["failed"] is False


@pytest.mark.parametrize("answer", [(1, "", "Failed to connect to bus"), subprocess.TimeoutExpired("systemctl", 30)])
def test_systemd_does_not_answer(node, health, answer):
    node.show = answer
    assert health() == {"used_bytes": 163860480, "cleanup": None}
    assert "systemctl show: " in health.log


def test_dates_are_asked_in_utc(node, health):
    health()
    assert node.calls["show"][1]["env"]["TZ"] == "UTC"
