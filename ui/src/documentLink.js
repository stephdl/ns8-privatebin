//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// No import here: the unit test loads this file with Node alone

// Mail filters put the link in a parameter of their own address, encoded once per
// filter. Outlook, Google and Barracuda use "%3A", Proofpoint v2 uses "-3A".
const WRAPPED_LINK = /[?&][\w-]+=(https?(?::|%(?:25)*3a|-3a)[^&]*)/gi;
const MAX_FILTERS = 4;

// Cuts at the "#" of the document link, as each filter writes it
function withoutKey(value) {
  const head = value.split(/#|%(?:25)*23/i)[0];
  // Proofpoint v2 writes "-23", v3 writes "*"
  const v2 = /^(.*?https?-3a__.*?)-(?:25)*23/is.exec(head);
  const v3 = /^(.*?v3(?:\/|%(?:25)*2f)__https?.*?)(?:\*|%(?:25)*2a)/is.exec(
    v2 ? v2[1] : head
  );
  return v3 ? v3[1] : v2 ? v2[1] : head;
}

function unwrap(link) {
  const isProofpoint2 = /^https?-3a/i.test(link);
  const text = isProofpoint2
    ? link.replace(/_/g, "/").replace(/-(?=[0-9a-f]{2})/gi, "%")
    : link;
  // No decodeURIComponent, it throws on a broken "%"
  return text.replace(/%([2-7][0-9a-f])/gi, (_, code) =>
    String.fromCharCode(parseInt(code, 16))
  );
}

function findId(link, filters = 0) {
  const wrapped = [...link.matchAll(WRAPPED_LINK)];

  if (wrapped.length) {
    // Never look at the other parameters: a filter can have a value like an ID
    if (filters < MAX_FILTERS) {
      for (const [, inner] of wrapped) {
        const id = findId(unwrap(inner), filters + 1);

        if (id) {
          return id;
        }
      }
    }
    return null;
  }

  const mark = /\?|%3f/i.exec(link);

  if (!mark) {
    return null;
  }
  // Only after the "?": a host name can look like an ID
  const pieces = link
    .slice(mark.index + mark[0].length)
    .replace(/%26/g, "&")
    .replace(/%3d/gi, "=")
    .split(/[&?]/);

  for (const piece of pieces) {
    const found = /^(?:pasteid=)?([a-f0-9]{16})(?![a-z0-9])/i.exec(piece);

    if (found) {
      return found[1].toLowerCase();
    }
  }
  return null;
}

// Reads what was pasted or typed in the search field. "kind" is "empty", "id",
// "part" or "none". "text" is what may stay in the field: never the key of a link.
export function readDocumentLink(value) {
  if (!value.trim()) {
    return { kind: "empty", text: value };
  }
  const head = withoutKey(value);
  const bare = head.trim();

  if (/^[a-f0-9]{16}$/i.test(bare)) {
    return { kind: "id", text: bare.toLowerCase() };
  }
  if (/^[a-f0-9]{1,15}$/i.test(bare)) {
    return { kind: "part", text: bare };
  }
  const id = findId(head);

  if (id) {
    return { kind: "id", text: id };
  }
  // The delete token goes last: it can come before the ID
  return { kind: "none", text: head.split(/deletetoken/i)[0] };
}
