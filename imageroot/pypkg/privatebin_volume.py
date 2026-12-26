#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Where the documents are on the node."""

import json
import subprocess

VOLUME = "privatebin-data"


class VolumeError(Exception):
    """Podman could not tell. The message holds no path, so it can be logged."""


def volume_path():
    """Return the folder of the data volume, or None when the volume does not exist yet."""
    # Not "volume inspect": it ends with 125 both for a missing volume and for a podman error
    command = ["podman", "volume", "ls", "--filter", f"name={VOLUME}", "--format", "json"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=30)
    except subprocess.TimeoutExpired:
        raise VolumeError("podman volume ls: timeout") from None
    except OSError:
        raise VolumeError("podman volume ls: cannot run") from None
    if result.returncode != 0:
        raise VolumeError(f"podman volume ls: exit {result.returncode}")
    try:
        for volume in json.loads(result.stdout):
            # The filter also keeps names that only contain ours
            if volume["Name"] == VOLUME:
                # On an additional disk the mount point is empty while PrivateBin is stopped
                return (volume.get("Options") or {}).get("device") or volume["Mountpoint"]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise VolumeError("podman volume ls: unreadable output") from None
    return None
