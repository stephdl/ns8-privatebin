# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo. Las personas que comparten
documentos tienen su propia [guía del usuario](user-guide.md). El funcionamiento interno del
módulo se explica en [arquitectura](architecture.md).

Los ejemplos usan la instancia `privatebin1`.

## Instalación

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `privatebin1`. Varias
instancias pueden funcionar en un mismo nodo, cada una con su propio nombre de host.

## Páginas del módulo

**Estado** muestra las imágenes y los volúmenes, con un botón para abrir PrivateBin. Una tarjeta
dice quién puede crear documentos, y aparece un aviso cuando cualquiera en Internet puede
hacerlo, o cuando el dominio de usuarios del inicio de sesión ya no está en el clúster. Una
tarjeta indica el tamaño total de los documentos, no su número, con un botón a la página
Documentos. Otra dice hace cuánto empezó la limpieza diaria de los documentos caducados, o que no
se ha ejecutado, está detenida o ha fallado. Cuando está detenida, aparece un aviso: guarde los
ajustes de nuevo para iniciarla. Hasta la primera limpieza diaria, la hora puede ser la fecha de
instalación, por ejemplo tras un reinicio. La sección de servicios solo lista los servicios con
problemas: los que han fallado, y los detenidos cuando la instancia tiene un host y una ruta.

**Documentos** lista los documentos más recientes con su ID, fecha de creación, caducidad y
tamaño, y permite eliminar uno, véase [Eliminar un documento](#eliminar-un-documento). El servidor no
puede leer el contenido.

**Ajustes** tiene una sección por tema: **Acceso web** (nombre de host y Let's Encrypt), **Quién
puede crear documentos** (redes privadas, inicio de sesión y espera), **Caducidad y tamaño**,
**Opciones del editor**, **Personalización** e **Idiomas**.

## Ajustes

Rellene la página Ajustes, o ejecute `configure-module`. Todos los campos son obligatorios,
excepto `logo`:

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

Lea los ajustes con `api-cli run module/privatebin1/get-configuration`.

| Campo | Valor por defecto | Significado |
| --- | --- | --- |
| `host` | | Nombre de host de la ruta de Traefik, con al menos un punto. HTTPS siempre es obligatorio. |
| `lets_encrypt` | `false` | Solicitar un certificado de Let's Encrypt. |
| `private_creators` | `true` | Solo las redes privadas pueden crear documentos, véase más abajo. |
| `rate_limit` | `30` | Segundos entre dos documentos de la misma dirección, de 10 a 300. Solo se usa cuando la creación está abierta a Internet sin inicio de sesión. Un `0` antiguo se guarda como 30. |
| `ldap_domain` | `""` | Dominio de usuarios cuyos usuarios deben iniciar sesión para crear documentos y comentarios. Vacío para no pedir inicio de sesión. |
| `name` | `PrivateBin` | Nombre del servicio en el título del navegador y en la barra de navegación, hasta 100 caracteres. |
| `notice` | vacío | Banner de texto plano encima del editor, hasta 1000 caracteres. |
| `info` | vacío | Texto del pie de página, se admite HTML, hasta 2000 caracteres. |
| `expire_default` | `1week` | Caducidad seleccionada por defecto. No puede ser más larga que `expire_max`. |
| `expire_max` | `1year` | Caducidad más larga que se ofrece. Las más largas, `never` incluida, se quitan de la lista. |
| `discussion` | `true` | Siempre activado: el editor de PrivateBin no arranca sin discusiones. El valor se ignora. |
| `open_discussion` | `false` | Preseleccionar la opción de discusión. |
| `burn_after_reading_selected` | `false` | Preseleccionar la destrucción tras la lectura. |
| `qrcode` | `true` | Ofrecer un código QR del enlace del documento. |
| `file_upload` | `false` | Permitir adjuntos. Se aceptan varios archivos por documento. |
| `size_limit` | `10` | Tamaño máximo del documento cifrado en MiB, de 1 a 50. |
| `language_selection` | `true` | Mostrar el menú de idiomas. |
| `language_default` | `auto` | Código de idioma como `fr`, o `auto` para el idioma del navegador. |
| `logo` | | PNG o JPEG en Base64 de 512 KB como máximo para la barra de navegación. `""` restaura el logo original, una clave ausente conserva el actual. SVG se rechaza: podría contener scripts. |

Las caducidades son `5min`, `10min`, `1hour`, `1day`, `1week`, `1month`, `1year` y `never`.

Errores de validación: `domain_already_used_in_traefik`, `expire_default_above_max`,
`ldap_domain_unknown`, `logo_invalid_format` y `logo_too_large`.

Al guardar se escriben `conf.php`, los límites de PHP y nginx y el logo a partir de estos
ajustes, y después se reinicia PrivateBin. No se modifica ningún archivo original, así que las
actualizaciones de la imagen siguen siendo seguras. Los ajustes residen en
`state/privatebin/settings.json`, porque el HTML libre del pie de página rompería el archivo de
entorno de systemd.

## Protección contra abusos

PrivateBin no tiene captcha ni filtro de contenido: el servidor no puede leer los documentos. El
módulo protege el disco de las siguientes maneras.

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

### Creación privada

Activada por defecto. Solo los clientes de `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
`fc00::/7` y el loopback pueden crear documentos y comentarios. No tienen espera. Las demás
direcciones reciben "Tu IP no está autorizada para crear contenido". Cualquiera puede abrir un
enlace. Es la opción `[traffic] creators` de PrivateBin.

### Espera entre documentos

Obligatoria cuando cualquiera en Internet puede crear documentos sin iniciar sesión. Tras un
documento o un comentario, la misma dirección espera `rate_limit` segundos. De lo contrario,
PrivateBin responde "Por favor espere N segundos entre cada publicación". Esto frena a un bot que
publica en bucle. No detiene a un bot con muchas direcciones. Es la opción `[traffic] limit` de
PrivateBin.

La espera está desactivada con la creación privada, ya que PrivateBin ya la omite para las redes
privadas. También está desactivada con inicio de sesión, porque los usuarios detrás del mismo NAT
se bloquearían entre sí.

### Inicio de sesión para crear

Desactivado por defecto. Con `ldap_domain` definido, el editor envía al visitante a una página de
inicio de sesión. Crear un documento o publicar un comentario requiere una sesión de un usuario
de ese dominio. Abrir un enlace no pide inicio de sesión, así que un documento se puede seguir
compartiendo con alguien de fuera. Un comentario es una petición como un documento: un lector sin
cuenta puede leer una discusión, pero no responder. La regla de redes privadas se sigue aplicando
además del inicio de sesión.

La página de inicio de sesión está en `/_auth/login`, que también permite cerrar la sesión.

- Una sesión dura 8 horas, o 7 días con **Mantener la sesión durante 7 días**. Sin esa opción,
  la cookie termina al cerrar el navegador.
- La cuenta se vuelve a comprobar en el dominio cada hora, así que un usuario bloqueado o
  eliminado pierde pronto el acceso. Los usuarios ocultos del dominio no pueden iniciar sesión.
- Tras 10 contraseñas erróneas desde una dirección en 15 minutos, el inicio de sesión responde
  429 durante el resto de ese intervalo.
- Cambiar de dominio cierra la sesión de todos.

Las sesiones son cookies firmadas sin estado en el servidor. Cerrar sesión elimina la cookie del
navegador, pero una cookie copiada sigue siendo válida hasta que caduca.

### Dirección del visitante

Traefik sustituye cualquier `X-Forwarded-For` enviado por el cliente. nginx lee esa cabecera desde
la derecha y omite los saltos privados, así que la primera dirección pública es el visitante,
también detrás de proxies de confianza de Traefik. Un proxy frontal con una dirección pública,
como un balanceador de carga en la nube, se ve como el propio visitante.

### Tamaño y duración

El límite de tamaño, la caducidad más larga y una purga diaria mantienen acotado el
almacenamiento. El propio PrivateBin solo purga los documentos caducados cuando alguien crea uno,
así que `privatebin-purge.timer` ejecuta `administration --purge` una vez al día, a una hora
aleatoria dentro de la primera hora.

### CrowdSec

Cuando CrowdSec funciona en el nodo, lee los registros de Traefik. Las pruebas en un nodo
mostraron que bloquea en segundos los escaneos de rutas y los intentos de explotación, pero una
avalancha de creaciones de documentos válidas no activa ningún escenario. No confíe en él contra
el spam.

### Qué contienen los registros

El journal del nodo guarda una línea por cada petición a PrivateBin: la dirección del visitante,
la hora, el navegador y, cuando se abre un documento, su ID. Con inicio de sesión, también guarda
el nombre de usuario y la dirección de cada intento.

El contenido de los documentos nunca está ahí, ni la clave: los navegadores no envían la parte
del enlace que va después de `#`. Pero el journal puede mostrar qué dirección abrió qué
documento, y cuándo. Informe a sus usuarios si sus normas de privacidad lo exigen. Para leer las
líneas, véase [Resolución de problemas](#resolución-de-problemas).

### Eliminar un documento

Abra la página **Documentos** y pegue el enlace del documento en el campo de búsqueda. También
sirven un enlace de borrado, el ID solo, o un enlace reescrito por un filtro de correo como
Outlook Safe Links. Solo se conserva el ID: la clave que va después de `#` se queda en su
navegador. Después, elija **Eliminar** en el menú de la fila. El documento y sus comentarios se
eliminan para todos.

- La página lista los 1000 documentos más recientes. Para encontrar uno más antiguo, pegue su
  enlace o su ID completo.
- PrivateBin debe estar en marcha. Cuando está detenido, la lista se muestra pero **Eliminar**
  está desactivado.
- Un archivo dañado muestra la caducidad **Desconocido**. Se puede eliminar.
- Una eliminación es definitiva. Las copias de seguridad hechas antes todavía contienen el
  documento.

La misma eliminación desde la línea de comandos, con el ID, la parte del enlace entre `?` y `#`:

```sh
api-cli run module/privatebin1/remove-document --data '{"id":"<id>"}'
```

Los comandos de PrivateBin `administration --statistics` y `administration --purge` también
funcionan:

```sh
runagent -m privatebin1 podman exec privatebin-app administration --statistics
```

## Tamaño de subida y Traefik

Los límites de PHP y nginx siguen a `size_limit`, más 2 MiB para los datos que acompañan al
documento. Traefik corta cualquier petición que tarde más de 60 segundos, su tiempo de espera de
lectura por defecto, y un módulo no puede cambiarlo. Un documento de 50 MiB necesita unos
9 Mbit/s de velocidad de subida.

## Copia de seguridad, restauración y clonación

La copia de seguridad contiene `settings.json`, el logo personalizado y el volumen
`privatebin-data`, con los documentos, los comentarios y la sal del servidor. Los demás archivos
se generan de nuevo al restaurar.

La clave de sesión no se guarda: los usuarios vuelven a iniciar sesión tras una restauración o
una clonación. Cuando durante una restauración el dominio de usuarios vuelve después que
PrivateBin, el evento `user-domain-changed` lo vincula de nuevo y reinicia el pod.

Una restauración o una clonación simple conserva el host de origen. Cuando ese host ya se usa en
el clúster, la instancia no obtiene ruta: Estado y Ajustes muestran un aviso, y guardar un nuevo
nombre de host en Ajustes la publica. Un traslado conserva su host y su ruta.

Una restauración, una clonación y un traslado desactivan Let's Encrypt, porque el DNS puede
seguir apuntando al nodo antiguo. Actívelo de nuevo en Ajustes cuando el nombre de host apunte
al nuevo.

## Actualización

Renovate abre las pull requests de actualización de la imagen. Tras una actualización, el módulo
vuelve a escribir su configuración y reinicia PrivateBin. Los documentos y los ajustes se
conservan.

## Desinstalación

```sh
remove-module --no-preserve privatebin1
```

## Resolución de problemas

```sh
runagent -m privatebin1 systemctl --user status privatebin.service privatebin-app.service privatebin-auth.service privatebin-purge.timer
runagent -m privatebin1 cat privatebin/conf.php
journalctl _UID=$(id -u privatebin1)
```

"Tu IP no está autorizada para crear contenido" desde dentro de su red: hay un proxy con una
dirección pública delante de Traefik, o el cliente llega a PrivateBin a través de Internet.
Desactive la creación privada, o configure un inicio de sesión.

Una subida falla al cabo de un rato: la petición tardó más de 60 segundos. Reduzca `size_limit`,
o use una conexión más rápida.

Los inicios de sesión fallan siempre tras una restauración: el dominio de usuarios todavía no ha
vuelto. Vuelve a funcionar cuando el dominio regresa.
