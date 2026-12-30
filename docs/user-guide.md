# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the people who share text or files with PrivateBin: a password for a colleague,
a log for a supplier, a file too big for an email. Your administrator gives you the address, like
`https://privatebin.example.org/`.

## How it keeps your text secret

```mermaid
sequenceDiagram
    participant W as Your browser
    participant S as PrivateBin server
    participant R as Reader's browser
    W->>W: make a random key, encrypt the text
    W->>S: send the encrypted text only
    S-->>W: document ID
    W->>W: build the link: ?ID#key
    W-->>R: you send the link
    R->>S: ask for ?ID
    S-->>R: encrypted text
    R->>R: decrypt with the key after #
```

Your browser encrypts the text before it leaves, with a new key for each document. The server
stores only the encrypted text. The key is the part of the link after `#`. A browser never sends
that part to the server, so the server cannot read your document. Neither can your administrator.

This is also why the full link matters. Without the part after `#`, nobody can open the document,
and nobody can get it back for you. Copy the whole link.

Anyone who has the full link can read the document. Send it through a channel you trust, or add a
password.

Upstream PrivateBin uses AES-256-GCM, with a key derived by PBKDF2 SHA-256 over 100000 rounds.

## Create a document

1. Open the address. If your administrator asks for a login, log in with your company account.
2. Type or paste your text in the editor.
3. Choose the options, see below.
4. Click **Create**.
5. Copy the link with **Copy link**, and send it.

From outside your company network, you may get "Your IP is not authorized to create documents".
Your administrator allows creation only from the company network: connect to it, or to its VPN.
Opening a link works from anywhere.

## Options

**Expires**: how long the document stays. After that, it is deleted. Your administrator chooses
the default and the longest time.

**Burn after reading**: the document is deleted the first time someone opens it. The reader sees
"This secret message can only be displayed once" and confirms before it shows. Use it for a
password: if the reader cannot open it, someone else opened it first.

**Password (recommended)**: the reader must type it, on top of the link. Send the password through
another channel than the link, for example the link by email and the password by phone.

**Open discussion**: readers can add comments under the document. Comments are encrypted with the
same key.

**Format**: plain text, source code with colors, or Markdown.

**Attach a file**: when your administrator allows it, add files. You can also drag a file onto
the page, or paste an image. The files are encrypted like the text. The size limit covers the
whole document.

**QR code**: shows the link as a code, to open it on a phone.

## Open a document

Click the link. If the document has a password, type it. **Raw text** shows the text alone, to
copy it. **Clone** starts a new document from this one. **Download attachment** saves the files.

If the link says the document does not exist, it expired, was burnt after reading, or the link was
cut. Ask the sender for a new one.

## Log in and out

When your administrator asks for a login, the editor sends you to the login page. Opening a link
never needs one. A session lasts 8 hours, or 7 days with **Keep me logged in**. Log out on a
shared computer.

After 10 wrong passwords, the login blocks your address for 15 minutes.

## Good habits

Do not use PrivateBin to store documents: they expire. Keep a copy elsewhere.

Prefer a short expiration and burn after reading for passwords.

A big file needs a fast link: the upload must end within one minute.
