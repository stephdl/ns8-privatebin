# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt. Wer Dokumente teilt, hat
ein eigenes [Benutzerhandbuch](user-guide.md). Wie das Modul intern funktioniert, steht in der
[Architektur](architecture.md).

Die Beispiele verwenden die Instanz `privatebin1`.

## Installation

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `privatebin1`. Mehrere
Instanzen können auf einem Knoten laufen, jede mit eigenem Hostnamen.

## Seiten des Moduls

**Status** zeigt die Images und die Volumes, mit einer Schaltfläche zum Öffnen von PrivateBin.
Eine Karte gibt an, wer Dokumente erstellen kann, und eine Warnung erscheint, wenn jeder im
Internet das kann oder wenn die Benutzerdomäne der Anmeldung nicht mehr auf dem Cluster ist.
Eine Karte nennt die Gesamtgröße der Dokumente, nicht ihre Anzahl, mit einer Schaltfläche zur
Seite Dokumente. Eine weitere gibt an, vor wie langer Zeit die tägliche Bereinigung der
abgelaufenen Dokumente gestartet wurde, oder dass sie noch nicht ausgeführt wurde, angehalten
ist oder fehlgeschlagen ist. Wenn sie angehalten ist, erscheint eine Warnung: Speichern Sie die
Einstellungen erneut, um sie zu starten. Bis zur ersten täglichen Bereinigung kann die
Zeitangabe das Installationsdatum sein, zum Beispiel nach einem Neustart des Systems. Der
Bereich der Dienste listet nur die Dienste mit Problemen auf: fehlgeschlagene, und angehaltene,
wenn die Instanz einen Host und eine Route hat.

**Dokumente** listet die neuesten Dokumente mit ID, Erstellungsdatum, Ablauf und Größe auf und
entfernt ein Dokument, siehe [Ein Dokument entfernen](#ein-dokument-entfernen). Der Server kann den
Inhalt nicht lesen.

**Einstellungen** hat einen Abschnitt pro Thema: **Webzugriff** (Hostname und Let's Encrypt),
**Wer Dokumente erstellen kann** (private Netzwerke, Anmeldung und Wartezeit),
**Ablauf und Größe**, **Editor-Optionen**, **Erscheinungsbild** und **Sprachen**.

## Einstellungen

Füllen Sie die Seite Einstellungen aus, oder führen Sie `configure-module` aus. Jedes Feld ist
erforderlich, außer `logo`:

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

Lesen Sie die Einstellungen mit `api-cli run module/privatebin1/get-configuration`.

| Feld | Standard | Bedeutung |
| --- | --- | --- |
| `host` | | Hostname der Traefik-Route, mit mindestens einem Punkt. HTTPS wird immer erzwungen. |
| `lets_encrypt` | `false` | Ein Let's-Encrypt-Zertifikat anfordern. |
| `private_creators` | `true` | Nur private Netzwerke können Dokumente erstellen, siehe unten. |
| `rate_limit` | `30` | Sekunden zwischen zwei Dokumenten von derselben Adresse, 10 bis 300. Wird nur verwendet, wenn das Erstellen ohne Anmeldung für das Internet offen ist. Ein alter Wert `0` wird als 30 gespeichert. |
| `ldap_domain` | `""` | Benutzerdomäne, deren Benutzer sich anmelden müssen, um Dokumente und Kommentare zu erstellen. Leer für keine Anmeldung. |
| `name` | `PrivateBin` | Name des Dienstes im Browsertitel und in der Navigationsleiste, bis zu 100 Zeichen. |
| `notice` | leer | Reines Textbanner über dem Editor, bis zu 1000 Zeichen. |
| `info` | leer | Text der Fußzeile, HTML erlaubt, bis zu 2000 Zeichen. |
| `expire_default` | `1week` | Standardmäßig ausgewählter Ablauf. Er darf nicht länger als `expire_max` sein. |
| `expire_max` | `1year` | Längster angebotener Ablauf. Längere, `never` eingeschlossen, werden aus der Liste entfernt. |
| `discussion` | `true` | Immer aktiviert: Ohne Diskussionen startet der Editor von PrivateBin nicht. Der Wert wird ignoriert. |
| `open_discussion` | `false` | Die Option für Diskussionen vorauswählen. |
| `burn_after_reading_selected` | `false` | Löschen nach dem Lesen vorauswählen. |
| `qrcode` | `true` | Einen QR-Code des Dokumentlinks anbieten. |
| `file_upload` | `false` | Anhänge erlauben. Mehrere Dateien pro Dokument werden akzeptiert. |
| `size_limit` | `10` | Maximale Größe des verschlüsselten Dokuments in MiB, 1 bis 50. |
| `language_selection` | `true` | Das Sprachmenü anzeigen. |
| `language_default` | `auto` | Sprachcode wie `fr`, oder `auto` für die Sprache des Browsers. |
| `logo` | | PNG oder JPEG in Base64 mit höchstens 512 KB für die Navigationsleiste. `""` stellt das Originallogo wieder her, ein fehlender Schlüssel behält das aktuelle. SVG wird abgelehnt: Es könnte Skripte enthalten. |

Die Abläufe sind `5min`, `10min`, `1hour`, `1day`, `1week`, `1month`, `1year` und `never`.

Validierungsfehler: `domain_already_used_in_traefik`, `expire_default_above_max`,
`ldap_domain_unknown`, `logo_invalid_format` und `logo_too_large`.

Beim Speichern werden `conf.php`, die Limits von PHP und nginx und das Logo aus diesen
Einstellungen geschrieben, danach wird PrivateBin neu gestartet. Keine Datei des
Ursprungsprojekts wird geändert, daher bleiben Image-Updates sicher. Die Einstellungen liegen in
`state/privatebin/settings.json`, weil freies HTML in der Fußzeile die
systemd-Environment-Datei beschädigen würde.

## Missbrauchsschutz

PrivateBin hat kein Captcha und keinen Inhaltsfilter: Der Server kann die Dokumente nicht
lesen. Das Modul schützt die Festplatte auf folgende Weise.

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

### Private Erstellung

Standardmäßig aktiviert. Nur Clients aus `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
`fc00::/7` und dem Loopback können Dokumente und Kommentare erstellen. Für sie gibt es keine
Wartezeit. Andere Adressen erhalten "Deine IP ist nicht berechtigt, Texte zu erstellen.". Jeder
kann trotzdem einen Link öffnen. Das ist die PrivateBin-Option `[traffic] creators`.

### Wartezeit zwischen Dokumenten

Verpflichtend, wenn jeder im Internet ohne Anmeldung Dokumente erstellen kann. Nach einem
Dokument oder einem Kommentar wartet dieselbe Adresse `rate_limit` Sekunden, sonst antwortet
PrivateBin mit "Bitte warte N Sekunden zwischen dem Absenden zweier Beiträge.". Das bremst
einen Bot, der in einer Schleife sendet. Es stoppt keinen Bot mit vielen Adressen. Das ist die
PrivateBin-Option `[traffic] limit`.

Bei privater Erstellung ist die Wartezeit deaktiviert, da PrivateBin sie für die privaten
Netzwerke ohnehin überspringt. Auch mit Anmeldung ist sie deaktiviert, da sich Benutzer hinter
demselben NAT sonst gegenseitig blockieren würden.

### Anmeldung zum Erstellen

Standardmäßig deaktiviert. Ist `ldap_domain` gesetzt, leitet der Editor den Besucher zu einer
Anmeldeseite. Um ein Dokument zu erstellen oder einen Kommentar zu senden, ist eine Sitzung
eines Benutzers dieser Domäne nötig. Das Öffnen eines Links erfordert keine Anmeldung, sodass
ein Dokument weiterhin mit jemandem außerhalb geteilt werden kann. Ein Kommentar ist eine
Anfrage wie ein Dokument: Ein Leser ohne Konto kann eine Diskussion lesen, aber nicht darauf
antworten. Die Regel für private Netzwerke gilt zusätzlich zur Anmeldung.

Die Anmeldeseite liegt unter `/_auth/login`, dort meldet man sich auch ab.

- Eine Sitzung dauert 8 Stunden, oder 7 Tage mit **7 Tage angemeldet bleiben**. Ohne diese
  Option endet das Cookie mit dem Browser.
- Das Konto wird jede Stunde erneut in der Domäne geprüft, sodass ein gesperrter oder
  entfernter Benutzer bald den Zugriff verliert. Versteckte Benutzer der Domäne können sich
  nicht anmelden.
- Nach 10 falschen Passwörtern von einer Adresse innerhalb von 15 Minuten antwortet die
  Anmeldung für den Rest des Zeitfensters mit 429.
- Ein Wechsel der Domäne meldet alle ab.

Sitzungen sind signierte Cookies ohne Zustand auf dem Server. Beim Abmelden wird das Cookie aus
dem Browser entfernt, aber ein kopiertes Cookie bleibt gültig, bis es abläuft.

### Adresse des Besuchers

Traefik ersetzt jedes vom Client gesendete `X-Forwarded-For`. nginx liest diesen Header von
rechts und überspringt die privaten Hops, sodass die erste öffentliche Adresse die des
Besuchers ist, auch hinter vertrauenswürdigen Proxys von Traefik. Ein vorgeschalteter Proxy mit
öffentlicher Adresse, zum Beispiel ein Cloud-Load-Balancer, wird selbst als Besucher gesehen.

### Größe und Lebensdauer

Das Größenlimit, der längste Ablauf und eine tägliche Bereinigung halten den Speicherbedarf
begrenzt. PrivateBin selbst löscht abgelaufene Dokumente nur, wenn jemand eines erstellt,
deshalb führt `privatebin-purge.timer` einmal am Tag `administration --purge` aus, zu einem
zufälligen Zeitpunkt innerhalb der ersten Stunde.

### CrowdSec

Wenn CrowdSec auf dem Knoten läuft, liest es die Protokolle von Traefik. Tests auf einem Knoten
haben gezeigt, dass es Pfad-Scans und Exploit-Versuche in Sekunden sperrt, aber eine Flut
gültiger Dokumenterstellungen löst kein Szenario aus. Verlassen Sie sich gegen Spam nicht
darauf.

### Was die Protokolle enthalten

Das Journal des Knotens speichert eine Zeile für jede Anfrage an PrivateBin: die Adresse des
Besuchers, die Uhrzeit, den Browser und, wenn ein Dokument geöffnet wird, dessen ID. Mit
Anmeldung speichert es auch den Benutzernamen und die Adresse jedes Versuchs.

Der Inhalt der Dokumente steht dort nie, der Schlüssel auch nicht: Browser senden den Teil des
Links nach `#` nicht. Das Journal kann aber zeigen, welche Adresse welches Dokument wann
geöffnet hat. Informieren Sie Ihre Benutzer, wenn Ihre Datenschutzregeln das verlangen. Wie Sie
die Zeilen lesen, steht unter [Fehlerbehebung](#fehlerbehebung).

### Ein Dokument entfernen

Öffnen Sie die Seite **Dokumente** und fügen Sie den Link des Dokuments in das Suchfeld ein. Ein
Löschlink, die ID allein oder ein von einem Mailfilter wie Outlook Safe Links umgeschriebener
Link funktionieren ebenfalls. Nur die ID wird behalten: Der Schlüssel nach `#` bleibt in Ihrem
Browser. Wählen Sie dann **Entfernen** im Menü der Zeile. Das Dokument und seine Kommentare
werden für alle gelöscht.

- Die Seite listet die 1000 neuesten Dokumente auf. Um ein älteres zu finden, fügen Sie seinen
  Link oder seine vollständige ID ein.
- PrivateBin muss laufen. Wenn es angehalten ist, wird die Liste angezeigt, aber
  **Entfernen** ist deaktiviert.
- Eine beschädigte Datei zeigt den Ablauf **Unbekannt**. Sie kann entfernt werden.
- Eine Entfernung ist endgültig. Die vorher erstellten Backups enthalten das Dokument noch.

Dieselbe Entfernung auf der Kommandozeile, mit der ID, dem Teil des Links zwischen `?` und `#`:

```sh
api-cli run module/privatebin1/remove-document --data '{"id":"<id>"}'
```

Die PrivateBin-Befehle `administration --statistics` und `administration --purge`
funktionieren ebenfalls:

```sh
runagent -m privatebin1 podman exec privatebin-app administration --statistics
```

## Upload-Größe und Traefik

Die Limits von PHP und nginx richten sich nach `size_limit`, plus 2 MiB für die Daten rund um
das Dokument. Traefik bricht jede Anfrage ab, die länger als 60 Sekunden dauert. Das ist sein
Standard-Lese-Timeout, und ein Modul kann es nicht ändern. Ein Dokument von 50 MiB braucht etwa
9 Mbit/s Upload-Geschwindigkeit.

## Backup, Wiederherstellung und Klonen

Das Backup enthält `settings.json`, das eigene Logo und das Volume `privatebin-data` mit den
Dokumenten, den Kommentaren und dem Server-Salt. Die anderen Dateien werden bei der
Wiederherstellung neu erzeugt.

Der Sitzungsschlüssel wird nicht gespeichert: Die Benutzer melden sich nach einer
Wiederherstellung oder einem Klonen erneut an. Wenn die Benutzerdomäne während einer
Wiederherstellung erst nach PrivateBin zurückkehrt, bindet das Ereignis `user-domain-changed`
sie erneut ein und startet den Pod neu.

Eine Wiederherstellung oder ein einfaches Klonen behält den Quellhost. Wenn dieser Host auf dem
Cluster bereits verwendet wird, erhält die Instanz keine Route: Status und Einstellungen zeigen
eine Warnung, und das Speichern eines neuen Hostnamens in den Einstellungen veröffentlicht sie.
Ein Verschieben behält Host und Route.

Eine Wiederherstellung, ein Klon und eine Verschiebung deaktivieren Let's Encrypt, weil das DNS
möglicherweise noch auf den alten Knoten zeigt. Aktivieren Sie es in den Einstellungen wieder,
wenn der Hostname auf den neuen Knoten zeigt.

## Upgrade

Renovate öffnet die Pull Requests für Image-Updates. Nach einem Update schreibt das Modul seine
Konfiguration neu und startet PrivateBin neu. Dokumente und Einstellungen bleiben erhalten.

## Deinstallation

```sh
remove-module --no-preserve privatebin1
```

## Fehlerbehebung

```sh
runagent -m privatebin1 systemctl --user status privatebin.service privatebin-app.service privatebin-auth.service privatebin-purge.timer
runagent -m privatebin1 cat privatebin/conf.php
journalctl _UID=$(id -u privatebin1)
```

"Deine IP ist nicht berechtigt, Texte zu erstellen." aus Ihrem Netzwerk heraus: Vor Traefik
sitzt ein Proxy mit öffentlicher Adresse, oder der Client erreicht PrivateBin über das
Internet. Deaktivieren Sie die private Erstellung oder richten Sie eine Anmeldung ein.

Ein Upload schlägt nach einer Weile fehl: Die Anfrage hat länger als 60 Sekunden gedauert.
Verringern Sie `size_limit` oder verwenden Sie eine schnellere Verbindung.

Anmeldungen schlagen nach einer Wiederherstellung immer fehl: Die Benutzerdomäne ist noch nicht
zurück. Es funktioniert wieder, sobald die Domäne zurückkommt.
