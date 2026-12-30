# ns8-privatebin

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

[PrivateBin](https://privatebin.info/) para [NethServer 8](https://github.com/NethServer/ns8-core).
Comparta texto y archivos con cifrado de extremo a extremo. El navegador cifra cada documento
antes de enviarlo, y el servidor nunca ve su contenido.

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

El módulo ejecuta la imagen oficial `privatebin/nginx-fpm-alpine` en un pod rootless, con un
sistema de archivos raíz de solo lectura. No necesita base de datos: los documentos son archivos
en el volumen `privatebin-data`.

Por defecto, solo sus redes privadas pueden crear documentos. Cualquiera puede abrir un enlace,
así que se puede compartir un documento con alguien de fuera. Un dominio de usuarios es
opcional, para pedir inicio de sesión antes de crear documentos.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): para el administrador de NS8. Instalación,
  ajustes, protección contra abusos, inicio de sesión, copia de seguridad, resolución de
  problemas.
- [Guía del usuario](docs/es/user-guide.md): para las personas que comparten. Crear un documento,
  caducidad, destrucción tras la lectura, contraseña, adjuntos, por qué el enlace contiene la
  clave.
- [Arquitectura](docs/es/architecture.md): contenedores, cifrado, sidecar de inicio de sesión, red,
  copia de seguridad y acciones.

## Inicio rápido

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `privatebin1`. Después,
rellene la página Ajustes. Desde la línea de comandos, `configure-module` necesita todos los
campos excepto `logo`: consulte la [guía del administrador](docs/es/admin-guide.md#ajustes).

Let's Encrypt necesita un nombre de dominio público válido para `host`, que apunte al nodo. Abra
`https://privatebin.example.org/` desde su red y cree un primer documento.

## Limitaciones conocidas

- PrivateBin no tiene captcha ni filtro de contenido: el servidor no puede leer los documentos.
- Sin inicio de sesión y con la creación abierta a Internet, solo una espera por dirección frena
  el spam. Un bot con muchas direcciones no se detiene.
- Traefik corta una petición a los 60 segundos. Un documento de 50 MiB necesita unos 9 Mbit/s
  de velocidad de subida.
- Las sesiones de inicio de sesión son cookies firmadas. Cerrar sesión elimina la cookie del
  navegador, pero una cookie copiada sigue siendo válida hasta que caduca.
- Las discusiones permanecen activadas: el editor de PrivateBin no arranca sin ellas.

## Pruebas

Las pruebas de Robot Framework de [tests/](tests/) se ejecutan en un nodo NS8, en uno de dos
escenarios:

- `install` instala la imagen que se prueba en un nodo limpio.
- `update` instala la versión publicada en el forge de stephdl y después la actualiza a la
  imagen que se prueba.

Ambos comprueban los ajustes, la espera, la regla de redes privadas, los límites de tamaño, el
logo, un documento guardado que sobrevive a la actualización, el inicio de sesión con un dominio
OpenLDAP de prueba, la protección contra fuerza bruta y el temporizador de purga. La CI ejecuta
ambos escenarios. `test-module.sh` ejecuta `install`:

```sh
./test-module.sh <leader address> ghcr.io/stephdl/privatebin:latest
```

Las pruebas unitarias solo necesitan podman. Se ejecutan en un contenedor y no cambian nada en
el árbol de fuentes:

```sh
tests/unit/run.sh
```

Cubren las reglas de acceso, las sesiones, la comprobación de la cuenta y la protección contra
fuerza bruta del servidor de inicio de sesión, sobre la imagen de Python de su Containerfile.
También ejecutan la configuración generada y la validación de los ajustes con Python 3.11 y
3.13, las versiones del núcleo de NS8. Y comprueban qué servicios lista la página Estado, qué
dice su tarjeta de limpieza y cómo lee la página Documentos un enlace pegado, con la versión de
Node de `build-images.sh`.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil y euskera, en `ui/public/i18n/<lang>/translation.json`. Este README y las páginas de
`docs/` están traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y
`docs/<lang>/`.
