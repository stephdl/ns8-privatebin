# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module. The people who share documents have
their own [user guide](user-guide.md). How the module works inside is in
[architecture](architecture.md).

The examples use the instance `privatebin1`.

## Install

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

The output of the command returns the instance name, for example `privatebin1`. Several instances
can run on one node, each with its own host name.

## Pages of the module

**Status** shows the images and the volumes, with a button to open PrivateBin. A card says who can
create documents, and a warning shows when anyone on the Internet can, or when the user domain of
the login is not on the cluster anymore. A card gives the total size of the documents, not their
number, with a button to the Documents page. Another says how long ago the daily cleanup of the expired documents started, or that it
has not run, is stopped or failed. When it is stopped, a warning shows: save the settings again to
start it. Until the first daily cleanup, the time can be the installation date, for example after a
reboot. The services section lists only the services in trouble:
failed ones, and stopped ones when the instance has a host and a route.

**Documents** lists the newest documents with their ID, creation date, expiration and size, and
removes one, see [Remove a document](#remove-a-document). The server cannot read the content.

**Settings** has one section per topic: **Web access** (host name and Let's Encrypt), **Who can
create documents** (private networks, login and delay), **Expiration and size**, **Editor options**,
**Branding** and **Languages**.

## Settings

Fill in the Settings page, or run `configure-module`. Every field is required, except `logo`:

```sh
api-cli run module/privatebin1/configure-module --data - <<'EOF'
{
  "host": "privatebin.example.org",
  "lets_encrypt": true,
  "private_creators": true,
  "rate_limit": 30,
  "ldap_domain": "",
  "name": "PrivateBin",
  "notice": "",
  "info": "",
  "expire_default": "1week",
  "expire_max": "1year",
  "discussion": true,
  "open_discussion": false,
  "burn_after_reading_selected": false,
  "qrcode": true,
  "file_upload": false,
  "size_limit": 10,
  "language_selection": true,
  "language_default": "auto"
}
EOF
```

Read the settings with `api-cli run module/privatebin1/get-configuration`.

| Field | Default | Meaning |
| --- | --- | --- |
| `host` | | Host name of the Traefik route, with at least one dot. HTTPS is always forced. |
| `lets_encrypt` | `false` | Request a Let's Encrypt certificate. |
| `private_creators` | `true` | Only private networks can create documents, see below. |
| `rate_limit` | `30` | Seconds between two documents from the same address, 10 to 300. Used only when creation is open to the Internet without login. An old `0` is stored as 30. |
| `ldap_domain` | `""` | User domain whose users must log in to create documents and comments. Empty for no login. |
| `name` | `PrivateBin` | Service name in the browser title and the navigation bar, up to 100 characters. |
| `notice` | empty | Plain text banner above the editor, up to 1000 characters. |
| `info` | empty | Footer text, HTML allowed, up to 2000 characters. |
| `expire_default` | `1week` | Expiration selected by default. It cannot be longer than `expire_max`. |
| `expire_max` | `1year` | Longest expiration offered. Longer ones, `never` included, are removed from the list. |
| `discussion` | `true` | Always on: the PrivateBin editor fails to start without discussions. The value is ignored. |
| `open_discussion` | `false` | Preselect the discussion option. |
| `burn_after_reading_selected` | `false` | Preselect burn after reading. |
| `qrcode` | `true` | Offer a QR code of the document link. |
| `file_upload` | `false` | Allow attachments. Several files per document are accepted. |
| `size_limit` | `10` | Maximum encrypted document size in MiB, 1 to 50. |
| `language_selection` | `true` | Show the language menu. |
| `language_default` | `auto` | Language code like `fr`, or `auto` for the browser language. |
| `logo` | | Base64 PNG or JPEG of at most 512 KB for the navigation bar. `""` restores the original logo, a missing key keeps the current one. SVG is refused: it could carry scripts. |

The expirations are `5min`, `10min`, `1hour`, `1day`, `1week`, `1month`, `1year` and `never`.

Validation errors: `domain_already_used_in_traefik`, `expire_default_above_max`,
`ldap_domain_unknown`, `logo_invalid_format` and `logo_too_large`.

Saving writes `conf.php`, the PHP and nginx limits and the logo from these settings, then restarts
PrivateBin. No upstream file is changed, so image updates stay safe. The settings live in
`state/privatebin/settings.json`, because free HTML in the footer would break the systemd
environment file.

## Abuse protection

PrivateBin has no captcha and no content filter: the server cannot read the documents. The module
protects the disk in these ways.

```mermaid
flowchart TD
    Q["Someone creates<br/>a document"] --> L{"ldap_domain set?"}
    L -- yes --> S{"Logged in?"}
    S -- no --> LP["Login page"]
    S -- yes --> P1{"private_creators on?"}
    P1 -- no --> OK["Stored"]
    P1 -- yes --> N
    L -- no --> P2{"private_creators on?"}
    P2 -- yes --> N{"From a private<br/>network?"}
    N -- no --> X["Refused:<br/>IP not authorized"]
    N -- yes --> OK
    P2 -- no --> D{"Last post from this address<br/>less than rate_limit ago?"}
    D -- yes --> W["Refused:<br/>please wait"]
    D -- no --> OK
```

### Private creation

On by default. Only clients from `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7` and
the loopback can create documents and comments. They have no delay. Other addresses get "Your IP
is not authorized to create documents". Anyone can still open a link. This is the PrivateBin
`[traffic] creators` option.

### Delay between documents

Mandatory when anyone on the Internet can create documents without a login. After a document or a
comment, the same address waits `rate_limit` seconds, otherwise PrivateBin answers "Please wait N
seconds between each post". This slows down a bot that posts in a loop. It does not stop a bot
with many addresses. This is the PrivateBin `[traffic] limit` option.

The delay is off with private creation, which PrivateBin already skips for the private networks.
It is off with a login too, since users behind the same NAT would block each other.

### Login to create

Off by default. With `ldap_domain` set, the editor sends the visitor to a login page. Creating a
document or posting a comment needs a session of a user of that domain. Opening a link needs no
login, so a document can still be shared with someone outside. A comment is a request like a
document: a reader without account can read a discussion, but not answer it. The private networks
rule still applies on top of the login.

The login page is under `/_auth/login`, which also logs out.

- A session lasts 8 hours, or 7 days with **Keep me logged in**. Without it, the cookie ends with
  the browser.
- The account is checked again in the domain every hour, so a locked or removed user loses access
  soon. Hidden users of the domain cannot log in.
- After 10 wrong passwords from one address in 15 minutes, the login answers 429 for the rest of
  the window.
- Changing the domain logs everybody out.

Sessions are signed cookies with no server state. Logging out removes the cookie from the browser,
but a copied cookie stays valid until it expires.

### Visitor address

Traefik replaces any `X-Forwarded-For` sent by the client. nginx reads that header from the right
and skips the private hops, so the first public address is the visitor, also behind trusted
proxies of Traefik. A front proxy with a public address, like a cloud load balancer, is seen as
the visitor itself.

### Size and lifetime

The size limit, the longest expiration and a daily purge keep the storage bounded. PrivateBin
itself purges expired documents only when someone creates one, so `privatebin-purge.timer` runs
`administration --purge` once a day, at a random time in the first hour.

### CrowdSec

When CrowdSec runs on the node, it reads the Traefik logs. Tests on a node showed that it bans
path scans and exploit probes in seconds, but a flood of valid document creations triggers no
scenario. Do not rely on it against spam.

### What the logs hold

The journal of the node keeps a line for each request to PrivateBin: the visitor address, the time,
the browser and, when a document is opened, its ID. With a login, it also keeps the user name and
the address of each attempt.

The content of the documents is never there, nor the key: browsers do not send the part of the link
after `#`. But the journal can show which address opened which document, and when. Tell your users
if your privacy rules ask for it. To read the lines, see [Troubleshooting](#troubleshooting).

### Remove a document

Open the **Documents** page and paste the link of the document in the search field. A delete link,
the ID alone, or a link rewritten by a mail filter like Outlook Safe Links work too. Only the ID is
kept: the key after `#` stays in your browser. Then choose **Remove** in the menu of the row. The
document and its comments are deleted for everyone.

- The page lists the 1000 newest documents. To find an older one, paste its link or its full ID.
- PrivateBin must run. When it is stopped, the list shows but **Remove** is disabled.
- A file that is damaged shows the expiration **Unknown**. It can be removed.
- A removal is final. The backups made before still hold the document.

The same removal from the command line, with the ID, the part of the link between `?` and `#`:

```sh
api-cli run module/privatebin1/remove-document --data '{"id":"<id>"}'
```

The PrivateBin commands `administration --statistics` and `administration --purge` also work:

```sh
runagent -m privatebin1 podman exec privatebin-app administration --statistics
```

## Upload size and Traefik

The PHP and nginx limits follow `size_limit`, plus 2 MiB for the data around the document. Traefik
cuts any request that takes more than 60 seconds, its default read timeout, and a module cannot
change it. A 50 MiB document needs about 9 Mbit/s of upload speed.

## Backup, restore and clone

The backup holds `settings.json`, the custom logo and the `privatebin-data` volume, with the
documents, the comments and the server salt. The other files are generated again on restore.

The session key is not saved: users log in again after a restore or a clone. When the user domain
comes back after PrivateBin during a restore, the `user-domain-changed` event binds it again and
restarts the pod.

A restore or a plain clone keeps the source host. When that host is already used on the cluster,
the instance gets no route: Status and Settings show a warning, and saving a new host name in
Settings publishes it. A
move keeps its host and its route.

A restore, a clone and a move turn Let's Encrypt off, because the DNS may still point to the
old node. Turn it on again in Settings when the host name points to the new one.

## Upgrade

Renovate opens the image update pull requests. After an update, the module writes its
configuration again and restarts PrivateBin. Documents and settings stay.

## Uninstall

```sh
remove-module --no-preserve privatebin1
```

## Troubleshooting

```sh
runagent -m privatebin1 systemctl --user status privatebin.service privatebin-app.service privatebin-auth.service privatebin-purge.timer
runagent -m privatebin1 cat privatebin/conf.php
journalctl _UID=$(id -u privatebin1)
```

"Your IP is not authorized to create documents" from inside your network: a proxy with a public
address sits in front of Traefik, or the client reaches PrivateBin through the Internet. Turn off
private creation, or set a login.

An upload fails after a while: the request took more than 60 seconds. Lower `size_limit`, or use a
faster link.

Logins always fail after a restore: the user domain is not back yet. It works again once the
domain comes back.
