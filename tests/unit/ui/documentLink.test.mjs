//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import { test } from "node:test";
import assert from "node:assert/strict";
import { readDocumentLink } from "../../../ui/src/documentLink.js";

const ID = "6b178026c4d501e2";
const OTHER = "f468483c313401e8";
const KEY = "8Jqtg7ZkPz3yTnmQ9rWbXc2vHs4LdFaE5uNiGo1RtYpM";
const HOST = "https://privatebin.example.org/";

const isId = (text, id = ID) =>
  assert.deepEqual(readDocumentLink(text), { kind: "id", text: id }, text);

// Nothing of a key or of a delete token may stay in the field
const isNone = (text, left) =>
  assert.deepEqual(
    readDocumentLink(text),
    { kind: "none", text: left },
    text
  );

test("a link with its key gives the ID", () => {
  isId(`${HOST}?${ID}#${KEY}`);
  isId(`${HOST}%3F${ID}%23${KEY}`);
  isId(`${HOST}%3f${ID}%23${KEY}`);
  isId(`  ${HOST}?${ID}#-${KEY}  `);
});

test("a delete link gives the ID without the token", () => {
  const token = "a".repeat(64);
  isId(`${HOST}?pasteid=${ID}&deletetoken=${token}`);
  isId(`${HOST}?deletetoken=${token}&pasteid=${ID}`);
  isId(`${HOST}?pasteid%3D${ID}%26deletetoken%3D${token}`);
  isId(`${HOST}%3Fdeletetoken%3d${token}%26pasteid%3d${ID}`);
});

test("an ID alone is given in small letters", () => {
  isId(ID);
  isId(ID.toUpperCase());
  isId(`  ${ID}\n`);
});

test("what follows the ID in a link is left out", () => {
  isId(`${HOST}?${ID}&other=1`);
  isId(`${HOST}?${ID}=`);
  isId(`${HOST}?${ID} and some words`);
});

test("1 to 15 hexadecimal characters are a part of an ID", () => {
  for (const part of ["6", "F", ID.slice(0, 15), "ABCDEF012345678"]) {
    assert.deepEqual(readDocumentLink(part), { kind: "part", text: part });
  }
});

test("a longer text is not an ID", () => {
  isNone(`${ID}a`, `${ID}a`);
  isNone("b".repeat(64), "b".repeat(64));
});

test("the host name does not count", () => {
  isId(`https://${OTHER}/?${ID}#${KEY}`);
  isNone(`https://${OTHER}/`, `https://${OTHER}/`);
});

test("an ID inside a key or a token is never taken", () => {
  isNone(`${HOST}#${OTHER}`, HOST);
  isNone(`${HOST}?#?${OTHER}`, `${HOST}?`);
  isNone(`${HOST}?deletetoken=${OTHER}`, `${HOST}?`);
});

test("without an ID, no key and no token is left", () => {
  isNone(`${HOST}#${KEY}`, HOST);
  isNone(`#${KEY}`, "");
  isNone(`%23${KEY}`, "");
  isNone(`${HOST}?deletetoken=${"c".repeat(64)}`, `${HOST}?`);
});

test("an empty text is empty", () => {
  assert.deepEqual(readDocumentLink(""), { kind: "empty", text: "" });
  assert.deepEqual(readDocumentLink("   "), { kind: "empty", text: "   " });
});

test("a broken percent sign does not throw", () => {
  isNone("%", "%");
  isNone(`${HOST}?%E0%A4%A`, `${HOST}?%E0%A4%A`);
});
