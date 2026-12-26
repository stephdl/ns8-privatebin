//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// No import here: the unit test loads this file with Node alone

// Runs once a day and is inactive the rest of the time, so idle is not a problem
const IDLE_WHEN_STOPPED = ["privatebin-purge"];

// Services the Status page lists. Without a host or a web route nobody can reach
// PrivateBin and Status already says so: only failed services are listed.
export function servicesToShow(services, host, isRouteConfigured) {
  return (services || []).filter((service) => {
    if (service.failed) {
      return true;
    }
    return (
      !!host &&
      isRouteConfigured &&
      !service.active &&
      !IDLE_WHEN_STOPPED.includes(service.name)
    );
  });
}
