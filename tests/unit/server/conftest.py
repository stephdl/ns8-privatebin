#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import collections
import http.client
import http.server
import pathlib
import socket
import sys
import threading
import time
import types

import ldap3
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "auth-app"))

import server  # noqa: E402

SECRET = b"test-secret"
# Taken before the guard below replaces it: the fake directory needs the real class
REAL_CONNECTION = ldap3.Connection
LOCAL = "127.0.0.1"
BASE = "dc=example,dc=org"
SERVICE_DN = "cn=svc," + BASE
SERVICE_PASSWORD = "svc-password"


def address_host(address):
    return address[0] if isinstance(address, tuple) else address


@pytest.fixture(autouse=True)
def no_real_connection(monkeypatch):
    """A test never talks to a real directory or network."""
    def not_faked(*args, **kwargs):
        pytest.fail(f"connection not faked by this test: {args}")

    def local_only(real, target):
        def guarded(*args, **kwargs):
            if address_host(target(args)) != LOCAL:
                pytest.fail(f"network access not allowed in a test: {args[1:]}")
            return real(*args, **kwargs)
        return guarded

    monkeypatch.setattr(ldap3, "Connection", not_faked)
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, local_only(getattr(socket.socket, name), lambda a: a[1]))
    # The destination is the last argument, with or without flags
    monkeypatch.setattr(socket.socket, "sendto", local_only(socket.socket.sendto, lambda a: a[-1]))
    monkeypatch.setattr(socket, "getaddrinfo", local_only(socket.getaddrinfo, lambda a: a[0]))


@pytest.fixture
def srv(monkeypatch):
    """server.py with a session secret, no failures and no cached account answer."""
    # The settings are read from the environment at import, so patch the module globals
    monkeypatch.setattr(server, "SESSION_SECRET", SECRET)
    monkeypatch.setattr(server, "failures", {})
    monkeypatch.setattr(server, "checks", {})
    return server


@pytest.fixture
def clock(srv, monkeypatch):
    """A fake time for server.py. Set clock.now to move it; nothing sleeps."""
    fake = types.SimpleNamespace(now=1_700_000_000)
    # Replace the name in server.py only, so pytest keeps the real time
    monkeypatch.setattr(srv, "time", types.SimpleNamespace(time=lambda: fake.now, monotonic=time.monotonic))
    return fake


class Directory:
    """A small fake directory on the mock connection of ldap3, so the real filters of server.py run."""

    def __init__(self, schema):
        self.schema = schema
        self.server = ldap3.Server("ldap.test", get_info=ldap3.NONE)
        self.users = {}
        # Every (user, password) the server code opened a connection with
        self.calls = []
        self.down = False
        # Set to a number of connections after which the directory stops answering
        self.down_after = None
        self.setup = self.connect(SERVICE_DN, SERVICE_PASSWORD)
        self.setup.strategy.add_entry(SERVICE_DN, {"userPassword": SERVICE_PASSWORD, "objectClass": ["top"]})
        self.setup.bind()

    def connect(self, user, password):
        return REAL_CONNECTION(self.server, user=user, password=password,
                               client_strategy=ldap3.MOCK_SYNC, raise_exceptions=True)

    def factory(self, user=None, password=None):
        """Stands for ldap_connection: the mock does not bind on its own, so bind here."""
        self.calls.append((user, password))
        if self.down or (self.down_after is not None and len(self.calls) > self.down_after):
            raise ldap3.core.exceptions.LDAPSocketOpenError("directory is down")
        conn = self.connect(user, password)
        conn.bind()
        return conn

    def add_user(self, uid, password, display_name=None, cn=None, locked=False, flags=None):
        """Return the DN. `flags` replaces userAccountControl on ad."""
        if self.schema == "ad":
            dn = f"CN={display_name or uid},OU=People,{BASE}"
            attributes = {
                "objectClass": ["top", "person", "organizationalPerson", "user"], "objectCategory": "person",
                "sAMAccountName": uid, "userAccountControl": flags if flags is not None else (514 if locked else 512),
            }
        else:
            dn = f"uid={uid},ou=people,{BASE}"
            attributes = {"objectClass": ["top", "posixAccount", "inetOrgPerson"], "uid": uid, "cn": cn or uid}
            if locked:
                attributes["pwdAccountLockedTime"] = "20260101000000Z"
        if display_name:
            attributes["displayName"] = display_name
        attributes["userPassword"] = password
        self.setup.strategy.add_entry(dn, attributes)
        self.users[uid] = dn
        return dn

    def lock(self, uid):
        if self.schema == "ad":
            self.setup.modify(self.users[uid], {"userAccountControl": [(ldap3.MODIFY_REPLACE, [514])]})
        else:
            self.setup.modify(self.users[uid], {
                "pwdAccountLockedTime": [(ldap3.MODIFY_REPLACE, ["20260101000000Z"])]})

    def unlock(self, uid):
        if self.schema == "ad":
            self.setup.modify(self.users[uid], {"userAccountControl": [(ldap3.MODIFY_REPLACE, [512])]})
        else:
            self.setup.modify(self.users[uid], {"pwdAccountLockedTime": [(ldap3.MODIFY_DELETE, [])]})

    def delete_user(self, uid):
        self.setup.strategy.remove_entry(self.users.pop(uid))


@pytest.fixture(params=["rfc2307", "ad"])
def schema(request):
    return request.param


@pytest.fixture
def directory(srv, schema, monkeypatch):
    """The module settings for a directory of this schema, and the empty directory behind them."""
    monkeypatch.setattr(srv, "LDAP_SCHEMA", schema)
    monkeypatch.setattr(srv, "LDAP_HOST", "ldap.test")
    monkeypatch.setattr(srv, "LDAP_PORT", 389)
    monkeypatch.setattr(srv, "LDAP_BASE", BASE)
    monkeypatch.setattr(srv, "LDAP_BIND_DN", SERVICE_DN)
    monkeypatch.setattr(srv, "LDAP_BIND_PASSWORD", SERVICE_PASSWORD)
    monkeypatch.setattr(srv, "LDAP_HIDDEN_USERS", set())
    fake = Directory(schema)
    monkeypatch.setattr(srv, "ldap_connection", fake.factory)
    return fake


Response = collections.namedtuple("Response", "status headers body")


class Web:
    """A client for the test server."""

    def __init__(self, port):
        self.port = port

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(LOCAL, self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return Response(response.status, response.headers, response.read())
        finally:
            conn.close()

    def raw(self, data):
        """Send these bytes as they are. Return everything answered and whether the server closed the connection."""
        answered = []
        with socket.create_connection((LOCAL, self.port), timeout=3) as sock:
            sock.sendall(data)
            try:
                while True:
                    chunk = sock.recv(65536)
                    if not chunk:
                        return b"".join(answered), True
                    answered.append(chunk)
            except ConnectionResetError:
                return b"".join(answered), True
            except TimeoutError:
                return b"".join(answered), False


@pytest.fixture
def web(srv, clock):
    """The real request handler on a local port, stopped at the end of the test."""
    httpd = http.server.ThreadingHTTPServer((LOCAL, 0), srv.Handler)
    # The default poll of half a second would slow the stop of every test
    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    yield Web(httpd.server_address[1])
    httpd.shutdown()
    httpd.server_close()
    thread.join()
