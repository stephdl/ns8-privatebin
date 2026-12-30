# Guía del usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para las personas que comparten texto o archivos con PrivateBin: una contraseña
para un compañero, un registro para un proveedor, un archivo demasiado grande para el correo. Su
administrador le da la dirección, por ejemplo `https://privatebin.example.org/`.

## Cómo mantiene en secreto su texto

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

Su navegador cifra el texto antes de enviarlo, con una clave nueva para cada documento. El
servidor solo guarda el texto cifrado. La clave es la parte del enlace que va después de `#`. Un
navegador nunca envía esa parte al servidor, así que el servidor no puede leer su documento. Su
administrador tampoco.

Por eso también importa el enlace completo. Sin la parte que va después de `#`, nadie puede abrir
el documento y nadie puede recuperarlo para usted. Copie el enlace entero.

Cualquiera que tenga el enlace completo puede leer el documento. Envíelo por un canal de
confianza, o añada una contraseña.

El PrivateBin original usa AES-256-GCM, con una clave derivada mediante PBKDF2 SHA-256 en 100000
iteraciones.

## Crear un documento

1. Abra la dirección. Si su administrador pide inicio de sesión, entre con su cuenta de empresa.
2. Escriba o pegue su texto en el editor.
3. Elija las opciones, véase más abajo.
4. Haga clic en **Crear**.
5. Copie el enlace con **Copiar enlace** y envíelo.

Desde fuera de la red de su empresa, puede aparecer "Tu IP no está autorizada para crear
contenido". Su administrador solo permite la creación desde la red de la empresa: conéctese a
ella, o a su VPN. Abrir un enlace funciona desde cualquier lugar.

## Opciones

**Caducar en**: cuánto tiempo permanece el documento. Pasado ese tiempo, se elimina. Su
administrador elige el valor por defecto y el tiempo más largo.

**Destruir después de leer**: el documento se elimina la primera vez que alguien lo abre. El
lector ve "Este mensaje secreto sólo se puede mostrar una vez" y confirma antes de que se
muestre. Úselo para una contraseña: si el lector no puede abrirlo, otra persona lo abrió antes.

**Contraseña (recomendado)**: el lector debe escribirla, además de tener el enlace. Envíe la
contraseña por un canal distinto al del enlace, por ejemplo el enlace por correo y la contraseña
por teléfono.

**Discusión abierta**: los lectores pueden añadir comentarios debajo del documento. Los
comentarios se cifran con la misma clave.

**Formato**: texto sin formato, código fuente con colores, o Markdown.

**Adjuntar archivo**: cuando su administrador lo permite, añada archivos. También puede arrastrar
un archivo a la página, o pegar una imagen. Los archivos se cifran como el texto. El límite de
tamaño cubre el documento entero.

**Código QR**: muestra el enlace como un código, para abrirlo en un teléfono.

## Abrir un documento

Haga clic en el enlace. Si el documento tiene contraseña, escríbala. **Texto sin formato**
muestra solo el texto, para copiarlo. **Clonar** empieza un documento nuevo a partir de este.
**Descargar adjunto** guarda los archivos.

Si el enlace dice que el documento no existe, es que ha caducado, se ha destruido tras la
lectura o el enlace está cortado. Pida uno nuevo al remitente.

## Iniciar y cerrar sesión

Cuando su administrador pide inicio de sesión, el editor le envía a la página de inicio de
sesión. Abrir un enlace nunca lo necesita. Una sesión dura 8 horas, o 7 días con **Mantener la
sesión durante 7 días**. Cierre la sesión en un ordenador compartido.

Tras 10 contraseñas erróneas, el inicio de sesión bloquea su dirección durante 15 minutos.

## Buenas prácticas

No use PrivateBin para guardar documentos: caducan. Conserve una copia en otro sitio.

Para las contraseñas, prefiera una caducidad corta y la destrucción tras la lectura.

Un archivo grande necesita una conexión rápida: el envío debe terminar en menos de un minuto.
