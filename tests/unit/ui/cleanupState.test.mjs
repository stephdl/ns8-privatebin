//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import { test } from "node:test";
import assert from "node:assert/strict";
import { cleanupState } from "../../../ui/src/cleanupState.js";

const NOW = 1798243928000;
const ran = (secondsAgo) => ({
  scheduled: true,
  failed: false,
  last_run: NOW / 1000 - secondsAgo,
});

test("no cleanup data gives unknown", () => {
  assert.deepEqual(cleanupState(null, NOW), { state: "unknown" });
  assert.deepEqual(cleanupState(undefined, NOW), { state: "unknown" });
});

test("a stopped timer wins over a failure and a missing run", () => {
  const stopped = { scheduled: false, failed: false, last_run: 1 };
  assert.deepEqual(cleanupState(stopped, NOW), { state: "stopped" });
  assert.deepEqual(cleanupState({ ...stopped, failed: true }, NOW), {
    state: "stopped",
  });
  assert.deepEqual(cleanupState({ ...stopped, last_run: 0 }, NOW), {
    state: "stopped",
  });
});

test("a failure wins over a missing run", () => {
  const failed = { scheduled: true, failed: true, last_run: 1 };
  assert.deepEqual(cleanupState(failed, NOW), { state: "failed" });
  assert.deepEqual(cleanupState({ ...failed, last_run: 0 }, NOW), {
    state: "failed",
  });
});

test("no run yet gives never", () => {
  const never = { scheduled: true, failed: false, last_run: 0 };
  assert.deepEqual(cleanupState(never, NOW), { state: "never" });
});

test("the age is in whole hours, rounded down", () => {
  const cases = [
    [0, 0],
    [59 * 60, 0],
    [60 * 60, 1],
    [119 * 60, 1],
    [120 * 60, 2],
    [30 * 3600, 30],
  ];
  for (const [secondsAgo, hours] of cases) {
    assert.deepEqual(cleanupState(ran(secondsAgo), NOW), {
      state: "ago",
      hours,
    });
  }
});

test("a run in the future counts as just now", () => {
  assert.deepEqual(cleanupState(ran(-600), NOW), { state: "ago", hours: 0 });
});
