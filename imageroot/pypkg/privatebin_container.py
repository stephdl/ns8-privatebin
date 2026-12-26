#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""State of the PrivateBin container."""

import subprocess

CONTAINER = "privatebin-app"


class ContainerError(Exception):
    """Podman could not tell. The message holds no path, so it can be logged."""


def is_running():
    # Not "systemctl is-active": the unit stays active while the container is paused.
    # The name filter is a regular expression, so anchor it
    command = ["podman", "ps", "--filter", f"name=^{CONTAINER}$", "--filter", "status=running",
               "--format", "{{.Names}}"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=30)
    except subprocess.TimeoutExpired:
        raise ContainerError("podman ps: timeout") from None
    except OSError:
        raise ContainerError("podman ps: cannot run") from None
    if result.returncode != 0:
        raise ContainerError(f"podman ps: exit {result.returncode}")
    return CONTAINER in result.stdout.split()
