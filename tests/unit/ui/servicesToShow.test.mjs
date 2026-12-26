//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import { test } from "node:test";
import assert from "node:assert/strict";
import { servicesToShow } from "../../../ui/src/servicesToShow.js";

const HOST = "privatebin.example.org";

const running = { name: "privatebin-app", active: true, failed: false };
const stopped = { name: "privatebin-auth", active: false, failed: false };
const failed = { name: "privatebin-app", active: false, failed: true };
const idlePurge = { name: "privatebin-purge", active: false, failed: false };
const failedPurge = { name: "privatebin-purge", active: false, failed: true };

test("a failed service shows without host, without route and with both", () => {
  assert.deepEqual(servicesToShow([failed], "", false), [failed]);
  assert.deepEqual(servicesToShow([failed], HOST, false), [failed]);
  assert.deepEqual(servicesToShow([failed], HOST, true), [failed]);
});

test("a failed purge shows", () => {
  assert.deepEqual(servicesToShow([failedPurge], HOST, true), [failedPurge]);
});

test("a stopped service shows with a host and a route", () => {
  assert.deepEqual(servicesToShow([stopped], HOST, true), [stopped]);
});

test("a stopped service is hidden without a route, like on a clone", () => {
  assert.deepEqual(servicesToShow([stopped], HOST, false), []);
});

test("a stopped service is hidden without a host", () => {
  assert.deepEqual(servicesToShow([stopped], "", false), []);
  assert.deepEqual(servicesToShow([stopped], "", true), []);
});

test("an idle purge alone is not listed", () => {
  assert.deepEqual(servicesToShow([idlePurge], HOST, true), []);
});

test("running services are not listed", () => {
  assert.deepEqual(servicesToShow([running], HOST, true), []);
});

test("a missing or empty list gives an empty list", () => {
  assert.deepEqual(servicesToShow(undefined, HOST, true), []);
  assert.deepEqual(servicesToShow([], HOST, true), []);
});
