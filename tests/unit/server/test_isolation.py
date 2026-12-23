#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the server catches every LDAP error."""

import socket

import pytest


def test_ldap_connection_not_faked(srv):
    with pytest.raises(pytest.fail.Exception, match="connection not faked"):
        srv.ldap_connection("cn=u", "pw")


def test_network_other_than_local_not_allowed():
    with pytest.raises(pytest.fail.Exception, match="network access not allowed"):
        socket.getaddrinfo("ldap.example.org", 389)
    with pytest.raises(pytest.fail.Exception, match="network access not allowed"):
        with socket.socket() as sock:
            sock.connect(("192.0.2.1", 389))
