# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-privatebin al suo interno. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md).

## Rete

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

Il core assegna una porta TCP. Il pod pubblica nginx con essa su `127.0.0.1` del nodo, dietro
Traefik. Traefik forza HTTPS.

Il pod usa la rete pasta. Con un dominio utenti, pasta inoltra al loopback del nodo solo la porta
ldapproxy di quel dominio (`pasta:-T,<port>`). PrivateBin non può raggiungere gli altri servizi
del loopback del nodo. Senza dominio, il pod non ha alcuna porta inoltrata.

## Componenti

| Container | Immagine | Ruolo |
| --- | --- | --- |
| `privatebin-app` | `docker.io/privatebin/nginx-fpm-alpine` | PrivateBin, nginx e PHP-FPM, radice in sola lettura |
| `privatebin-auth` | `ghcr.io/stephdl/privatebin-auth`, costruita da [auth-app/](../../auth-app/) | pagine di accesso e controllo della sessione, Python, radice in sola lettura |

`privatebin-auth` è sempre in esecuzione. Senza dominio, nginx non lo interroga.

### Unità systemd

`privatebin.service` crea il pod e avvia entrambi i container. `privatebin-purge.timer` esegue
`privatebin-purge.service` ogni giorno, con un ritardo casuale fino a un'ora. Quest'ultimo esegue
`administration --purge` in `privatebin-app`, solo mentre è in esecuzione.

### File

`privatebin-config` scrive questi file a partire da `state/privatebin/settings.json`, a ogni
configurazione e aggiornamento:

| File | Montato come | Contenuto |
| --- | --- | --- |
| `privatebin/conf.php` | `/srv/cfg/conf.php` | impostazioni di PrivateBin, template `bootstrap5` |
| `privatebin/php.ini` | PHP `conf.d/99-ns8.ini` | limiti di invio e di memoria |
| `privatebin/nginx.conf` | nginx `server.d/90-ns8.conf` | dimensione del corpo, indirizzo del visitatore, regole di accesso |
| `privatebin/icon.svg` | `/var/www/img/icon.svg` | logo personalizzato, un PNG o JPEG dentro un SVG |
| `privatebin/session.env` | env di `privatebin-auth` | chiave che firma le sessioni |
| `discovery_ldap.env`, `pod.env` | env di `privatebin-auth`, pod | indirizzo e bind di ldapproxy, rete del pod |

I documenti, i commenti e il salt del server si trovano nel volume `privatebin-data`, montato su
`/srv/data`.

## Crittografia

PrivateBin cifra nel browser. Il modulo non vi aggiunge nulla e non modifica nulla.

```mermaid
flowchart LR
    T["text and files"] --> E["AES-256-GCM<br/>random key"]
    E --> C["encrypted document"] --> S[("privatebin-data")]
    E --> K["key"] --> U["link: https://host/?ID#key"]
```

La chiave resta nella parte del link dopo `#`, che i browser non inviano. Il server conserva solo
il documento cifrato. Una password, se impostata, entra nella derivazione della chiave, PBKDF2
SHA-256 su 100000 iterazioni. Queste informazioni provengono da PrivateBin upstream,
`js/privatebin.js`.

## Accesso

nginx decide in base all'URL, non in base al corpo cifrato:

- `GET /?ID`: apertura di un documento, sempre consentita.
- `GET /` senza argomenti: l'editor, richiede una sessione.
- Qualsiasi altro metodo su `/index.php`: un nuovo documento o un commento, richiede una
  sessione.

In questi casi, nginx interroga `privatebin-auth` con `auth_request`. Un browser senza sessione
viene reindirizzato a `/_auth/login`. Uno script riceve 401.

`privatebin-auth` verifica la password con un bind al dominio, tramite ldapproxy. Rilascia un
cookie firmato: 8 ore, oppure 7 giorni con "Resta connesso per 7 giorni". Ricontrolla l'account
ogni ora e mantiene l'ultima risposta mentre il dominio non è raggiungibile. Gli utenti nascosti
del dominio vengono rifiutati. Dopo 10 tentativi falliti da un indirizzo in 15 minuti risponde
429.

Un nuovo dominio rimuove `session.env`, quindi tutte le sessioni terminano. Anche una clonazione
lo rimuove, così la copia non accetta le sessioni della sua origine.

## Indirizzo del visitatore

nginx si fida di `X-Forwarded-For` dalle reti private, lo legge da destra con
`real_ip_recursive`, e passa a PHP il primo indirizzo pubblico. PrivateBin lo usa per le reti
`creators` e per l'attesa.

## Backup e ripristino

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

Il backup contiene `state/privatebin/settings.json`, `state/privatebin/icon.svg` e il volume
`privatebin-data`. Gli altri file vengono rigenerati. La chiave di sessione è esclusa.

`restore-module` ricopia l'host e Let's Encrypt, legge `settings.json` sopra i valori
predefiniti, ed esegue `configure-module`. Se l'host è già usato nel cluster, scrive solo i file
e lascia l'istanza senza route.

`clone-module` senza `replace` scrive i file e si ferma: il clone non ha alcuna route finché non
riceve un nuovo nome host. Con `replace`, uno spostamento, esegue `configure-module` con lo
stesso host.

L'evento `user-domain-changed` ricollega il dominio, scrive la porta di ldapproxy e riavvia il
pod. Copre il caso di un dominio che torna disponibile dopo PrivateBin durante un ripristino.

## Aggiornamento

`update-module.d/20restart` trasforma un vecchio `rate_limit` pari a `0` in `30`, riscrive i file
e riavvia il pod. Un modulo mai configurato viene lasciato com'è.

## Azioni

| Azione | Funzione |
| --- | --- |
| `configure-module` | valida, salva le impostazioni e il logo, collega il dominio, scrive i file, imposta la route, riavvia |
| `get-configuration` | legge le impostazioni, con i domini utenti e l'eventuale presenza di un logo |
| `get-health` | legge lo spazio su disco occupato da `privatebin-data` e lo stato della pulizia giornaliera |
| `search-documents` | elenca i 1000 documenti più recenti, o ne cerca uno tramite il suo ID completo |
| `remove-document` | elimina un documento e i suoi commenti |
| `clone-module`, `restore-module` | copia e ripristino |
| `destroy-module` | niente da pulire, il core rimuove la route |

`get-health` restituisce `null` per una parte che non riesce a leggere, e l'altra parte mantiene
il proprio valore. La dimensione viene misurata anche mentre PrivateBin è fermo, pure su un disco
aggiuntivo. Dopo un riavvio della sessione utente e prima della prima pulizia, `last_run` può
riportare la data di installazione invece di 0.

`search-documents` legge i file di `privatebin-data` e non chiede mai un documento a PrivateBin,
quindi un documento con distruzione dopo la lettura sopravvive a un elenco. Funziona mentre
PrivateBin è fermo, e lo segnala con `running` false. Un documento ha `readable` false quando le
sue date non possono essere lette nei primi 64 KB del suo file. `remove-document` esegue
`administration --delete` nel container, quindi PrivateBin deve essere in esecuzione. Il core
conserva per 8 ore l'output di un task, e nel log di audit il suo input, con l'ID.
