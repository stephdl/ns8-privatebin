# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo. Chi condivide documenti ha la
propria [guida utente](user-guide.md). Il funzionamento interno del modulo è descritto in
[architettura](architecture.md).

Gli esempi usano l'istanza `privatebin1`.

## Installazione

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `privatebin1`. Su un nodo
possono essere in esecuzione più istanze, ciascuna con il proprio nome host.

## Pagine del modulo

**Stato** mostra le immagini e i volumi, con un pulsante per aprire PrivateBin. Una scheda
indica chi può creare documenti, e compare un avviso quando può farlo chiunque su Internet,
oppure quando il dominio utenti dell'accesso non è più sul cluster. Una scheda riporta la
dimensione totale dei documenti, non il loro numero, con un pulsante che porta alla pagina
Documenti. Un'altra indica quanto tempo fa è stata avviata la pulizia giornaliera dei documenti
scaduti, oppure che non è ancora stata eseguita, è ferma o è fallita. Quando è ferma, compare un
avviso: salvare di nuovo le impostazioni per avviarla. Fino alla prima pulizia giornaliera,
l'orario può essere la data di installazione, per esempio dopo un riavvio. La sezione dei servizi
elenca solo i servizi con problemi: quelli in errore, e quelli fermi quando l'istanza ha un host
e una route.

**Documenti** elenca i documenti più recenti con ID, data di creazione, scadenza e dimensione, e
permette di rimuoverne uno, vedere [Rimuovere un documento](#rimuovere-un-documento). Il server non
può leggere il contenuto.

**Impostazioni** ha una sezione per argomento: **Accesso web** (nome host e Let's Encrypt),
**Chi può creare documenti** (reti private, accesso e attesa), **Scadenza e dimensione**,
**Opzioni dell'editor**, **Personalizzazione** e **Lingue**.

## Impostazioni

Compilare la pagina Impostazioni, oppure eseguire `configure-module`. Tutti i campi sono
obbligatori, tranne `logo`:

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

Leggere le impostazioni con `api-cli run module/privatebin1/get-configuration`.

| Campo | Predefinito | Significato |
| --- | --- | --- |
| `host` | | Nome host della route Traefik, con almeno un punto. HTTPS è sempre forzato. |
| `lets_encrypt` | `false` | Richiede un certificato Let's Encrypt. |
| `private_creators` | `true` | Solo le reti private possono creare documenti, vedere sotto. |
| `rate_limit` | `30` | Secondi tra due documenti dallo stesso indirizzo, da 10 a 300. Usato solo quando la creazione è aperta a Internet senza accesso. Un vecchio `0` viene salvato come 30. |
| `ldap_domain` | `""` | Dominio utenti i cui utenti devono accedere per creare documenti e commenti. Vuoto per nessun accesso. |
| `name` | `PrivateBin` | Nome del servizio nel titolo del browser e nella barra di navigazione, fino a 100 caratteri. |
| `notice` | vuoto | Banner in testo semplice sopra l'editor, fino a 1000 caratteri. |
| `info` | vuoto | Testo del piè di pagina, HTML ammesso, fino a 2000 caratteri. |
| `expire_default` | `1week` | Scadenza selezionata per impostazione predefinita. Non può superare `expire_max`. |
| `expire_max` | `1year` | Scadenza più lunga proposta. Quelle più lunghe, `never` compresa, sono rimosse dall'elenco. |
| `discussion` | `true` | Sempre attivo: senza discussioni l'editor di PrivateBin non si avvia. Il valore viene ignorato. |
| `open_discussion` | `false` | Preseleziona l'opzione di discussione. |
| `burn_after_reading_selected` | `false` | Preseleziona la distruzione dopo la lettura. |
| `qrcode` | `true` | Propone un codice QR del link del documento. |
| `file_upload` | `false` | Consente gli allegati. Sono accettati più file per documento. |
| `size_limit` | `10` | Dimensione massima del documento cifrato in MiB, da 1 a 50. |
| `language_selection` | `true` | Mostra il menu delle lingue. |
| `language_default` | `auto` | Codice lingua come `fr`, oppure `auto` per la lingua del browser. |
| `logo` | | PNG o JPEG in Base64 di al massimo 512 KB per la barra di navigazione. `""` ripristina il logo originale, una chiave assente mantiene quello attuale. SVG è rifiutato: potrebbe contenere script. |

Le scadenze sono `5min`, `10min`, `1hour`, `1day`, `1week`, `1month`, `1year` e `never`.

Errori di validazione: `domain_already_used_in_traefik`, `expire_default_above_max`,
`ldap_domain_unknown`, `logo_invalid_format` e `logo_too_large`.

Il salvataggio scrive `conf.php`, i limiti di PHP e nginx e il logo a partire da queste
impostazioni, poi riavvia PrivateBin. Nessun file upstream viene modificato, quindi gli
aggiornamenti dell'immagine restano sicuri. Le impostazioni si trovano in
`state/privatebin/settings.json`, perché l'HTML libero nel piè di pagina romperebbe il file di
ambiente di systemd.

## Protezione dagli abusi

PrivateBin non ha né captcha né filtro dei contenuti: il server non può leggere i documenti. Il
modulo protegge il disco nei modi seguenti.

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

### Creazione riservata

Attiva per impostazione predefinita. Solo i client da `10.0.0.0/8`, `172.16.0.0/12`,
`192.168.0.0/16`, `fc00::/7` e il loopback possono creare documenti e commenti. Non hanno alcuna
attesa. Gli altri indirizzi ricevono "Il tuo IP non è autorizzato a creare dei messaggi".
Chiunque può comunque aprire un link. È l'opzione `[traffic] creators` di PrivateBin.

### Attesa tra due documenti

Obbligatoria quando chiunque su Internet può creare documenti senza accesso. Dopo un documento o
un commento, lo stesso indirizzo attende `rate_limit` secondi, altrimenti PrivateBin risponde
"Attendi per favore N secondi prima di ciascun invio". Questo rallenta un bot che pubblica in
ciclo. Non ferma un bot con molti indirizzi. È l'opzione `[traffic] limit` di PrivateBin.

L'attesa è disattivata con la creazione riservata, perché PrivateBin la salta già per le reti
private. È disattivata anche con l'accesso, dato che gli utenti dietro lo stesso NAT si
bloccherebbero a vicenda.

### Accesso per creare

Disattivato per impostazione predefinita. Con `ldap_domain` impostato, l'editor manda il
visitatore a una pagina di accesso. Creare un documento o pubblicare un commento richiede la
sessione di un utente di quel dominio. Aprire un link non richiede l'accesso, quindi un documento
può ancora essere condiviso con una persona esterna. Un commento è una richiesta come un
documento: un lettore senza account può leggere una discussione, ma non rispondere. La regola
delle reti private si applica comunque in aggiunta all'accesso.

La pagina di accesso si trova in `/_auth/login`, che permette anche di disconnettersi.

- Una sessione dura 8 ore, oppure 7 giorni con **Resta connesso per 7 giorni**. Senza questa
  opzione, il cookie termina con la chiusura del browser.
- L'account viene ricontrollato nel dominio ogni ora, quindi un utente bloccato o rimosso perde
  presto l'accesso. Gli utenti nascosti del dominio non possono accedere.
- Dopo 10 password errate da un indirizzo in 15 minuti, l'accesso risponde 429 per il resto
  della finestra.
- Il cambio di dominio disconnette tutti.

Le sessioni sono cookie firmati senza stato sul server. La disconnessione rimuove il cookie dal
browser, ma un cookie copiato resta valido fino alla scadenza.

### Indirizzo del visitatore

Traefik sostituisce qualsiasi `X-Forwarded-For` inviato dal client. nginx legge quell'header da
destra e salta gli hop privati, quindi il primo indirizzo pubblico è il visitatore, anche
dietro proxy fidati di Traefik. Un proxy frontale con un indirizzo pubblico, come un bilanciatore
di carico cloud, viene visto come il visitatore stesso.

### Dimensione e durata

Il limite di dimensione, la scadenza più lunga e una pulizia giornaliera mantengono limitato lo
spazio occupato. PrivateBin di per sé elimina i documenti scaduti solo quando qualcuno ne crea
uno, quindi `privatebin-purge.timer` esegue `administration --purge` una volta al giorno, a
un'ora casuale nella prima ora.

### CrowdSec

Quando CrowdSec è in esecuzione sul nodo, legge i log di Traefik. I test su un nodo hanno
mostrato che blocca in pochi secondi le scansioni dei percorsi e i tentativi di exploit, ma una
raffica di creazioni valide di documenti non attiva alcuno scenario. Non affidarsi a CrowdSec
contro lo spam.

### Contenuto dei log

Il journal del nodo conserva una riga per ogni richiesta a PrivateBin: l'indirizzo del
visitatore, l'ora, il browser e, quando viene aperto un documento, il suo ID. Con l'accesso,
conserva anche il nome utente e l'indirizzo di ogni tentativo.

Il contenuto dei documenti non vi compare mai, e nemmeno la chiave: i browser non inviano la
parte del link dopo `#`. Il journal può però mostrare quale indirizzo ha aperto quale documento,
e quando. Informare gli utenti se le proprie regole sulla privacy lo richiedono. Per leggere le
righe, vedere [Risoluzione dei problemi](#risoluzione-dei-problemi).

### Rimuovere un documento

Aprire la pagina **Documenti** e incollare il link del documento nel campo di ricerca. Vanno bene
anche un link di eliminazione, il solo ID, o un link riscritto da un filtro della posta come
Outlook Safe Links. Viene conservato solo l'ID: la chiave dopo `#` resta nel browser. Scegliere
poi **Rimuovi** nel menu della riga. Il documento e i suoi commenti vengono eliminati per tutti.

- La pagina elenca i 1000 documenti più recenti. Per trovarne uno più vecchio, incollare il suo
  link o il suo ID completo.
- PrivateBin deve essere in esecuzione. Quando è fermo, l'elenco viene mostrato ma **Rimuovi** è
  disabilitato.
- Un file danneggiato mostra la scadenza **Sconosciuto**. Può essere rimosso.
- La rimozione è definitiva. I backup fatti prima contengono ancora il documento.

La stessa rimozione dalla riga di comando, con l'ID, la parte del link tra `?` e `#`:

```sh
api-cli run module/privatebin1/remove-document --data '{"id":"<id>"}'
```

Funzionano anche i comandi di PrivateBin `administration --statistics` e
`administration --purge`:

```sh
runagent -m privatebin1 podman exec privatebin-app administration --statistics
```

## Dimensione di invio e Traefik

I limiti di PHP e nginx seguono `size_limit`, più 2 MiB per i dati che accompagnano il
documento. Traefik interrompe qualsiasi richiesta che dura più di 60 secondi, il suo timeout di
lettura predefinito, e un modulo non può modificarlo. Un documento di 50 MiB richiede una
velocità di invio di circa 9 Mbit/s.

## Backup, ripristino e clonazione

Il backup contiene `settings.json`, il logo personalizzato e il volume `privatebin-data`, con i
documenti, i commenti e il salt del server. Gli altri file vengono rigenerati al ripristino.

La chiave di sessione non viene salvata: gli utenti accedono di nuovo dopo un ripristino o una
clonazione. Quando il dominio utenti torna disponibile dopo PrivateBin durante un ripristino,
l'evento `user-domain-changed` lo ricollega e riavvia il pod.

Un ripristino o una semplice clonazione mantiene l'host di origine. Quando quell'host è già usato
nel cluster, l'istanza non riceve alcuna route: Stato e Impostazioni mostrano un avviso, e
salvando un nuovo nome host in Impostazioni la si pubblica. Uno spostamento mantiene il proprio
host e la propria route.

Un ripristino, una clonazione e uno spostamento disattivano Let's Encrypt, perché il DNS
potrebbe puntare ancora al vecchio nodo. Riattivarlo nelle Impostazioni quando il nome host
punta a quello nuovo.

## Aggiornamento

Renovate apre le pull request di aggiornamento dell'immagine. Dopo un aggiornamento, il modulo
riscrive la propria configurazione e riavvia PrivateBin. Documenti e impostazioni restano.

## Disinstallazione

```sh
remove-module --no-preserve privatebin1
```

## Risoluzione dei problemi

```sh
runagent -m privatebin1 systemctl --user status privatebin.service privatebin-app.service privatebin-auth.service privatebin-purge.timer
runagent -m privatebin1 cat privatebin/conf.php
journalctl _UID=$(id -u privatebin1)
```

"Il tuo IP non è autorizzato a creare dei messaggi" dall'interno della propria rete: davanti a
Traefik c'è un proxy con un indirizzo pubblico, oppure il client raggiunge PrivateBin passando da
Internet. Disattivare la creazione riservata, oppure impostare un accesso.

Un invio fallisce dopo un po': la richiesta ha richiesto più di 60 secondi. Ridurre
`size_limit`, oppure usare una connessione più veloce.

Gli accessi falliscono sempre dopo un ripristino: il dominio utenti non è ancora tornato. Tutto
funziona di nuovo quando il dominio torna disponibile.
