#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import ldap3
import pytest

NOW = 1_700_000_000
SERVICE = ("cn=svc,dc=example,dc=org", "svc-password")


@pytest.fixture
def alice(srv, directory, clock):
    directory.add_user("alice", "alice-pw", display_name="Alice A")
    # A login marks the account as just checked
    srv.mark_checked("alice")
    return directory


def test_young_answer_is_kept(srv, clock, alice):
    clock.now = NOW + 3599
    assert srv.account_valid("alice") is True
    assert alice.calls == []


def test_one_hour_old_answer_is_asked_again(srv, clock, alice):
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True
    assert alice.calls == [SERVICE]
    # The new answer is kept for another hour
    clock.now = NOW + 3600 + 3599
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 1
    clock.now = NOW + 7200
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 2


def test_locked_account_stays_in_during_the_first_hour(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3599
    assert srv.account_valid("alice") is True
    assert alice.calls == []


def test_locked_account_loses_access_after_one_hour(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False


def test_removed_account_loses_access_after_one_hour(srv, clock, alice):
    alice.delete_user("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False


def test_hidden_account_loses_access_after_one_hour(srv, clock, alice, monkeypatch):
    monkeypatch.setattr(srv, "LDAP_HIDDEN_USERS", {"alice"})
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False


def test_refused_account_stays_refused(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False
    assert len(alice.calls) == 1
    # No new question during the next hour, and the answer does not flip back
    clock.now = NOW + 3600 + 3599
    assert srv.account_valid("alice") is False
    assert len(alice.calls) == 1
    clock.now = NOW + 7200
    assert srv.account_valid("alice") is False
    assert len(alice.calls) == 2


def test_account_is_valid_again_when_the_directory_says_so(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False
    alice.unlock("alice")
    clock.now = NOW + 7200
    assert srv.account_valid("alice") is True


def test_a_login_makes_a_refused_account_valid(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False
    clock.now = NOW + 3700
    srv.mark_checked("alice")
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 1


def test_accounts_are_checked_one_by_one(srv, clock, alice):
    alice.add_user("bob", "bob-pw")
    srv.mark_checked("bob")
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False
    assert srv.account_valid("bob") is True


def test_unknown_account_is_asked_at_once(srv, clock, directory):
    directory.add_user("alice", "alice-pw")
    assert srv.account_valid("alice") is True
    assert len(directory.calls) == 1
    assert srv.account_valid("ghost") is False
    assert len(directory.calls) == 2


def test_directory_down_keeps_a_valid_answer(srv, clock, alice):
    alice.down = True
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 1


def test_directory_down_keeps_a_refused_answer(srv, clock, alice):
    alice.lock("alice")
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is False
    alice.down = True
    clock.now = NOW + 7200
    assert srv.account_valid("alice") is False
    assert len(alice.calls) == 2


def test_directory_down_is_asked_again_after_one_minute(srv, clock, alice):
    alice.down = True
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True
    clock.now = NOW + 3600 + 59
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 1
    clock.now = NOW + 3600 + 60
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 2
    # Still down: a new wait of one minute, not one hour
    clock.now = NOW + 3600 + 119
    srv.account_valid("alice")
    assert len(alice.calls) == 2
    clock.now = NOW + 3600 + 120
    srv.account_valid("alice")
    assert len(alice.calls) == 3


def test_directory_back_after_the_wait_gives_the_new_answer(srv, clock, alice):
    alice.lock("alice")
    alice.down = True
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True
    alice.down = False
    clock.now = NOW + 3600 + 60
    assert srv.account_valid("alice") is False


def test_service_password_refused_keeps_the_answer(srv, clock, alice, monkeypatch):
    # A bind error is an LDAPException too, and it is not a lost account
    real = alice.factory

    def refused(user=None, password=None):
        if (user, password) == SERVICE:
            raise ldap3.core.exceptions.LDAPBindError("invalid credentials")
        return real(user, password)

    monkeypatch.setattr(srv, "ldap_connection", refused)
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True


def test_search_that_fails_keeps_the_answer(srv, clock, alice, monkeypatch):
    # The directory answers the bind, then breaks at the search
    real = alice.factory

    def breaking(user=None, password=None):
        conn = real(user, password)

        def search(*args, **kwargs):
            raise ldap3.core.exceptions.LDAPSocketReceiveError("connection lost")

        conn.search = search
        return conn

    monkeypatch.setattr(srv, "ldap_connection", breaking)
    clock.now = NOW + 3600
    assert srv.account_valid("alice") is True
    clock.now = NOW + 3600 + 59
    assert srv.account_valid("alice") is True
    clock.now = NOW + 3600 + 60
    assert srv.account_valid("alice") is True
    assert len(alice.calls) == 2


def test_directory_down_after_a_restart_keeps_the_session(srv, clock, directory):
    # Nothing is cached after a restart of the container: the first answer is "valid"
    directory.add_user("alice", "alice-pw")
    directory.down = True
    assert srv.account_valid("alice") is True
    assert len(directory.calls) == 1
    clock.now += 59
    assert srv.account_valid("alice") is True
    assert len(directory.calls) == 1
    clock.now += 1
    assert srv.account_valid("alice") is True
    assert len(directory.calls) == 2
    # The directory is back: the real answer replaces the assumed one
    directory.down = False
    directory.lock("alice")
    clock.now += 60
    assert srv.account_valid("alice") is False


def test_mark_checked_stores_now_and_valid(srv, clock):
    clock.now = NOW + 5
    srv.mark_checked("alice")
    assert srv.checks == {"alice": (NOW + 5, True)}


def test_connection_options(srv, monkeypatch):
    """The real factory. The fake ones above bind by themselves, so each option is pinned here."""
    seen = {}

    def server(host, **kwargs):
        seen["server"] = (host, kwargs)
        return "the-server"

    def connection(*args, **kwargs):
        seen["connection"] = (args, kwargs)
        return "the-connection"

    monkeypatch.setattr(srv, "LDAP_HOST", "ldap.test")
    monkeypatch.setattr(srv, "LDAP_PORT", 636)
    monkeypatch.setattr(ldap3, "Server", server)
    monkeypatch.setattr(ldap3, "Connection", connection)
    assert srv.ldap_connection("cn=u,dc=x", "pw") == "the-connection"
    host, server_options = seen["server"]
    args, options = seen["connection"]
    # Other options, like get_info or auto_referrals, may come later: check these one by one
    assert host == "ldap.test"
    assert server_options["port"] == 636
    assert server_options["connect_timeout"] == 5
    assert args[0] == "the-server"
    assert options["user"] == "cn=u,dc=x"
    assert options["password"] == "pw"
    assert options["auto_bind"] is True
    assert options["raise_exceptions"] is True
    assert options["receive_timeout"] == 10
    assert options["read_only"] is True
