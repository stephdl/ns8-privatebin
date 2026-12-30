# ns8-privatebin

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[PrivateBin](https://privatebin.info/) for [NethServer 8](https://github.com/NethServer/ns8-core).
Share text and files with end-to-end encryption. The browser encrypts each document before it
leaves, and the server never sees its content.

```mermaid
flowchart LR
    W["Writer's browser<br/>encrypts"] -- "encrypted document" --> T["Traefik :443"]
    subgraph NS8["NS8 node"]
        T --> P
        subgraph Pod["rootless pod privatebin"]
            P["privatebin-app<br/>nginx, PHP"]
            A["privatebin-auth<br/>optional login"]
            P -. "auth_request" .-> A
        end
        P --- V[("privatebin-data<br/>encrypted files")]
        A -. "LDAP" .-> L["NS8 user domain"]
    end
    R["Reader's browser<br/>decrypts"] -- "link with the key<br/>after #" --> T
```

The module runs the official `privatebin/nginx-fpm-alpine` image in a rootless pod, with a
read-only root filesystem. It needs no database: documents are files in the `privatebin-data`
volume.

By default only your private networks can create documents. Anyone can open a link, so a
document can be shared with someone outside. A user domain is optional, to ask for a login before
creating documents.

## Documentation

- [Admin guide](docs/admin-guide.md): for the NS8 administrator. Install, settings, abuse
  protection, login, backup, troubleshooting.
- [User guide](docs/user-guide.md): for the people who share. Create a document, expiration, burn
  after reading, password, attachments, why the link holds the key.
- [Architecture](docs/architecture.md): containers, encryption, login sidecar, network, backup and
  actions.

## Quick start

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

The output of the command returns the instance name, for example `privatebin1`. Then fill in the
Settings page. From the command line, `configure-module` needs every field except `logo`: see the
[admin guide](docs/admin-guide.md#settings).

Let's Encrypt needs a valid public domain name for `host`, pointing to the node. Open
`https://privatebin.example.org/` from your network and create a first document.

## Known limits

- PrivateBin has no captcha and no content filter: the server cannot read the documents.
- Without a login and with creation open to the Internet, only a delay per address slows down
  spam. A bot with many addresses is not stopped.
- Traefik cuts a request after 60 seconds. A 50 MiB document needs about 9 Mbit/s of upload.
- Login sessions are signed cookies. Logging out removes the cookie from the browser, but a
  copied cookie stays valid until it expires.
- Discussions stay on: the PrivateBin editor fails to start without them.

## Testing

The Robot Framework tests in [tests/](tests/) run on an NS8 node, in one of two scenarios:

- `install` installs the image under test on a clean node.
- `update` installs the release of the stephdl forge, then updates it to the image under test.

Both check the settings, the delay, the private networks rule, the size limits, the logo, a
stored document that survives the update, the login with a test OpenLDAP domain, the brute force
guard and the purge timer. The CI runs both scenarios. `test-module.sh` runs `install`:

```sh
./test-module.sh <leader address> ghcr.io/stephdl/privatebin:latest
```

The unit tests need only podman. They run in a container and change nothing in the source tree:

```sh
tests/unit/run.sh
```

They cover the access rules, the sessions, the account check and the brute force guard of the login server, on the Python image of its Containerfile. They also run the generated configuration and the settings validation on Python 3.11 and 3.13, the versions of the NS8 core. And they check which services the Status page lists, what its cleanup card says and how the Documents page reads a pasted link, on the Node version of `build-images.sh`.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`.
