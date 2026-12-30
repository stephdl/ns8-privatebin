# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-privatebin por dentro. Para el uso diario del módulo, consulte la
[guía del administrador](admin-guide.md).

## Red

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

El núcleo asigna un puerto TCP. El pod publica nginx en `127.0.0.1` del nodo con él, detrás de
Traefik. Traefik obliga a usar HTTPS.

El pod usa la red pasta. Con un dominio de usuarios, pasta solo reenvía el puerto de ldapproxy
de ese dominio al loopback del nodo (`pasta:-T,<port>`). PrivateBin no puede llegar a los demás
servicios del loopback del nodo. Sin dominio, el pod no tiene ningún puerto reenviado.

## Componentes

| Contenedor | Imagen | Función |
| --- | --- | --- |
| `privatebin-app` | `docker.io/privatebin/nginx-fpm-alpine` | PrivateBin, nginx y PHP-FPM, raíz de solo lectura |
| `privatebin-auth` | `ghcr.io/stephdl/privatebin-auth`, construida a partir de [auth-app/](../../auth-app/) | páginas de inicio de sesión y comprobación de sesión, Python, raíz de solo lectura |

`privatebin-auth` funciona siempre. Sin dominio, nginx no le consulta.

### Unidades de systemd

`privatebin.service` crea el pod y arranca los dos contenedores. `privatebin-purge.timer` ejecuta
`privatebin-purge.service` a diario, con un retraso aleatorio de hasta una hora. Este ejecuta
`administration --purge` en `privatebin-app`, solo mientras está en marcha.

### Archivos

`privatebin-config` escribe estos archivos a partir de `state/privatebin/settings.json`, en cada
configuración y actualización:

| Archivo | Montado como | Contiene |
| --- | --- | --- |
| `privatebin/conf.php` | `/srv/cfg/conf.php` | ajustes de PrivateBin, plantilla `bootstrap5` |
| `privatebin/php.ini` | PHP `conf.d/99-ns8.ini` | límites de subida y de memoria |
| `privatebin/nginx.conf` | nginx `server.d/90-ns8.conf` | tamaño del cuerpo, dirección del visitante, reglas de inicio de sesión |
| `privatebin/icon.svg` | `/var/www/img/icon.svg` | logo personalizado, un PNG o JPEG dentro de un SVG |
| `privatebin/session.env` | entorno de `privatebin-auth` | clave que firma las sesiones |
| `discovery_ldap.env`, `pod.env` | entorno de `privatebin-auth`, pod | dirección y bind de ldapproxy, red del pod |

Los documentos, los comentarios y la sal del servidor están en el volumen `privatebin-data`,
montado en `/srv/data`.

## Cifrado

PrivateBin cifra en el navegador. El módulo no le añade nada ni cambia nada.

```mermaid
flowchart LR
    T["text and files"] --> E["AES-256-GCM<br/>random key"]
    E --> C["encrypted document"] --> S[("privatebin-data")]
    E --> K["key"] --> U["link: https://host/?ID#key"]
```

La clave permanece en la parte del enlace que va después de `#`, que los navegadores no envían.
El servidor solo guarda el documento cifrado. La contraseña, cuando se define, se mezcla en la
derivación de la clave, PBKDF2 SHA-256 en 100000 iteraciones. Estos datos proceden del
PrivateBin original, `js/privatebin.js`.

## Inicio de sesión

nginx decide según la URL, no según el cuerpo cifrado:

- `GET /?ID`: abrir un documento, siempre permitido.
- `GET /` sin argumentos: el editor, requiere una sesión.
- Cualquier otro método sobre `/index.php`: un documento nuevo o un comentario, requiere una
  sesión.

Para estos casos, nginx consulta a `privatebin-auth` con `auth_request`. Un navegador sin sesión
recibe una redirección a `/_auth/login`. Un script recibe 401.

`privatebin-auth` comprueba la contraseña con un bind al dominio, a través de ldapproxy. Entrega
una cookie firmada: 8 horas, o 7 días con "Mantener la sesión durante 7 días". Vuelve a comprobar
la cuenta cada hora y conserva la última respuesta mientras el dominio no está disponible. Los
usuarios ocultos del dominio se rechazan. Tras 10 fallos desde una dirección en 15 minutos,
responde 429.

Un dominio nuevo elimina `session.env`, así que todas las sesiones terminan. Una clonación
también lo elimina, así que la copia no acepta las sesiones de su origen.

## Dirección del visitante

nginx confía en `X-Forwarded-For` de las redes privadas, lo lee desde la derecha con
`real_ip_recursive` y entrega a PHP la primera dirección pública. PrivateBin la usa para las
redes `creators` y para la espera.

## Copia de seguridad y restauración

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

La copia de seguridad contiene `state/privatebin/settings.json`, `state/privatebin/icon.svg` y el
volumen `privatebin-data`. Los demás archivos se generan de nuevo. La clave de sesión queda
fuera.

`restore-module` vuelve a copiar el host y Let's Encrypt, aplica `settings.json` sobre los
valores por defecto y ejecuta `configure-module`. Si el host ya se usa en el clúster, solo escribe los
archivos y deja la instancia sin ruta.

`clone-module` sin `replace` escribe los archivos y se detiene: el clon no tiene ruta hasta que
recibe un nombre de host nuevo. Con `replace`, un traslado, ejecuta `configure-module` con el
mismo host.

El evento `user-domain-changed` vincula el dominio de nuevo, escribe el puerto de ldapproxy y
reinicia el pod. Cubre el caso de un dominio que vuelve después que PrivateBin durante una
restauración.

## Actualización

`update-module.d/20restart` convierte un `rate_limit` antiguo de `0` en `30`, vuelve a escribir
los archivos y reinicia el pod. Un módulo que nunca se ha configurado no se toca.

## Acciones

| Acción | Qué hace |
| --- | --- |
| `configure-module` | valida, guarda los ajustes y el logo, vincula el dominio, escribe los archivos, define la ruta, reinicia |
| `get-configuration` | lee los ajustes, con los dominios de usuarios y si hay un logo definido |
| `get-health` | lee el uso de disco de `privatebin-data` y el estado de la limpieza diaria |
| `search-documents` | lista los 1000 documentos más recientes, o busca uno por su ID completo |
| `remove-document` | elimina un documento y sus comentarios |
| `clone-module`, `restore-module` | copia y restauración |
| `destroy-module` | nada que limpiar, el núcleo elimina la ruta |

`get-health` devuelve `null` para la parte que no puede leer, y la otra parte conserva su valor.
El tamaño se mide también mientras PrivateBin está detenido, y también en un disco adicional.
Tras un reinicio de la sesión del usuario y antes de la primera limpieza, `last_run` puede
mostrar la fecha de instalación en lugar de 0.

`search-documents` lee los archivos de `privatebin-data` y nunca pide un documento a PrivateBin,
así que un documento que se destruye tras la lectura sobrevive a un listado. Funciona mientras
PrivateBin está detenido, y lo indica con `running` en false. Un documento tiene `readable` en
false cuando sus fechas no se pueden leer en los primeros 64 KB de su archivo. `remove-document`
ejecuta `administration --delete` en el contenedor, así que PrivateBin debe estar en marcha. El
núcleo conserva la salida de una tarea durante 8 horas, y su entrada, con el ID, en el registro
de auditoría.
