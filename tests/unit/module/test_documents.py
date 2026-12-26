#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""The walk and the reading of the documents, on a real folder."""

import io
import json
import os
import runpy
import sys

import pytest

import privatebin_documents as documents

PROTECTION = b"<?php http_response_code(403); /*\n"
ID = "6b178026c4d501e2"
OTHER = "0a1b2c3d4e5f6071"
CREATED = 1798288072


def content(meta='{"salt":"x","expire_date":1798892872}', adata='[1,2]'):
    return PROTECTION + f'{{"adata":{adata},"meta":{meta},"v":2,"ct":"abc"}}'.encode()


def add(root, identifier=ID, data=None, created=CREATED, name=None, folder=None):
    folder = root / (folder or f"{identifier[0:2]}/{identifier[2:4]}")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (name or f"{identifier}.php")
    path.write_bytes(content() if data is None else data)
    os.utime(path, (created, created))
    return path


def comment(root, identifier, name, data):
    folder = root / identifier[0:2] / identifier[2:4] / f"{identifier}.discussion"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return folder


def ids(result):
    return [row["id"] for row in result["documents"]]


def test_one_document(tmp_path):
    path = add(tmp_path, created=CREATED + 0.9)
    assert documents.list_documents(str(tmp_path)) == {
        "documents": [{"id": ID, "created": CREATED, "expires": 1798892872,
                       "bytes": path.stat().st_size, "readable": True}],
        "total": 1,
    }


def test_newest_first_then_by_id(tmp_path):
    add(tmp_path, "cc00000000000000", created=CREATED)
    add(tmp_path, "bb00000000000000", created=CREATED + 10)
    add(tmp_path, "aa00000000000000", created=CREATED)
    result = documents.list_documents(str(tmp_path))
    assert ids(result) == ["bb00000000000000", "aa00000000000000", "cc00000000000000"]
    assert all(type(row["created"]) is int for row in result["documents"])


def test_limit(tmp_path):
    for number in range(1001):
        add(tmp_path, f"abcd{number:012x}", created=CREATED + number)
    result = documents.list_documents(str(tmp_path))
    assert len(result["documents"]) == 1000
    assert result["total"] == 1001
    assert f"abcd{0:012x}" not in ids(result)


def test_lookup(tmp_path):
    add(tmp_path, ID)
    add(tmp_path, OTHER)
    assert ids(documents.list_documents(str(tmp_path), ID)) == [ID]
    # Same folder as ID, then a folder that does not exist
    for unknown in ("6b17000000000000", "ffffffffffffffff"):
        assert documents.list_documents(str(tmp_path), unknown) == {"documents": [], "total": 0}


@pytest.mark.parametrize("name, folder", [
    ("salt.php", "."),
    ("traffic_limiter.php", "."),
    (".htaccess", "6b/17"),
    (f"{ID}.php", "aa/bb"),
    (f"{ID}.php", "6b"),
    (f"{ID[:15]}.php", "6b/17"),
    (f"{ID.upper()}.php", "6b/17"),
    (f"{ID}.php\n", "6b/17"),
    (f"{ID}.php", "6B/17"),
])
def test_only_documents(tmp_path, name, folder):
    add(tmp_path, name=name, folder=folder)
    assert documents.list_documents(str(tmp_path)) == {"documents": [], "total": 0}


def test_folder_named_like_a_document(tmp_path):
    (tmp_path / f"6b/17/{ID}.php").mkdir(parents=True)
    assert documents.list_documents(str(tmp_path))["total"] == 0


@pytest.mark.parametrize("link", [f"6b/17/{ID}.php", "6b", "6b/17"])
def test_symbolic_links_are_ignored(tmp_path, link):
    elsewhere = tmp_path / "elsewhere"
    add(elsewhere)
    root = tmp_path / "root"
    (root / link).parent.mkdir(parents=True, exist_ok=True)
    (root / link).symlink_to(elsewhere / link)
    for wanted in (None, ID):
        assert documents.list_documents(str(root), wanted) == {"documents": [], "total": 0}


def test_comments_count_in_bytes_only(tmp_path):
    path = add(tmp_path)
    folder = comment(tmp_path, ID, "one.php", b"12345")
    comment(tmp_path, ID, "two.php", b"123")
    (folder / "link.php").symlink_to(path)
    result = documents.list_documents(str(tmp_path))
    assert result["total"] == 1
    assert result["documents"][0]["bytes"] == path.stat().st_size + 8


def test_linked_comment_folder_counts_nothing(tmp_path):
    path = add(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "one.php").write_bytes(b"12345")
    (path.parent / f"{ID}.discussion").symlink_to(elsewhere)
    assert documents.list_documents(str(tmp_path))["documents"][0]["bytes"] == path.stat().st_size


def read(tmp_path, data):
    add(tmp_path, data=data)
    row = documents.list_documents(str(tmp_path))["documents"][0]
    return row["expires"], row["readable"]


@pytest.mark.parametrize("meta, expires", [
    ('{"salt":"x"}', None),
    ('{"expire_date":1}', 1),
    ('{"expire_date":1798892872}', 1798892872),
    ('{"expire_date":253402300799}', 253402300799),
    ('{"expire_date":5,"expire_date":7}', 7),
])
def test_readable(tmp_path, meta, expires):
    assert read(tmp_path, content(meta)) == (expires, True)


@pytest.mark.parametrize("adata", [
    '[{"expire_date":1},"' + "x" * 3000 + '"]',
    '["\\",\\"meta\\":{\\"expire_date\\":1}"]',
])
def test_extra_values_do_not_change_the_date(tmp_path, adata):
    assert read(tmp_path, content(adata=adata)) == (1798892872, True)


def test_long_content_after_the_dates(tmp_path):
    assert read(tmp_path, content() + b"x" * 100000) == (1798892872, True)


def test_character_cut_at_the_limit(tmp_path):
    data = content()[:-2]
    data += b"x" * (documents.READ_MAX - len(data) - 1) + "é".encode() + b'"}'
    assert read(tmp_path, data) == (1798892872, True)


@pytest.mark.parametrize("data", [
    b"",
    b'{"adata":[],"meta":{}}',
    PROTECTION + b"not json",
    PROTECTION + b'{"meta":{},"adata":[]}',
    PROTECTION + b'{"adata":[1,',
    content(meta="[]"),
    content(adata='["' + "x" * documents.READ_MAX + '"]'),
    content(adata="[" * 30000 + "]" * 30000),
    content(adata="9" * 60000),
    content('{"expire_date":true}'),
    content('{"expire_date":"1798892872"}'),
    content('{"expire_date":1.5}'),
    content('{"expire_date":NaN}'),
    content('{"expire_date":0}'),
    content('{"expire_date":-1}'),
    content('{"expire_date":253402300800}'),
    content('{"expire_date":null}'),
])
def test_not_readable(tmp_path, data):
    assert read(tmp_path, data) == (None, False)


def test_document_gone_after_the_walk(tmp_path, monkeypatch):
    for number in range(3):
        add(tmp_path, f"abcd{number:012x}", created=CREATED + number)
    monkeypatch.setattr(documents, "LIMIT", 2)
    real = documents.read_dates

    def read_dates(path):
        if path.endswith(f"{2:012x}.php"):
            os.unlink(path)
        return real(path)

    monkeypatch.setattr(documents, "read_dates", read_dates)
    result = documents.list_documents(str(tmp_path))
    assert ids(result) == [f"abcd{1:012x}", f"abcd{0:012x}"]
    assert result["total"] == 2


def test_file_with_a_read_error(tmp_path, monkeypatch):
    add(tmp_path)

    def broken(*args):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(os, "open", broken)
    row = documents.list_documents(str(tmp_path))["documents"][0]
    assert (row["id"], row["expires"], row["readable"]) == (ID, None, False)


@pytest.mark.parametrize("error, total", [(FileNotFoundError(), 1), (OSError(5, "Input/output error"), None)])
def test_folder_that_fails_during_the_walk(tmp_path, monkeypatch, error, total):
    add(tmp_path, ID)
    add(tmp_path, OTHER)
    real = os.scandir

    def scandir(path):
        if path.endswith("6b/17"):
            raise error
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)
    if total is None:
        with pytest.raises(OSError):
            documents.list_documents(str(tmp_path))
    else:
        assert documents.list_documents(str(tmp_path))["total"] == total


def script(monkeypatch, root, data):
    monkeypatch.setattr(sys, "argv", [documents.__file__, str(root)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
    runpy.run_path(documents.__file__, run_name="__main__")


@pytest.mark.parametrize("data, expected", [({}, 2), ({"id": ID}, 1)])
def test_script(tmp_path, monkeypatch, capsys, data, expected):
    add(tmp_path, ID)
    add(tmp_path, OTHER)
    script(monkeypatch, tmp_path, data)
    assert json.loads(capsys.readouterr().out)["total"] == expected


@pytest.mark.parametrize("data", [{}, {"id": ID}])
def test_missing_root(tmp_path, monkeypatch, capsys, data):
    with pytest.raises(SystemExit) as stop:
        script(monkeypatch, tmp_path / "gone", data)
    assert stop.value.code == 3
    assert capsys.readouterr() == ("", "")


def test_failure_prints_no_name(tmp_path, monkeypatch, capsys):
    add(tmp_path)

    def broken(path):
        raise PermissionError(13, "Permission denied", path)

    monkeypatch.setattr(os, "scandir", broken)
    with pytest.raises(SystemExit) as stop:
        script(monkeypatch, tmp_path, {"id": ID})
    assert stop.value.code == 1
    assert capsys.readouterr() == ("", "")
