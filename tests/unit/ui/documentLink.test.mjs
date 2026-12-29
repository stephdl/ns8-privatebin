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
  assert.deepEqual(readDocumentLink(text), { kind: "none", text: left }, text);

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

// The same link as each mail filter rewrites it
const encode = encodeURIComponent;
const encodeProofpoint2 = (link) =>
  link
    .replace(
      /[^A-Za-z0-9./]/g,
      (c) => `-${c.charCodeAt(0).toString(16).toUpperCase()}`
    )
    .replace(/\//g, "_");
const FILTERS = {
  outlook: (link) =>
    `https://eur03.safelinks.protection.outlook.com/?url=${encode(
      link
    )}&data=05%7C02%7Cuser%40example.org%7C${OTHER}&sdata=AbCd%3D&reserved=0`,
  google: (link) =>
    `https://www.google.com/url?q=${encode(link)}&sa=D&usg=${OTHER}`,
  barracuda: (link) =>
    `https://linkprotect.cudasvc.com/url?a=${encode(link).replace(/%../g, (c) =>
      c.toLowerCase()
    )}&c=E,1,${OTHER}&typo=1`,
  proofpoint2: (link) =>
    `https://urldefense.proofpoint.com/v2/url?u=${encodeProofpoint2(
      link
    )}&d=DwMF&c=${OTHER}`,
  proofpoint3: (link) =>
    `https://urldefense.com/v3/__${link.replace("#", "*")}__;Iw!!${OTHER}!abc$`,
};

for (const [name, wrap] of Object.entries(FILTERS)) {
  test(`${name}: a rewritten link gives the ID`, () => {
    isId(wrap(`${HOST}?${ID}#${KEY}`));
    isId(wrap(`${HOST}?${ID}#-${KEY}`));
    isId(wrap(`https://my-23.example.org/docs/?${ID}#${KEY}`));
    isId(wrap(`${HOST}?pasteid=${ID}&deletetoken=${"a".repeat(64)}`));
  });

  test(`${name}: without an ID, no key and no token is left`, () => {
    for (const link of [
      `${HOST}#${KEY}`,
      `${HOST}?other#${KEY}`,
      `${HOST}?deletetoken=${KEY}`,
    ]) {
      const { kind, text } = readDocumentLink(wrap(link));
      assert.equal(kind, "none", wrap(link));
      assert.ok(!text.includes(KEY), text);
    }
  });
}

test("a link rewritten by two filters gives the ID", () => {
  for (const [firstName, first] of Object.entries(FILTERS)) {
    for (const [secondName, second] of Object.entries(FILTERS)) {
      // A filter does not rewrite its own links
      if (firstName.slice(0, 5) === secondName.slice(0, 5)) {
        continue;
      }
      const link = second(first(`${HOST}?${ID}#${KEY}`));
      isId(link);

      const none = readDocumentLink(second(first(`${HOST}?other#${KEY}`)));
      assert.equal(none.kind, "none");
      assert.ok(!none.text.includes(KEY), none.text);
    }
  }
});

test("another link of the filter does not hide the document", () => {
  isId(
    `https://filter.example.org/?from=${encode(
      "https://portal.example.org/"
    )}&url=${encode(`${HOST}?${ID}#${KEY}`)}`
  );
});

test("a parameter of the filter is never taken for an ID", () => {
  const other = encode("https://example.org/page");
  isNone(
    `https://filter.example.org/?${OTHER}&url=${other}`,
    `https://filter.example.org/?${OTHER}&url=${other}`
  );
});
