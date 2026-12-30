# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-privatebin intern funktioniert. Zur täglichen Nutzung des Moduls siehe das
[Administratorhandbuch](admin-guide.md).

## Netzwerk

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

Der Core vergibt einen TCP-Port. Der Pod veröffentlicht nginx damit auf `127.0.0.1` des
Knotens, hinter Traefik. Traefik erzwingt HTTPS.

Der Pod verwendet das pasta-Netzwerk. Mit einer Benutzerdomäne leitet pasta nur den
ldapproxy-Port dieser Domäne an den Loopback des Knotens weiter (`pasta:-T,<port>`).
PrivateBin kann die anderen Dienste am Loopback des Knotens nicht erreichen. Ohne Domäne hat
der Pod keinen weitergeleiteten Port.

## Komponenten

| Container | Image | Aufgabe |
| --- | --- | --- |
| `privatebin-app` | `docker.io/privatebin/nginx-fpm-alpine` | PrivateBin, nginx und PHP-FPM, schreibgeschütztes Root-Dateisystem |
| `privatebin-auth` | `ghcr.io/stephdl/privatebin-auth`, gebaut aus [auth-app/](../../auth-app/) | Anmeldeseiten und Sitzungsprüfung, Python, schreibgeschütztes Root-Dateisystem |

`privatebin-auth` läuft immer. Ohne Domäne fragt nginx ihn nicht.

### systemd-Units

`privatebin.service` erstellt den Pod und startet beide Container. `privatebin-purge.timer`
führt täglich `privatebin-purge.service` aus, mit einer zufälligen Verzögerung von bis zu einer
Stunde. Er führt `administration --purge` in `privatebin-app` aus, nur während dieser läuft.

### Dateien

`privatebin-config` schreibt diese Dateien aus `state/privatebin/settings.json`, bei jeder
Konfiguration und jedem Update:

| Datei | Eingebunden als | Inhalt |
| --- | --- | --- |
| `privatebin/conf.php` | `/srv/cfg/conf.php` | Einstellungen von PrivateBin, Vorlage `bootstrap5` |
| `privatebin/php.ini` | PHP `conf.d/99-ns8.ini` | Limits für Upload und Speicher |
| `privatebin/nginx.conf` | nginx `server.d/90-ns8.conf` | Größe des Anfragekörpers, Adresse des Besuchers, Anmelderegeln |
| `privatebin/icon.svg` | `/var/www/img/icon.svg` | eigenes Logo, ein PNG oder JPEG in einem SVG |
| `privatebin/session.env` | env von `privatebin-auth` | Schlüssel, der die Sitzungen signiert |
| `discovery_ldap.env`, `pod.env` | env von `privatebin-auth`, Pod | Adresse und Bind von ldapproxy, Pod-Netzwerk |

Die Dokumente, die Kommentare und das Server-Salt liegen im Volume `privatebin-data`,
eingebunden unter `/srv/data`.

## Verschlüsselung

PrivateBin verschlüsselt im Browser. Das Modul fügt nichts hinzu und ändert nichts.

```mermaid
flowchart LR
    T["text and files"] --> E["AES-256-GCM<br/>random key"]
    E --> C["encrypted document"] --> S[("privatebin-data")]
    E --> K["key"] --> U["link: https://host/?ID#key"]
```

Der Schlüssel bleibt in dem Teil des Links nach `#`, den Browser nicht senden. Der Server
speichert nur das verschlüsselte Dokument. Ein Passwort, falls gesetzt, fließt in die
Schlüsselableitung ein, PBKDF2 SHA-256 über 100000 Runden. Diese Angaben stammen aus dem
Originalprojekt PrivateBin, `js/privatebin.js`.

## Anmeldung

nginx entscheidet anhand der URL, nicht anhand des verschlüsselten Inhalts:

- `GET /?ID`: Öffnen eines Dokuments, immer erlaubt.
- `GET /` ohne Argumente: der Editor, erfordert eine Sitzung.
- Jede andere Methode auf `/index.php`: ein neues Dokument oder ein Kommentar, erfordert eine
  Sitzung.

In diesen Fällen fragt nginx `privatebin-auth` mit `auth_request`. Ein Browser ohne Sitzung
wird auf `/_auth/login` umgeleitet. Ein Skript erhält 401.

`privatebin-auth` prüft das Passwort mit einem Bind an die Domäne, über ldapproxy. Es vergibt
ein signiertes Cookie: 8 Stunden, oder 7 Tage mit "7 Tage angemeldet bleiben". Es
prüft das Konto jede Stunde erneut und behält die letzte Antwort, solange die Domäne nicht erreichbar
ist. Versteckte Benutzer der Domäne werden abgelehnt. Nach 10 Fehlversuchen von einer Adresse
innerhalb von 15 Minuten antwortet es mit 429.

Eine neue Domäne entfernt `session.env`, sodass jede Sitzung endet. Ein Klonen entfernt die
Datei ebenfalls, sodass die Kopie die Sitzungen ihrer Quelle nicht akzeptiert.

## Adresse des Besuchers

nginx vertraut `X-Forwarded-For` aus den privaten Netzwerken, liest den Header mit
`real_ip_recursive` von rechts und gibt PHP die erste öffentliche Adresse. PrivateBin verwendet
sie für die `creators`-Netzwerke und die Wartezeit.

## Backup und Wiederherstellung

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

Das Backup enthält `state/privatebin/settings.json`, `state/privatebin/icon.svg` und das Volume
`privatebin-data`. Die anderen Dateien werden neu erzeugt. Der Sitzungsschlüssel ist nicht
enthalten.

`restore-module` kopiert den Host und die Let's-Encrypt-Einstellung zurück, liest
`settings.json` ein, dessen Werte die Standardwerte ersetzen, und führt `configure-module` aus. Wenn der Host auf dem
Cluster bereits verwendet wird, schreibt es nur die Dateien und lässt die Instanz ohne Route.

`clone-module` ohne `replace` schreibt die Dateien und hört dort auf: Der Klon hat keine Route,
bis er einen neuen Hostnamen erhält. Mit `replace`, also beim Verschieben, führt es
`configure-module` mit demselben Host aus.

Das Ereignis `user-domain-changed` bindet die Domäne erneut ein, schreibt den ldapproxy-Port
und startet den Pod neu. Damit ist der Fall abgedeckt, dass eine Domäne während einer
Wiederherstellung erst nach PrivateBin zurückkehrt.

## Update

`update-module.d/20restart` ändert einen alten `rate_limit` von `0` in `30`, schreibt die
Dateien neu und startet den Pod neu. Ein nie konfiguriertes Modul bleibt unangetastet.

## Aktionen

| Aktion | Funktion |
| --- | --- |
| `configure-module` | validiert, speichert die Einstellungen und das Logo, bindet die Domäne ein, schreibt die Dateien, setzt die Route, startet neu |
| `get-configuration` | liest die Einstellungen, mit den Benutzerdomänen und der Angabe, ob ein Logo gesetzt ist |
| `get-health` | liest die Speicherbelegung von `privatebin-data` und den Zustand der täglichen Bereinigung |
| `search-documents` | listet die 1000 neuesten Dokumente auf oder sucht eines anhand seiner vollständigen ID |
| `remove-document` | löscht ein Dokument und seine Kommentare |
| `clone-module`, `restore-module` | Klonen und Wiederherstellung |
| `destroy-module` | nichts aufzuräumen, der Core entfernt die Route |

`get-health` gibt für einen Teil, den es nicht lesen kann, `null` zurück, und der andere Teil
behält seinen Wert. Die Größe wird auch gemessen, während PrivateBin angehalten ist, auch auf
einer zusätzlichen Festplatte. Nach einem Neustart der Benutzersitzung und vor der ersten
Bereinigung kann `last_run` das Installationsdatum statt 0 anzeigen.

`search-documents` liest die Dateien von `privatebin-data` und fragt PrivateBin nie nach einem
Dokument, sodass ein Dokument mit Löschen nach dem Lesen eine Auflistung übersteht. Es
funktioniert, während PrivateBin angehalten ist, und meldet dies mit `running` false. Ein
Dokument hat `readable` false, wenn seine Datumsangaben nicht in den ersten 64 KB seiner Datei
gelesen werden können. `remove-document` führt `administration --delete` im Container aus, daher muss
PrivateBin laufen. Der Core bewahrt die Ausgabe einer Aufgabe 8 Stunden lang auf, und ihre
Eingabe, mit der ID, im Audit-Log.
