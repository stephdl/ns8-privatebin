#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pytest

EDITOR = ["/", "/index.php"]


@pytest.mark.parametrize("path", EDITOR)
def test_editor_needs_a_login(srv, path):
    assert srv.needs_login("GET", path) is True
    assert srv.needs_login("HEAD", path) is True


def test_editor_with_an_empty_query_needs_a_login(srv):
    # "/?" has no id, so it is the editor and not a document
    assert srv.needs_login("GET", "/?") is True
    assert srv.needs_login("GET", "/index.php?") is True


@pytest.mark.parametrize("path", EDITOR)
def test_document_link_needs_no_login(srv, path):
    assert srv.needs_login("GET", path + "?a1b2c3d4e5f6a7b8#key") is False
    assert srv.needs_login("HEAD", path + "?a1b2c3d4e5f6a7b8") is False


@pytest.mark.parametrize("uri", [
    "/js/privatebin.js?3.2.1", "/css/bootstrap/bootstrap-3.4.1.css", "/img/favicon.ico", "/js/base64-2.6.4.js",
])
def test_assets_need_no_login(srv, uri):
    assert srv.needs_login("GET", uri) is False
    assert srv.needs_login("HEAD", uri) is False


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "post", ""])
@pytest.mark.parametrize("uri", ["/", "/index.php", "/?a1b2c3d4e5f6a7b8", "/js/privatebin.js", "/anything", ""])
def test_every_write_needs_a_login(srv, method, uri):
    assert srv.needs_login(method, uri) is True
