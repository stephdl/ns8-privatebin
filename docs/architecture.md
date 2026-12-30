# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-privatebin works inside. For the daily use of the module, see the
[admin guide](admin-guide.md).

## Network

```mermaid
flowchart LR
    B[Browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443"]
        LP["ldapproxy<br/>127.0.0.1:port of the domain"]
        subgraph Pod["rootless pod privatebin, pasta"]
            N["privatebin-app<br/>nginx :8080, PHP-FPM"]
            A["privatebin-auth<br/>:9080"]
        end
    end
    B -- "https://host/" --> T -- "127.0.0.1:TCP_PORT" --> N
    N -- "auth_request /_auth/check" --> A
    A -- "only forwarded port" --> LP
```

The core gives one TCP port. The pod publishes nginx on `127.0.0.1` of the node with it, behind
Traefik. Traefik forces HTTPS.

The pod uses the pasta network. With a user domain, pasta forwards only the ldapproxy port of that
domain to the node loopback (`pasta:-T,<port>`). PrivateBin cannot reach the other services of the
node loopback. Without a domain, the pod has no forwarded port.

## Components

| Container | Image | Role |
| --- | --- | --- |
| `privatebin-app` | `docker.io/privatebin/nginx-fpm-alpine` | PrivateBin, nginx and PHP-FPM, read-only root |
| `privatebin-auth` | `ghcr.io/stephdl/privatebin-auth`, built from [auth-app/](../auth-app/) | login pages and session check, Python, read-only root |

`privatebin-auth` always runs. Without a domain, nginx does not ask it.

### Systemd units

`privatebin.service` creates the pod and starts both containers. `privatebin-purge.timer` runs
`privatebin-purge.service` daily, with a random delay up to one hour. It runs
`administration --purge` in `privatebin-app`, only while it runs.

### Files

`privatebin-config` writes these files from `state/privatebin/settings.json`, at each
configuration and update:

| File | Mounted as | Holds |
| --- | --- | --- |
| `privatebin/conf.php` | `/srv/cfg/conf.php` | PrivateBin settings, `bootstrap5` template |
| `privatebin/php.ini` | PHP `conf.d/99-ns8.ini` | upload and memory limits |
| `privatebin/nginx.conf` | nginx `server.d/90-ns8.conf` | body size, visitor address, login rules |
| `privatebin/icon.svg` | `/var/www/img/icon.svg` | custom logo, a PNG or JPEG inside an SVG |
| `privatebin/session.env` | `privatebin-auth` env | key that signs the sessions |
| `discovery_ldap.env`, `pod.env` | `privatebin-auth` env, pod | ldapproxy address and bind, pod network |

The documents, comments and server salt are in the `privatebin-data` volume, mounted on
`/srv/data`.

## Encryption

PrivateBin encrypts in the browser. The module adds nothing to it and changes nothing.

```mermaid
flowchart LR
    T["text and files"] --> E["AES-256-GCM<br/>random key"]
    E --> C["encrypted document"] --> S[("privatebin-data")]
    E --> K["key"] --> U["link: https://host/?ID#key"]
```

The key stays in the part of the link after `#`, which browsers do not send. The server stores
only the encrypted document. A password, when set, is mixed into the key derivation, PBKDF2
SHA-256 over 100000 rounds. These facts come from upstream PrivateBin, `js/privatebin.js`.

## Login

nginx decides by the URL, not by the encrypted body:

- `GET /?ID`: opening a document, always allowed.
- `GET /` without arguments: the editor, needs a session.
- Any other method on `/index.php`: a new document or a comment, needs a session.

For these, nginx asks `privatebin-auth` with `auth_request`. A browser without a session gets a
redirect to `/_auth/login`. A script gets 401.

`privatebin-auth` checks the password with a bind to the domain, through ldapproxy. It gives a
signed cookie: 8 hours, or 7 days with "Keep me logged in". It checks the account again every hour
and keeps the last answer while the domain is down. Hidden users of the domain are refused. After
10 failures from one address in 15 minutes it answers 429.

A new domain removes `session.env`, so every session ends. A clone removes it too, so the copy
does not accept the sessions of its source.

## Visitor address

nginx trusts `X-Forwarded-For` from the private networks, reads it from the right with
`real_ip_recursive`, and gives PHP the first public address. PrivateBin uses it for the
`creators` networks and the delay.

## Backup and restore

```mermaid
flowchart LR
    subgraph Backup
        S1["settings.json"]
        S2["icon.svg"]
        V[("privatebin-data<br/>documents, comments, salt")]
    end
    Backup -- restore --> R["restore-module"]
    R --> C["configure-module<br/>writes the other files"]
```

The backup holds `state/privatebin/settings.json`, `state/privatebin/icon.svg` and the
`privatebin-data` volume. The other files are generated again. The session key is left out.

`restore-module` copies the host and Let's Encrypt back, reads `settings.json` over the defaults,
and runs `configure-module`. If the host is already used on the cluster, it only writes the files
and leaves the instance without a route.

`clone-module` without `replace` writes the files and stops: the clone has no route until it gets
a new host name. With `replace`, a move, it runs `configure-module` with the same host.

The `user-domain-changed` event binds the domain again, writes the ldapproxy port and restarts the
pod. It covers a domain that comes back after PrivateBin during a restore.

## Update

`update-module.d/20restart` turns an old `rate_limit` of `0` into `30`, writes the files again and
restarts the pod. A module never configured is left alone.

## Actions

| Action | Does |
| --- | --- |
| `configure-module` | validates, saves the settings and the logo, binds the domain, writes the files, sets the route, restarts |
| `get-configuration` | reads the settings, with the user domains and whether a logo is set |
| `get-health` | reads the disk use of `privatebin-data` and the state of the daily cleanup |
| `search-documents` | lists the 1000 newest documents, or looks up one by its full ID |
| `remove-document` | deletes one document and its comments |
| `clone-module`, `restore-module` | copy and restore |
| `destroy-module` | nothing to clean, the core removes the route |

`get-health` returns `null` for a part it cannot read, and the other part keeps its value. The size
is measured also while PrivateBin is stopped, on an additional disk too. After a restart of the user
session and before the first cleanup, `last_run` can show the installation date instead of 0.

`search-documents` reads the files of `privatebin-data` and never asks PrivateBin for a document,
so a burn after reading document survives a listing. It works while PrivateBin is stopped, and
says so with `running` false. A document has `readable` false when its dates cannot be read in the
first 64 KB of its file. `remove-document` runs `administration --delete` in the container, so
PrivateBin must run. The core keeps the output of a task for 8 hours, and its input, with the ID,
in the audit log.
