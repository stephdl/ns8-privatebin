# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi condivide testo o file con PrivateBin: una password per un collega, un log
per un fornitore, un file troppo grande per un'email. L'amministratore fornisce l'indirizzo, per
esempio `https://privatebin.example.org/`.

## Come il testo resta segreto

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

Il browser cifra il testo prima che esca, con una chiave nuova per ogni documento. Il server
conserva solo il testo cifrato. La chiave è la parte del link dopo `#`. Un browser non invia mai
quella parte al server, quindi il server non può leggere il documento. Non può farlo nemmeno
l'amministratore.

È anche per questo che conta il link completo. Senza la parte dopo `#`, nessuno può aprire il
documento, e non c'è modo di farselo recuperare da qualcuno. Copiare il link intero.

Chiunque abbia il link completo può leggere il documento. Inviarlo tramite un canale fidato,
oppure aggiungere una password.

PrivateBin upstream usa AES-256-GCM, con una chiave derivata tramite PBKDF2 SHA-256 su 100000
iterazioni.

## Creare un documento

1. Aprire l'indirizzo. Se l'amministratore richiede l'accesso, accedere con il proprio account
   aziendale.
2. Scrivere o incollare il testo nell'editor.
3. Scegliere le opzioni, vedere sotto.
4. Fare clic su **Crea**.
5. Copiare il link con **Copia il link** e inviarlo.

Dall'esterno della rete aziendale può comparire "Il tuo IP non è autorizzato a creare dei
messaggi". L'amministratore consente la creazione solo dalla rete aziendale: collegarsi a essa, o
alla sua VPN. L'apertura di un link funziona da ovunque.

## Opzioni

**Scade**: per quanto tempo resta il documento. Dopo, viene eliminato. L'amministratore sceglie
il valore predefinito e la durata massima.

**Distruggi dopo lettura**: il documento viene eliminato la prima volta che qualcuno lo apre. Il
lettore vede "Questo messaggio di tipo Distruggi-dopo-lettura può essere visualizzato solo una
volta" e conferma prima che venga mostrato. Usare questa opzione per una password: se il lettore
non riesce ad aprirlo, qualcun altro lo ha aperto prima.

**Password (raccomandato)**: il lettore deve digitarla, oltre ad avere il link. Inviare la
password tramite un canale diverso da quello del link, per esempio il link per email e la
password per telefono.

**Apri discussione**: i lettori possono aggiungere commenti sotto il documento. I commenti sono
cifrati con la stessa chiave.

**Formato**: testo semplice, codice sorgente con i colori, o Markdown.

**Allega un file**: quando l'amministratore lo consente, aggiungere file. Si può anche trascinare
un file sulla pagina, o incollare un'immagine. I file vengono cifrati come il testo. Il limite di
dimensione riguarda l'intero documento.

**QR code**: mostra il link come codice, per aprirlo su un telefono.

## Aprire un documento

Fare clic sul link. Se il documento ha una password, digitarla. **Testo Raw** mostra il solo
testo, per copiarlo. **Clona** avvia un nuovo documento a partire da questo. **Scarica Allegato**
salva i file.

Se il link indica che il documento non esiste, significa che il documento è scaduto, che è stato
distrutto dopo la lettura, oppure che il link è stato troncato. Chiederne uno nuovo al mittente.

## Accedere e disconnettersi

Quando l'amministratore richiede l'accesso, l'editor manda alla pagina di accesso. L'apertura di
un link non lo richiede mai. Una sessione dura 8 ore, oppure 7 giorni con **Resta connesso per 7
giorni**. Su un computer condiviso, disconnettersi.

Dopo 10 password errate, l'accesso blocca il proprio indirizzo per 15 minuti.

## Buone abitudini

Non usare PrivateBin per archiviare documenti: scadono. Conservarne una copia altrove.

Per le password, preferire una scadenza breve e la distruzione dopo la lettura.

Un file grande richiede una connessione veloce: l'invio deve finire entro un minuto.
