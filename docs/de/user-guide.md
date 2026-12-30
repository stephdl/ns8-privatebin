# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für alle, die Texte oder Dateien mit PrivateBin teilen: ein Passwort für
eine Kollegin, ein Protokoll für einen Lieferanten, eine Datei, die für eine E-Mail zu groß
ist. Ihr Administrator nennt Ihnen die Adresse, zum Beispiel
`https://privatebin.example.org/`.

## Wie Ihr Text geheim bleibt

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

Ihr Browser verschlüsselt den Text, bevor dieser ihn verlässt, mit einem neuen Schlüssel für
jedes Dokument. Der Server speichert nur den verschlüsselten Text. Der Schlüssel ist der Teil
des Links nach `#`. Ein Browser sendet diesen Teil nie an den Server, daher kann der Server
Ihr Dokument nicht lesen. Ihr Administrator kann es auch nicht.

Deshalb ist auch der vollständige Link wichtig. Ohne den Teil nach `#` kann niemand das
Dokument öffnen, und niemand kann es für Sie zurückholen. Kopieren Sie den ganzen Link.

Jeder, der den vollständigen Link hat, kann das Dokument lesen. Senden Sie ihn über einen
Kanal, dem Sie vertrauen, oder fügen Sie ein Passwort hinzu.

Das ursprüngliche PrivateBin verwendet AES-256-GCM, mit einem Schlüssel, der durch PBKDF2
SHA-256 über 100000 Runden abgeleitet wird.

## Ein Dokument erstellen

1. Öffnen Sie die Adresse. Wenn Ihr Administrator eine Anmeldung verlangt, melden Sie sich mit
   Ihrem Firmenkonto an.
2. Geben Sie Ihren Text im Editor ein oder fügen Sie ihn ein.
3. Wählen Sie die Optionen, siehe unten.
4. Klicken Sie auf **Erstellen**.
5. Kopieren Sie den Link mit **Verknüpfung kopieren** und senden Sie ihn.

Von außerhalb Ihres Firmennetzes erhalten Sie möglicherweise die Meldung "Deine IP ist nicht
berechtigt, Texte zu erstellen.". Ihr Administrator erlaubt das Erstellen nur aus dem
Firmennetz: Verbinden Sie sich mit diesem Netz oder mit seinem VPN. Das Öffnen eines Links
funktioniert von überall.

## Optionen

**Ablaufzeit**: wie lange das Dokument bestehen bleibt. Danach wird es gelöscht. Ihr
Administrator wählt den Standardwert und die längste Zeit.

**Nach dem Lesen löschen**: Das Dokument wird gelöscht, sobald jemand es zum ersten Mal öffnet.
Der Leser sieht "Texte des "Einmal"-Typs können nach dem Öffnen nur einmal angezeigt werden.
Möchtest Du ihn jetzt einsehen?" und bestätigt, bevor der Inhalt angezeigt wird. Verwenden Sie
diese Option für ein Passwort: Wenn der Leser das Dokument nicht öffnen kann, hat jemand
anderes es zuerst geöffnet.

**Passwort (empfohlen)**: Der Leser muss es zusätzlich zum Link eingeben. Senden Sie das
Passwort über einen anderen Kanal als den Link, zum Beispiel den Link per E-Mail und das
Passwort per Telefon.

**Kommentare aktivieren**: Leser können unter dem Dokument Kommentare hinzufügen. Kommentare
werden mit demselben Schlüssel verschlüsselt.

**Format**: Nur Text, Quellcode mit Farben oder Markdown.

**Datei anhängen**: Wenn Ihr Administrator es erlaubt, fügen Sie Dateien hinzu. Sie können
auch eine Datei auf die Seite ziehen oder ein Bild einfügen. Die Dateien werden wie der Text
verschlüsselt. Das Größenlimit gilt für das gesamte Dokument.

**QR code**: zeigt den Link als Code an, um ihn auf einem Telefon zu öffnen.

## Ein Dokument öffnen

Klicken Sie auf den Link. Wenn das Dokument ein Passwort hat, geben Sie es ein.
**Reiner Text** zeigt nur den Text an, um ihn zu kopieren. **Klonen** beginnt ein neues
Dokument auf Basis dieses Dokuments. **Anhang herunterladen** speichert die Dateien.

Wenn der Link meldet, dass das Dokument nicht existiert, ist es abgelaufen, wurde nach dem
Lesen gelöscht oder der Link wurde abgeschnitten. Bitten Sie den Absender um einen neuen.

## An- und Abmelden

Wenn Ihr Administrator eine Anmeldung verlangt, leitet der Editor Sie zur Anmeldeseite. Das
Öffnen eines Links erfordert nie eine Anmeldung. Eine Sitzung dauert 8 Stunden, oder 7 Tage
mit **7 Tage angemeldet bleiben**. Melden Sie sich auf einem gemeinsam genutzten Computer ab.

Nach 10 falschen Passwörtern sperrt die Anmeldung Ihre Adresse für 15 Minuten.

## Gute Gewohnheiten

Verwenden Sie PrivateBin nicht, um Dokumente aufzubewahren: Sie laufen ab. Behalten Sie eine
Kopie an einem anderen Ort.

Wählen Sie für Passwörter lieber eine kurze Ablaufzeit und das Löschen nach dem Lesen.

Eine große Datei braucht eine schnelle Verbindung: Der Upload muss innerhalb einer Minute
abgeschlossen sein.
