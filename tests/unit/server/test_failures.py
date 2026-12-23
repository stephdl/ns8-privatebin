#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

def fail(srv, ip, times):
    for _ in range(times):
        srv.record_failure(ip)


def test_nine_failures_do_not_block(srv, clock):
    fail(srv, "10.0.0.1", 9)
    assert srv.too_many_failures("10.0.0.1") is False


def test_ten_failures_block(srv, clock):
    fail(srv, "10.0.0.1", 10)
    assert srv.too_many_failures("10.0.0.1") is True


def test_unknown_address_is_not_blocked(srv, clock):
    assert srv.too_many_failures("10.0.0.1") is False


def test_window_end_unblocks(srv, clock):
    fail(srv, "10.0.0.1", 10)
    clock.now += 899
    assert srv.too_many_failures("10.0.0.1") is True
    clock.now += 1
    assert srv.too_many_failures("10.0.0.1") is False


def test_only_old_failures_leave_the_window(srv, clock):
    fail(srv, "10.0.0.1", 5)
    clock.now += 600
    fail(srv, "10.0.0.1", 5)
    assert srv.too_many_failures("10.0.0.1") is True
    # The first five are 900 seconds old, the last five 300
    clock.now += 300
    assert srv.too_many_failures("10.0.0.1") is False
    assert len(srv.failures["10.0.0.1"]) == 5


def test_one_address_does_not_block_another(srv, clock):
    fail(srv, "10.0.0.1", 10)
    fail(srv, "10.0.0.2", 3)
    assert srv.too_many_failures("10.0.0.1") is True
    assert srv.too_many_failures("10.0.0.2") is False
    assert srv.too_many_failures("10.0.0.3") is False


def test_clear_after_success(srv, clock):
    fail(srv, "10.0.0.1", 10)
    fail(srv, "10.0.0.2", 10)
    srv.clear_failures("10.0.0.1")
    assert srv.too_many_failures("10.0.0.1") is False
    assert srv.too_many_failures("10.0.0.2") is True


def test_clear_of_an_unknown_address(srv, clock):
    srv.clear_failures("10.0.0.9")
    assert srv.failures == {}


def test_old_addresses_are_removed(srv, clock):
    fail(srv, "10.0.0.1", 2)
    fail(srv, "10.0.0.2", 2)
    clock.now += 600
    fail(srv, "10.0.0.3", 1)
    clock.now += 300
    # The check of any address prunes all of them
    srv.too_many_failures("10.0.0.9")
    assert list(srv.failures) == ["10.0.0.3"]
