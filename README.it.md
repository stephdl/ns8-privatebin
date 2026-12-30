# ns8-privatebin

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

[PrivateBin](https://privatebin.info/) per [NethServer 8](https://github.com/NethServer/ns8-core).
Condividere testo e file con crittografia end-to-end. Il browser cifra ogni documento prima che
esca, e il server non ne vede mai il contenuto.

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

Il modulo esegue l'immagine ufficiale `privatebin/nginx-fpm-alpine` in un pod rootless, con il
filesystem radice in sola lettura. Non richiede alcun database: i documenti sono file nel volume
`privatebin-data`.

Per impostazione predefinita solo le reti private possono creare documenti. Chiunque può aprire
un link, quindi un documento può essere condiviso con una persona esterna. Un dominio utenti è
facoltativo, per richiedere l'accesso prima di creare documenti.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): per l'amministratore NS8. Installazione,
  impostazioni, protezione dagli abusi, accesso, backup, risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per chi condivide. Creare un documento, scadenza,
  distruzione dopo la lettura, password, allegati, perché il link contiene la chiave.
- [Architettura](docs/it/architecture.md): container, crittografia, sidecar di accesso, rete, backup
  e azioni.

## Avvio rapido

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `privatebin1`. Compilare poi
la pagina Impostazioni. Dalla riga di comando, `configure-module` richiede tutti i campi tranne
`logo`: vedere la [guida per l'amministratore](docs/it/admin-guide.md#impostazioni).

Let's Encrypt richiede per `host` un nome di dominio pubblico valido, che punti al nodo. Aprire
`https://privatebin.example.org/` dalla propria rete e creare un primo documento.

## Limiti noti

- PrivateBin non ha né captcha né filtro dei contenuti: il server non può leggere i documenti.
- Senza accesso e con la creazione aperta a Internet, solo un'attesa per indirizzo rallenta lo
  spam. Un bot con molti indirizzi non viene fermato.
- Traefik interrompe una richiesta dopo 60 secondi. Un documento di 50 MiB richiede circa
  9 Mbit/s in invio.
- Le sessioni di accesso sono cookie firmati. La disconnessione rimuove il cookie dal browser, ma
  un cookie copiato resta valido fino alla scadenza.
- Le discussioni restano attive: senza di esse l'editor di PrivateBin non si avvia.

## Test

I test Robot Framework in [tests/](tests/) vengono eseguiti su un nodo NS8, in uno di due
scenari:

- `install` installa l'immagine da testare su un nodo pulito.
- `update` installa la release del forge stephdl, poi la aggiorna all'immagine da testare.

Entrambi verificano le impostazioni, l'attesa, la regola delle reti private, i limiti di
dimensione, il logo, un documento salvato che sopravvive all'aggiornamento, l'accesso con un
dominio OpenLDAP di test, la protezione contro gli attacchi a forza bruta e il timer di pulizia.
La CI esegue entrambi gli scenari. `test-module.sh` esegue `install`:

```sh
./test-module.sh <leader address> ghcr.io/stephdl/privatebin:latest
```

I test unitari richiedono solo podman. Vengono eseguiti in un container e non modificano nulla
nell'albero dei sorgenti:

```sh
tests/unit/run.sh
```

Coprono le regole di accesso, le sessioni, il controllo dell'account e la protezione contro la
forza bruta del server di accesso, sull'immagine Python del suo Containerfile. Eseguono anche la
configurazione generata e la validazione delle impostazioni su Python 3.11 e 3.13, le versioni
del core NS8. Verificano inoltre quali servizi elenca la pagina Stato, cosa riporta la sua scheda
della pulizia e come la pagina Documenti legge un link incollato, sulla versione di Node di
`build-images.sh`.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in `README.<lang>.md`
e `docs/<lang>/`.
