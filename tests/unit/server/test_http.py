#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import pathlib

import pytest

STATIC = pathlib.Path(__file__).resolve().parents[3] / "auth-app" / "static"
CLEARED = "privatebin_session=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax"
JSON_TYPE = {"Content-Type": "application/json"}
WRONG = {"username": "alice", "password": "wrong"}
GOOD = {"username": "alice", "password": "alice-pw"}


def session_cookie(srv, remember=False):
    return srv.session_cookie("alice", "Alice A", remember).split(";")[0]


def get(web, path, cookie=None, headers=None):
    headers = dict(headers or {})
    if cookie:
        headers["Cookie"] = cookie
    return web.request("GET", path, headers=headers)


def check(web, method, uri, cookie=None):
    return get(web, "/_auth/check", cookie, {"X-Original-Method": method, "X-Original-URI": uri})


def login(web, body, headers=None):
    raw = body if isinstance(body, (str, bytes)) else json.dumps(body)
    return web.request("POST", "/_auth/api/login", body=raw, headers={**JSON_TYPE, **(headers or {})})


def raw_request(method, path, headers, body=b""):
    lines = [f"{method} {path} HTTP/1.1", "Host: privatebin"] + [f"{k}: {v}" for k, v in headers.items()]
    return ("\r\n".join(lines) + "\r\n\r\n").encode() + body


@pytest.fixture
def people(directory):
    directory.add_user("alice", "alice-pw", display_name="Alice A")
    return directory


def test_reading_a_link_needs_no_session(srv, web):
    assert check(web, "GET", "/?a1b2c3d4e5f6a7b8").status == 204
    assert check(web, "GET", "/js/privatebin.js?3.2.1").status == 204


def test_editor_without_a_session(srv, web):
    answer = check(web, "GET", "/")
    assert answer.status == 401
    assert answer.body == b""


def test_write_without_a_session(srv, web):
    assert check(web, "POST", "/").status == 401
    assert check(web, "DELETE", "/?pasteid=a1b2c3d4e5f6a7b8").status == 401


def test_check_without_the_original_headers_is_a_write(srv, web):
    # No method means no read: refuse
    assert get(web, "/_auth/check").status == 401


def test_editor_with_a_session(srv, web, people):
    assert check(web, "GET", "/", session_cookie(srv)).status == 204
    assert check(web, "POST", "/", session_cookie(srv)).status == 204


def test_check_of_a_locked_account(srv, web, directory):
    directory.add_user("alice", "alice-pw", locked=True)
    assert check(web, "GET", "/", session_cookie(srv)).status == 401


def test_session_of_a_changed_cookie(srv, web, people):
    cookie = session_cookie(srv)
    changed = cookie[:-1] + ("0" if cookie[-1] != "0" else "1")
    assert check(web, "GET", "/", changed).status == 401


def test_session_that_expired(srv, web, people, clock):
    cookie = session_cookie(srv)
    clock.now += 8 * 3600 + 1
    assert check(web, "GET", "/", cookie).status == 401


def test_good_login(srv, web, people):
    answer = login(web, GOOD)
    assert answer.status == 200
    assert json.loads(answer.body) == {"name": "alice", "display_name": "Alice A"}
    cookie = answer.headers["Set-Cookie"]
    assert cookie.startswith("privatebin_session=")
    assert "Max-Age" not in cookie
    value = cookie.split(";")[0].split("=", 1)[1]
    assert srv.read_session(value)["u"] == "alice"


def test_login_that_is_remembered(srv, web, people):
    answer = login(web, {**GOOD, "remember": True})
    assert "; Max-Age=604800; " in answer.headers["Set-Cookie"]


def test_only_true_is_remember(srv, web, people):
    answer = login(web, {**GOOD, "remember": "yes"})
    assert answer.status == 200
    assert "Max-Age" not in answer.headers["Set-Cookie"]


def test_cookie_of_a_login_opens_the_editor(srv, web, people):
    cookie = login(web, GOOD).headers["Set-Cookie"].split(";")[0]
    assert check(web, "GET", "/", cookie).status == 204


def test_good_login_forgets_the_failures(srv, web, people):
    for _ in range(5):
        srv.record_failure("127.0.0.1")
    login(web, GOOD)
    assert srv.failures == {}


@pytest.mark.parametrize("body", [
    "not json", "", "[]", '"text"', "null", '{"username": "alice"}', '{"password": "x"}',
    '{"username": 1, "password": "x"}', '{"username": "alice", "password": null}',
])
def test_bad_login_body(srv, web, people, body):
    answer = login(web, body)
    assert answer.status == 400
    assert json.loads(answer.body) == {"error": "bad_request"}
    # A malformed request is not a failed password
    assert srv.failures == {}
    assert people.calls == []


def test_wrong_password(srv, web, people):
    answer = login(web, WRONG)
    assert answer.status == 401
    assert json.loads(answer.body) == {"error": "invalid_credentials"}
    assert "Set-Cookie" not in answer.headers
    assert list(srv.failures) == ["127.0.0.1"]


def test_empty_password(srv, web, people):
    assert login(web, {"username": "alice", "password": ""}).status == 401
    assert people.calls == []


def test_unknown_user(srv, web, people):
    assert login(web, {"username": "nobody", "password": "x"}).status == 401


def test_locked_account(srv, web, directory):
    directory.add_user("alice", "alice-pw", locked=True)
    assert login(web, GOOD).status == 401


def test_hidden_account(srv, web, people, monkeypatch):
    monkeypatch.setattr(srv, "LDAP_HIDDEN_USERS", {"alice"})
    answer = login(web, GOOD)
    assert answer.status == 401
    assert "Set-Cookie" not in answer.headers


@pytest.mark.parametrize("content_type", [
    None, "text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "application/jsonp", "text/json",
])
def test_login_without_a_json_content_type(srv, web, people, content_type):
    headers = {"Content-Type": content_type} if content_type else {}
    answer = web.request("POST", "/_auth/api/login", body=json.dumps(GOOD), headers=headers)
    assert answer.status == 415
    assert json.loads(answer.body) == {"error": "json_required"}
    assert "Set-Cookie" not in answer.headers
    # Refused before any look at the password
    assert people.calls == []
    assert srv.failures == {}


@pytest.mark.parametrize("content_type", ["application/json; charset=utf-8", "Application/JSON", " application/json "])
def test_json_content_type_with_a_parameter_or_another_case(srv, web, people, content_type):
    answer = web.request("POST", "/_auth/api/login", body=json.dumps(GOOD), headers={"Content-Type": content_type})
    assert answer.status == 200


def test_the_eleventh_failure_is_refused(srv, web, people):
    for _ in range(10):
        assert login(web, WRONG).status == 401
    answer = login(web, WRONG)
    assert answer.status == 429
    assert answer.headers["Retry-After"] == "900"
    assert json.loads(answer.body) == {"error": "too_many_attempts"}


def test_blocked_address_is_refused_even_with_the_good_password(srv, web, people):
    for _ in range(10):
        login(web, WRONG)
    asked = len(people.calls)
    assert login(web, GOOD).status == 429
    # A body that is not valid gets the same answer, and no directory call
    assert login(web, "not json").status == 429
    assert len(people.calls) == asked


def test_block_is_for_one_address(srv, web, people):
    for _ in range(10):
        login(web, WRONG)
    assert login(web, WRONG, {"X-Real-Ip": "203.0.113.9"}).status == 401


def test_block_ends_with_the_window(srv, web, people, clock):
    for _ in range(10):
        login(web, WRONG)
    clock.now += 899
    assert login(web, WRONG).status == 429
    clock.now += 1
    assert login(web, GOOD).status == 200


def test_directory_down(srv, web, people):
    people.down = True
    answer = login(web, GOOD)
    assert answer.status == 503
    assert json.loads(answer.body) == {"error": "ldap_unavailable"}
    assert "Set-Cookie" not in answer.headers
    # Not the fault of the visitor: no failure is counted
    assert srv.failures == {}


def test_directory_lost_after_the_lookup(srv, web, people):
    people.down_after = 1
    answer = login(web, GOOD)
    assert answer.status == 503
    assert "Set-Cookie" not in answer.headers
    assert srv.failures == {}


def test_no_directory_host(srv, web, people, monkeypatch):
    monkeypatch.setattr(srv, "LDAP_HOST", "")
    answer = login(web, GOOD)
    assert answer.status == 503
    assert json.loads(answer.body) == {"error": "ldap_unavailable"}
    assert srv.failures == {}
    assert people.calls == []


def test_logout_clears_the_cookie(srv, web):
    answer = web.request("POST", "/_auth/api/logout")
    assert answer.status == 204
    assert answer.headers["Set-Cookie"] == CLEARED
    assert answer.body == b""


def test_logout_with_a_session(srv, web):
    answer = web.request("POST", "/_auth/api/logout", headers={"Cookie": session_cookie(srv)})
    assert answer.status == 204
    assert answer.headers["Set-Cookie"] == CLEARED


def test_unknown_post(srv, web):
    assert web.request("POST", "/_auth/api/other", body="{}").status == 404


def test_session_without_a_cookie(srv, web):
    answer = get(web, "/_auth/api/session")
    assert answer.status == 200
    assert json.loads(answer.body) == {"user": None}


def test_session_with_a_cookie(srv, web, people):
    answer = get(web, "/_auth/api/session", session_cookie(srv))
    assert json.loads(answer.body) == {"user": {"name": "alice", "display_name": "Alice A"}}


def test_session_of_a_locked_account(srv, web, directory):
    directory.add_user("alice", "alice-pw", locked=True)
    assert json.loads(get(web, "/_auth/api/session", session_cookie(srv)).body) == {"user": None}


def test_body_of_the_limit_is_read(srv, web, people):
    # Exactly 4096 bytes of valid JSON
    prefix = '{"username": "alice", "password": "wrong", "pad": "'
    body = prefix + "a" * (4096 - len(prefix) - 2) + '"}'
    assert len(body) == 4096
    assert login(web, body).status == 401


def test_body_too_long_closes_the_connection(srv, web):
    # The rest of a body that is not read would be taken for the next request
    smuggled = raw_request("GET", "/_auth/api/session", {})
    body = smuggled + b" " * (4097 - len(smuggled))
    answered, closed = web.raw(raw_request("POST", "/_auth/api/login", {**JSON_TYPE, "Content-Length": "4097"}, body))
    assert closed
    assert answered.count(b"HTTP/1.1 ") == 1
    assert answered.startswith(b"HTTP/1.1 400 ")


def test_get_with_a_body_too_long_closes_the_connection(srv, web):
    smuggled = raw_request("GET", "/_auth/api/session", {})
    body = smuggled + b" " * (4097 - len(smuggled))
    answered, closed = web.raw(raw_request("GET", "/_auth/api/session", {"Content-Length": "4097"}, body))
    assert closed
    assert answered.count(b"HTTP/1.1 ") == 1


@pytest.mark.parametrize("length", ["abc", "-1", "1.5"])
def test_bad_length_closes_the_connection(srv, web, length):
    answered, closed = web.raw(raw_request("POST", "/_auth/api/login", {**JSON_TYPE, "Content-Length": length}))
    assert closed
    assert answered.startswith(b"HTTP/1.1 400 ")


def test_chunked_body_closes_the_connection(srv, web):
    smuggled = raw_request("GET", "/_auth/api/session", {})
    chunked = f"{len(smuggled):x}\r\n".encode() + smuggled + b"\r\n0\r\n\r\n"
    headers = {**JSON_TYPE, "Transfer-Encoding": "chunked"}
    answered, closed = web.raw(raw_request("POST", "/_auth/api/login", headers, chunked))
    assert closed
    assert answered.count(b"HTTP/1.1 ") == 1
    assert answered.startswith(b"HTTP/1.1 400 ")


def test_a_good_request_keeps_the_connection(srv, web):
    twice = raw_request("GET", "/_auth/api/session", {}) + raw_request("GET", "/_auth/api/session", {"Connection": "close"})
    answered, closed = web.raw(twice)
    assert closed
    assert answered.count(b"HTTP/1.1 200 ") == 2


def failed_address(srv, web, headers):
    srv.failures.clear()
    # An empty password is refused before any directory call
    login(web, {"username": "alice", "password": ""}, headers)
    return list(srv.failures)


@pytest.mark.parametrize("headers, expected", [
    ({}, "127.0.0.1"),
    ({"X-Real-Ip": "203.0.113.7"}, "203.0.113.7"),
    ({"X-Real-Ip": "   "}, "127.0.0.1"),
    ({"X-Real-Ip": ""}, "127.0.0.1"),
])
def test_client_address(srv, web, people, headers, expected):
    assert failed_address(srv, web, headers) == [expected]


@pytest.mark.parametrize("path, content_type", [
    ("/_auth/static/app.js", "text/javascript; charset=utf-8"),
    ("/_auth/static/style.css", "text/css; charset=utf-8"),
    ("/_auth/i18n/en.json", "application/json; charset=utf-8"),
    ("/_auth/static/app.js?v=3", "text/javascript; charset=utf-8"),
])
def test_static_files(web, path, content_type):
    answer = get(web, path)
    assert answer.status == 200
    assert answer.headers["Content-Type"] == content_type
    folder = STATIC / "i18n" if "/i18n/" in path else STATIC
    assert answer.body == (folder / path.split("?")[0].rsplit("/", 1)[1]).read_bytes()


def test_login_page(web):
    answer = get(web, "/_auth/login")
    assert answer.status == 200
    assert answer.headers["Content-Type"] == "text/html; charset=utf-8"
    assert answer.body == (STATIC / "index.html").read_bytes()


def test_head_has_no_body(web):
    # Bytes after the headers would be read as the start of the next answer
    length = len((STATIC / "index.html").read_bytes())
    answered, closed = web.raw(raw_request("HEAD", "/_auth/login", {"Connection": "close"}))
    assert closed
    head, separator, rest = answered.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.1 200 ")
    assert f"Content-Length: {length}".encode() in head
    assert rest == b""


@pytest.mark.parametrize("path", [
    "/_auth/static/../server.py", "/_auth/static/%2e%2e/server.py", "/_auth/static/..%2fserver.py",
    "/_auth/i18n/../app.js", "/_auth/static/..", "/_auth/static/", "/_auth/static/a/b", "/_auth/static/.hidden",
    "/_auth/static/missing.js", "/_auth/static/app.js/", "/_auth/other/app.js", "/_auth/static/Containerfile",
    "/_auth/unknown", "/etc/passwd", "/",
])
def test_path_outside_the_folders_is_not_found(srv, web, path):
    answer = get(web, path)
    assert answer.status == 404
    assert json.loads(answer.body) == {"error": "not_found"}
