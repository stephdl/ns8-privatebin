//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// No import here: the unit test loads this file with Node alone

// Reads what was pasted or typed in the search field. "kind" is "empty", "id",
// "part" or "none". "text" is what may stay in the field: never the key of a link.
export function readDocumentLink(value) {
  if (!value.trim()) {
    return { kind: "empty", text: value };
  }
  // The key follows the "#": nothing after it is read
  const head = value.split(/#|%23/i)[0];
  const mark = /\?|%3f/i.exec(head);

  if (mark) {
    // Only after the "?": a host name can look like an ID.
    // No decodeURIComponent, it throws on a broken "%".
    const pieces = head
      .slice(mark.index + mark[0].length)
      .replace(/%26/g, "&")
      .replace(/%3d/gi, "=")
      .split(/[&?]/);

    for (const piece of pieces) {
      const found = /^(?:pasteid=)?([a-f0-9]{16})(?![a-z0-9])/i.exec(piece);

      if (found) {
        return { kind: "id", text: found[1].toLowerCase() };
      }
    }
  } else {
    const bare = head.trim();

    if (/^[a-f0-9]{16}$/i.test(bare)) {
      return { kind: "id", text: bare.toLowerCase() };
    }
    if (/^[a-f0-9]{1,15}$/i.test(bare)) {
      return { kind: "part", text: bare };
    }
  }
  // The delete token goes last: it can come before the ID
  return { kind: "none", text: head.split(/deletetoken/i)[0] };
}
