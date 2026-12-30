# ns8-privatebin

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

[PrivateBin](https://privatebin.info/) für [NethServer 8](https://github.com/NethServer/ns8-core).
Texte und Dateien mit Ende-zu-Ende-Verschlüsselung teilen. Der Browser verschlüsselt jedes
Dokument, bevor es ihn verlässt, und der Server sieht seinen Inhalt nie.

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

Das Modul führt das offizielle Image `privatebin/nginx-fpm-alpine` in einem rootless Pod aus,
mit einem schreibgeschützten Root-Dateisystem. Es braucht keine Datenbank: Die Dokumente sind
Dateien im Volume `privatebin-data`.

Standardmäßig können nur Ihre privaten Netzwerke Dokumente erstellen. Jeder kann einen Link
öffnen, sodass ein Dokument auch mit jemandem außerhalb geteilt werden kann. Eine
Benutzerdomäne ist optional, um vor dem Erstellen von Dokumenten eine Anmeldung zu verlangen.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): für den NS8-Administrator. Installation,
  Einstellungen, Missbrauchsschutz, Anmeldung, Backup, Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für alle, die etwas teilen. Ein Dokument erstellen,
  Ablauf, Löschen nach dem Lesen, Passwort, Anhänge, warum der Link den Schlüssel enthält.
- [Architektur](docs/de/architecture.md): Container, Verschlüsselung, Login-Sidecar, Netzwerk,
  Backup und Aktionen.

## Schnellstart

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `privatebin1`. Füllen Sie
dann die Seite Einstellungen aus. Auf der Kommandozeile braucht `configure-module` jedes Feld
außer `logo`: siehe das [Administratorhandbuch](docs/de/admin-guide.md#einstellungen).

Let's Encrypt benötigt für `host` einen gültigen öffentlichen Domainnamen, der auf den Knoten
zeigt. Öffnen Sie `https://privatebin.example.org/` aus Ihrem Netzwerk und erstellen Sie ein
erstes Dokument.

## Bekannte Einschränkungen

- PrivateBin hat kein Captcha und keinen Inhaltsfilter: Der Server kann die Dokumente nicht
  lesen.
- Ohne Anmeldung und mit einer für das Internet offenen Erstellung bremst nur eine Wartezeit
  pro Adresse den Spam. Ein Bot mit vielen Adressen wird nicht gestoppt.
- Traefik bricht eine Anfrage nach 60 Sekunden ab. Ein Dokument von 50 MiB braucht etwa
  9 Mbit/s Upload.
- Anmeldesitzungen sind signierte Cookies. Beim Abmelden wird das Cookie aus dem Browser
  entfernt, aber ein kopiertes Cookie bleibt gültig, bis es abläuft.
- Diskussionen bleiben aktiviert: Ohne sie startet der Editor von PrivateBin nicht.

## Tests

Die Robot-Framework-Tests in [tests/](tests/) laufen auf einem NS8-Knoten, in einem von zwei
Szenarien:

- `install` installiert das zu testende Image auf einem sauberen Knoten.
- `update` installiert das Release der stephdl-Forge und aktualisiert es dann auf das zu
  testende Image.

Beide prüfen die Einstellungen, die Wartezeit, die Regel für private Netzwerke, die
Größenlimits, das Logo, ein gespeichertes Dokument, das das Update übersteht, die Anmeldung mit
einer OpenLDAP-Testdomäne, den Brute-Force-Schutz und den Purge-Timer. Die CI führt beide
Szenarien aus. `test-module.sh` führt `install` aus:

```sh
./test-module.sh <leader address> ghcr.io/stephdl/privatebin:latest
```

Die Unit-Tests brauchen nur podman. Sie laufen in einem Container und ändern nichts im
Quellbaum:

```sh
tests/unit/run.sh
```

Sie decken die Zugriffsregeln, die Sitzungen, die Kontoprüfung und den Brute-Force-Schutz des
Login-Servers ab, auf dem Python-Image seines Containerfile. Außerdem führen sie die erzeugte
Konfiguration und die Validierung der Einstellungen mit Python 3.11 und 3.13 aus, den Versionen
des NS8-Cores. Und sie prüfen, welche Dienste die Seite Status auflistet, was ihre Karte zur
Bereinigung anzeigt und wie die Seite Dokumente einen eingefügten Link liest, mit der
Node-Version von `build-images.sh`.

## Übersetzungen

Die Oberfläche ist in `ui/public/i18n/<lang>/translation.json` ins Englische, Französische,
Italienische, Deutsche, Spanische, Portugiesische, brasilianische Portugiesisch und Baskische
übersetzt. Diese README und die Seiten in `docs/` sind in `README.<lang>.md` und
`docs/<lang>/` ins Französische, Spanische, Italienische und Deutsche übersetzt.
