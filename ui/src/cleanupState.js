//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// No import here: the unit test loads this file with Node alone

// What the cleanup card says, from the cleanup part of get-health. "now" is in milliseconds.
export function cleanupState(cleanup, now) {
  if (!cleanup) {
    return { state: "unknown" };
  }
  if (!cleanup.scheduled) {
    return { state: "stopped" };
  }
  if (cleanup.failed) {
    return { state: "failed" };
  }
  if (!cleanup.last_run) {
    return { state: "never" };
  }
  // A browser clock behind the node would give a negative age
  const seconds = Math.max(0, now / 1000 - cleanup.last_run);
  return { state: "ago", hours: Math.floor(seconds / 3600) };
}
