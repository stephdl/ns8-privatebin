#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""List the documents of the data volume. Run as a script inside "podman unshare".

Standard library only. A file name is a document ID, so no path ever goes to stderr.
"""

import json
import os
import re
import stat
import sys

LIMIT = 1000
# Also the limit for "adata", which comes from the visitor
READ_MAX = 65536
# Last second of the year 9999
EXPIRE_MAX = 253402300799
PROTECTION = b"<?php http_response_code(403); /*\n"
# Exit code when the volume folder itself is missing, as with a disk not mounted
ROOT_MISSING = 3


def scan(path, pattern, is_wanted):
    """Return (name, path, status) of the matching entries. Symbolic links are never followed."""
    found = []
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                if not re.fullmatch(pattern, entry.name):
                    continue
                try:
                    status = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if is_wanted(status.st_mode):
                    found.append((entry.name, entry.path, status))
    except (FileNotFoundError, NotADirectoryError):
        # Removed during the walk. Any other error fails: a short list would hide a disk problem
        return []
    return found


def walk(root, wanted=None):
    """Return (created, id, path, size) of every document, or only of the wanted ID."""
    first = re.escape(wanted[0:2]) if wanted else "[a-f0-9]{2}"
    second = re.escape(wanted[2:4]) if wanted else "[a-f0-9]{2}"
    for name1, path1, _ in scan(root, first, stat.S_ISDIR):
        for name2, path2, _ in scan(path1, second, stat.S_ISDIR):
            name = re.escape(wanted) if wanted else name1 + name2 + "[a-f0-9]{12}"
            for filename, path, status in scan(path2, name + r"\.php", stat.S_ISREG):
                yield int(status.st_mtime), filename[:16], path, status.st_size


def expiration(data):
    """Return (expires, readable) from the first bytes of a document file."""
    unreadable = (None, False)
    if not data.startswith(PROTECTION):
        return unreadable
    # A character cut at the limit is after the dates
    text = data[len(PROTECTION):].decode("utf-8", errors="replace")
    decoder = json.JSONDecoder()
    position = 0
    values = []
    try:
        # In place and never by a search: "adata" can hold any word
        for prefix in ('{"adata":', ',"meta":'):
            if not text.startswith(prefix, position):
                return unreadable
            value, position = decoder.raw_decode(text, position + len(prefix))
            values.append(value)
    except (ValueError, RecursionError):
        return unreadable
    meta = values[1]
    if not isinstance(meta, dict):
        return unreadable
    if "expire_date" not in meta:
        return None, True
    expires = meta["expire_date"]
    # Not isinstance: a boolean is an int
    if type(expires) is int and 1 <= expires <= EXPIRE_MAX:
        return expires, True
    return unreadable


def read_dates(path):
    """Return (expires, readable), or None when the document is gone."""
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as document:
            data = document.read(READ_MAX)
    except FileNotFoundError:
        return None
    except OSError:
        return None, False
    return expiration(data)


def comments_size(path):
    folder = path.removesuffix(".php") + ".discussion"
    # scandir would follow a link put in place of the folder
    if os.path.islink(folder):
        return 0
    return sum(status.st_size for _, _, status in scan(folder, r"(?s).*", stat.S_ISREG))


def list_documents(root, wanted=None):
    # Also with an ID: a missing disk must not look like an unknown document
    os.stat(root)
    found = sorted(walk(root, wanted), key=lambda item: (-item[0], item[1]))
    total = len(found)
    documents = []
    for created, identifier, path, size in found:
        if len(documents) == LIMIT:
            break
        dates = read_dates(path)
        if dates is None:
            total -= 1
            continue
        documents.append({
            "id": identifier,
            "created": created,
            "expires": dates[0],
            "bytes": size + comments_size(path),
            "readable": dates[1],
        })
    return {"documents": documents, "total": total}


def main():
    wanted = json.load(sys.stdin).get("id")
    root = sys.argv[1]
    try:
        result = list_documents(root, wanted)
    except OSError:
        # No traceback: it names files
        sys.exit(ROOT_MISSING if not os.path.isdir(root) else 1)
    json.dump(result, fp=sys.stdout)


if __name__ == "__main__":
    main()
