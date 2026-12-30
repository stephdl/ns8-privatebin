# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-privatebin. Pour l'usage quotidien du module, voir le
[guide de l'administrateur](admin-guide.md).

## Réseau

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

Le core attribue un port TCP. Le pod publie nginx sur `127.0.0.1` du nœud avec ce port, derrière
Traefik. Traefik force HTTPS.

Le pod utilise le réseau pasta. Avec un domaine utilisateur, pasta redirige uniquement le port
ldapproxy de ce domaine vers la boucle locale du nœud (`pasta:-T,<port>`). PrivateBin ne peut pas
atteindre les autres services de la boucle locale du nœud. Sans domaine, le pod n'a aucun port
redirigé.

## Composants

| Conteneur | Image | Rôle |
| --- | --- | --- |
| `privatebin-app` | `docker.io/privatebin/nginx-fpm-alpine` | PrivateBin, nginx et PHP-FPM, racine en lecture seule |
| `privatebin-auth` | `ghcr.io/stephdl/privatebin-auth`, construite à partir de [auth-app/](../../auth-app/) | pages de connexion et vérification des sessions, Python, racine en lecture seule |

`privatebin-auth` fonctionne toujours. Sans domaine, nginx ne l'interroge pas.

### Unités systemd

`privatebin.service` crée le pod et démarre les deux conteneurs. `privatebin-purge.timer` exécute
`privatebin-purge.service` chaque jour, avec un délai aléatoire d'une heure au maximum. Il lance
`administration --purge` dans `privatebin-app`, uniquement quand ce dernier fonctionne.

### Fichiers

`privatebin-config` écrit ces fichiers à partir de `state/privatebin/settings.json`, à chaque
configuration et à chaque mise à jour :

| Fichier | Monté comme | Contenu |
| --- | --- | --- |
| `privatebin/conf.php` | `/srv/cfg/conf.php` | paramètres de PrivateBin, modèle `bootstrap5` |
| `privatebin/php.ini` | PHP `conf.d/99-ns8.ini` | limites d'envoi et de mémoire |
| `privatebin/nginx.conf` | nginx `server.d/90-ns8.conf` | taille du corps, adresse du visiteur, règles de connexion |
| `privatebin/icon.svg` | `/var/www/img/icon.svg` | logo personnalisé, un PNG ou JPEG dans un SVG |
| `privatebin/session.env` | `privatebin-auth` env | clé qui signe les sessions |
| `discovery_ldap.env`, `pod.env` | `privatebin-auth` env, pod | adresse et identifiants de liaison ldapproxy, réseau du pod |

Les documents, les commentaires et le sel du serveur sont dans le volume `privatebin-data`, monté
sur `/srv/data`.

## Chiffrement

PrivateBin chiffre dans le navigateur. Le module n'y ajoute rien et n'y change rien.

```mermaid
flowchart LR
    T["text and files"] --> E["AES-256-GCM<br/>random key"]
    E --> C["encrypted document"] --> S[("privatebin-data")]
    E --> K["key"] --> U["link: https://host/?ID#key"]
```

La clé reste dans la partie du lien située après `#`, que les navigateurs n'envoient pas. Le
serveur ne stocke que le document chiffré. Un mot de passe, quand il est défini, est intégré à la
dérivation de la clé, PBKDF2 SHA-256 sur 100000 itérations. Ces informations viennent du projet
PrivateBin d'origine, `js/privatebin.js`.

## Connexion

nginx décide d'après l'URL, pas d'après le corps chiffré :

- `GET /?ID` : ouverture d'un document, toujours autorisée.
- `GET /` sans argument : l'éditeur, exige une session.
- Toute autre méthode sur `/index.php` : un nouveau document ou un commentaire, exige une
  session.

Dans ces cas, nginx interroge `privatebin-auth` avec `auth_request`. Un navigateur sans session
est redirigé vers `/_auth/login`. Un script reçoit 401.

`privatebin-auth` vérifie le mot de passe par une liaison (bind) au domaine, à travers ldapproxy.
Il délivre un cookie signé : 8 heures, ou 7 jours avec « Rester connecté pendant 7 jours ». Il
vérifie à nouveau le compte toutes les heures et conserve la dernière réponse tant que le domaine
est injoignable. Les utilisateurs masqués du domaine sont refusés. Après 10 échecs depuis une
même adresse en 15 minutes, il répond 429.

Un nouveau domaine supprime `session.env`. Toutes les sessions se terminent donc. Un clonage le
supprime aussi. La copie n'accepte donc pas les sessions de sa source.

## Adresse du visiteur

nginx fait confiance à `X-Forwarded-For` venant des réseaux privés, le lit à partir de la droite
avec `real_ip_recursive`, et donne à PHP la première adresse publique. PrivateBin l'utilise pour
les réseaux `creators` et pour le délai.

## Sauvegarde et restauration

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

La sauvegarde contient `state/privatebin/settings.json`, `state/privatebin/icon.svg` et le volume
`privatebin-data`. Les autres fichiers sont régénérés. La clé de session est exclue.

`restore-module` recopie le nom d'hôte et le réglage Let's Encrypt, lit `settings.json` par-dessus
les valeurs par défaut, puis exécute `configure-module`. Si le nom d'hôte est déjà utilisé sur le
cluster, il écrit seulement les fichiers et laisse l'instance sans route.

`clone-module` sans `replace` écrit les fichiers et s'arrête : le clone n'a pas de route tant
qu'il n'a pas reçu un nouveau nom d'hôte. Avec `replace`, un déplacement, il exécute
`configure-module` avec le même nom d'hôte.

L'événement `user-domain-changed` lie à nouveau le domaine, écrit le port ldapproxy et redémarre
le pod. Il couvre le cas d'un domaine qui revient après PrivateBin lors d'une restauration.

## Mise à jour

`update-module.d/20restart` transforme un ancien `rate_limit` de `0` en `30`, écrit à nouveau les
fichiers et redémarre le pod. Un module jamais configuré est laissé tel quel.

## Actions

| Action | Effet |
| --- | --- |
| `configure-module` | valide, enregistre les paramètres et le logo, lie le domaine, écrit les fichiers, définit la route, redémarre |
| `get-configuration` | lit les paramètres, avec les domaines utilisateur et la présence d'un logo |
| `get-health` | lit l'espace disque utilisé par `privatebin-data` et l'état du nettoyage quotidien |
| `search-documents` | liste les 1000 documents les plus récents, ou en recherche un par son ID complet |
| `remove-document` | supprime un document et ses commentaires |
| `clone-module`, `restore-module` | copie et restauration |
| `destroy-module` | rien à nettoyer, le core supprime la route |

`get-health` renvoie `null` pour une partie qu'il ne peut pas lire, et l'autre partie conserve sa
valeur. La taille est mesurée même quand PrivateBin est arrêté, y compris sur un disque
supplémentaire. Après un redémarrage de la session utilisateur et avant le premier nettoyage,
`last_run` peut afficher la date d'installation au lieu de 0.

`search-documents` lit les fichiers de `privatebin-data` et ne demande jamais un document à
PrivateBin. Un document à détruire après lecture survit donc à un listage. Il fonctionne quand
PrivateBin est arrêté, et le signale avec `running` à false. Un document a `readable` à false
quand ses dates ne peuvent pas être lues dans les 64 Ko du début de son fichier.
`remove-document` exécute `administration --delete` dans le conteneur. PrivateBin doit donc
fonctionner. Le core conserve la sortie d'une tâche pendant 8 heures, et son entrée, avec l'ID,
dans le journal d'audit.
