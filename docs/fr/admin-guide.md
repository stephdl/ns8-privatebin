# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui exploite le module. Les personnes qui partagent des
documents ont leur propre [guide de l'utilisateur](user-guide.md). Le fonctionnement interne du
module est décrit dans [architecture](architecture.md).

Les exemples utilisent l'instance `privatebin1`.

## Installation

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

La sortie de la commande renvoie le nom de l'instance, par exemple `privatebin1`. Plusieurs
instances peuvent fonctionner sur un même nœud, chacune avec son propre nom d'hôte.

## Pages du module

**État** affiche les images et les volumes, avec un bouton pour ouvrir PrivateBin. Une carte
indique qui peut créer des documents. Un avertissement apparaît quand n'importe qui sur Internet
peut le faire, ou quand le domaine utilisateur de la connexion n'est plus sur le cluster. Une
carte donne la taille totale des documents, pas leur nombre, avec un bouton vers la page
Documents. Une autre indique depuis combien de temps le nettoyage quotidien des documents expirés
a démarré, ou qu'il n'a pas été exécuté, qu'il est arrêté ou qu'il a échoué. Quand il est arrêté,
un avertissement apparaît : enregistrez à nouveau les paramètres pour le démarrer. Jusqu'au
premier nettoyage quotidien, l'heure affichée peut être la date d'installation, par exemple après
un redémarrage de la machine. La section des services liste uniquement les services en
difficulté : les services en échec, et les services arrêtés quand l'instance a un nom d'hôte et
une route.

**Documents** liste les documents les plus récents avec leur ID, leur date de création, leur date
d'expiration et leur taille, et permet d'en supprimer un, voir
[Supprimer un document](#supprimer-un-document). Le serveur ne peut pas lire le contenu.

**Paramètres** a une section par sujet : **Accès web** (nom d'hôte et Let's Encrypt), **Qui peut
créer des documents** (réseaux privés, connexion et délai), **Expiration et taille**, **Options
de l'éditeur**, **Personnalisation** et **Langues**.

## Paramètres

Remplissez la page Paramètres, ou exécutez `configure-module`. Tous les champs sont obligatoires,
sauf `logo` :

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

Lisez les paramètres avec `api-cli run module/privatebin1/get-configuration`.

| Champ | Valeur par défaut | Signification |
| --- | --- | --- |
| `host` | | Nom d'hôte de la route Traefik, avec au moins un point. HTTPS est toujours forcé. |
| `lets_encrypt` | `false` | Demander un certificat Let's Encrypt. |
| `private_creators` | `true` | Seuls les réseaux privés peuvent créer des documents, voir ci-dessous. |
| `rate_limit` | `30` | Secondes entre deux documents d'une même adresse, de 10 à 300. Utilisé uniquement quand la création est ouverte à Internet sans connexion. Un ancien `0` est enregistré comme 30. |
| `ldap_domain` | `""` | Domaine utilisateur dont les utilisateurs doivent se connecter pour créer des documents et des commentaires. Vide pour aucune connexion. |
| `name` | `PrivateBin` | Nom du service dans le titre du navigateur et la barre de navigation, 100 caractères au maximum. |
| `notice` | vide | Bandeau en texte brut au-dessus de l'éditeur, 1000 caractères au maximum. |
| `info` | vide | Texte du pied de page, HTML autorisé, 2000 caractères au maximum. |
| `expire_default` | `1week` | Expiration sélectionnée par défaut. Elle ne peut pas dépasser `expire_max`. |
| `expire_max` | `1year` | Expiration la plus longue proposée. Les durées plus longues, `never` comprise, sont retirées de la liste. |
| `discussion` | `true` | Toujours activé : l'éditeur de PrivateBin ne démarre pas sans les discussions. La valeur est ignorée. |
| `open_discussion` | `false` | Présélectionner l'option de discussion. |
| `burn_after_reading_selected` | `false` | Présélectionner la destruction après lecture. |
| `qrcode` | `true` | Proposer un QR code du lien du document. |
| `file_upload` | `false` | Autoriser les pièces jointes. Plusieurs fichiers par document sont acceptés. |
| `size_limit` | `10` | Taille maximale d'un document chiffré en Mio, de 1 à 50. |
| `language_selection` | `true` | Afficher le menu des langues. |
| `language_default` | `auto` | Code de langue comme `fr`, ou `auto` pour la langue du navigateur. |
| `logo` | | PNG ou JPEG en Base64 de 512 Ko au maximum pour la barre de navigation. `""` rétablit le logo d'origine. Une clé absente conserve le logo actuel. SVG est refusé : il pourrait contenir des scripts. |

Les expirations sont `5min`, `10min`, `1hour`, `1day`, `1week`, `1month`, `1year` et `never`.

Erreurs de validation : `domain_already_used_in_traefik`, `expire_default_above_max`,
`ldap_domain_unknown`, `logo_invalid_format` et `logo_too_large`.

L'enregistrement écrit `conf.php`, les limites de PHP et de nginx et le logo à partir de ces
paramètres, puis redémarre PrivateBin. Aucun fichier du projet d'origine n'est modifié. Les mises
à jour de l'image restent donc sûres. Les paramètres sont stockés dans
`state/privatebin/settings.json`, car du HTML libre dans le pied de page casserait le fichier
d'environnement systemd.

## Protection contre les abus

PrivateBin n'a ni captcha ni filtre de contenu : le serveur ne peut pas lire les documents. Le
module protège le disque des façons suivantes.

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

### Création privée

Activée par défaut. Seuls les clients de `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
`fc00::/7` et de la boucle locale peuvent créer des documents et des commentaires. Ils n'ont
aucun délai. Les autres adresses reçoivent « Votre adresse IP n'est pas autorisée à créer des
documents ». Tout le monde peut quand même ouvrir un lien. Il s'agit de l'option PrivateBin
`[traffic] creators`.

### Délai entre les documents

Obligatoire quand n'importe qui sur Internet peut créer des documents sans connexion. Après un
document ou un commentaire, la même adresse attend `rate_limit` secondes, sinon PrivateBin répond
« Merci d'attendre N secondes entre chaque publication ». Cela ralentit un bot qui publie en
boucle. Cela n'arrête pas un bot qui dispose de nombreuses adresses. Il s'agit de l'option
PrivateBin `[traffic] limit`.

Le délai est désactivé avec la création privée, car PrivateBin l'ignore déjà pour les réseaux
privés. Il est aussi désactivé avec la connexion, car les utilisateurs derrière le même NAT se
bloqueraient entre eux.

### Connexion pour créer

Désactivée par défaut. Quand `ldap_domain` est défini, l'éditeur envoie le visiteur vers une page
de connexion. La création d'un document ou la publication d'un commentaire demande une session
d'un utilisateur de ce domaine. L'ouverture d'un lien ne demande aucune connexion. Un document
peut donc toujours être partagé avec une personne extérieure. Un commentaire est une requête au
même titre qu'un document : un lecteur sans compte peut lire une discussion, mais pas y répondre.
La règle des réseaux privés s'applique toujours en plus de la connexion.

La page de connexion se trouve sous `/_auth/login`, qui permet aussi de se déconnecter.

- Une session dure 8 heures, ou 7 jours avec **Rester connecté pendant 7 jours**. Sans cette
  option, le cookie disparaît à la fermeture du navigateur.
- Le compte est vérifié à nouveau dans le domaine toutes les heures. Un utilisateur verrouillé ou
  supprimé perd donc rapidement l'accès. Les utilisateurs masqués du domaine ne peuvent pas se
  connecter.
- Après 10 mots de passe erronés depuis une même adresse en 15 minutes, la connexion répond 429
  pendant le reste de cette période.
- Un changement de domaine déconnecte tout le monde.

Les sessions sont des cookies signés, sans état côté serveur. La déconnexion retire le cookie du
navigateur, mais un cookie copié reste valide jusqu'à son expiration.

### Adresse du visiteur

Traefik remplace tout `X-Forwarded-For` envoyé par le client. nginx lit cet en-tête à partir de
la droite et ignore les sauts privés. La première adresse publique est donc celle du visiteur, y
compris derrière des proxys de confiance de Traefik. Un proxy frontal avec une adresse publique,
comme un répartiteur de charge dans le cloud, est vu comme le visiteur lui-même.

### Taille et durée de vie

La taille maximale, l'expiration la plus longue et une purge quotidienne limitent l'espace
occupé. PrivateBin lui-même ne purge les documents expirés que lorsque quelqu'un en crée un.
C'est pourquoi `privatebin-purge.timer` exécute `administration --purge` une fois par jour, à un
moment aléatoire de la première heure.

### CrowdSec

Quand CrowdSec fonctionne sur le nœud, il lit les journaux de Traefik. Des tests sur un nœud ont
montré qu'il bannit en quelques secondes les balayages de chemins et les tentatives
d'exploitation, mais qu'un flot de créations de documents valides ne déclenche aucun scénario. Ne
comptez pas sur lui contre le spam.

### Contenu des journaux

Le journal du nœud conserve une ligne pour chaque requête vers PrivateBin : l'adresse du
visiteur, l'heure, le navigateur et, à l'ouverture d'un document, son ID. Avec la connexion, il
conserve aussi le nom d'utilisateur et l'adresse de chaque tentative.

Ni le contenu des documents ni la clé n'y figurent jamais : les navigateurs n'envoient pas la
partie du lien située après `#`. Mais le journal peut montrer quelle adresse a ouvert quel
document, et quand. Informez vos utilisateurs si vos règles de confidentialité l'exigent. Pour
lire ces lignes, voir [Dépannage](#dépannage).

### Supprimer un document

Ouvrez la page **Documents** et collez le lien du document dans le champ de recherche. Un lien de
suppression, l'ID seul, ou un lien réécrit par un filtre de messagerie comme Outlook Safe Links
fonctionnent aussi. Seul l'ID est conservé : la clé après `#` reste dans votre navigateur.
Choisissez ensuite **Supprimer** dans le menu de la ligne. Le document et ses commentaires sont
supprimés pour tout le monde.

- La page liste les 1000 documents les plus récents. Pour en trouver un plus ancien, collez son
  lien ou son ID complet.
- PrivateBin doit fonctionner. Quand il est arrêté, la liste s'affiche mais **Supprimer** est
  désactivé.
- Un fichier endommagé affiche l'expiration **Inconnu**. Il peut être supprimé.
- Une suppression est définitive. Les sauvegardes faites avant contiennent toujours le document.

La même suppression en ligne de commande, avec l'ID, la partie du lien située entre `?` et `#` :

```sh
api-cli run module/privatebin1/remove-document --data '{"id":"<id>"}'
```

Les commandes PrivateBin `administration --statistics` et `administration --purge` fonctionnent
aussi :

```sh
runagent -m privatebin1 podman exec privatebin-app administration --statistics
```

## Taille des envois et Traefik

Les limites de PHP et de nginx suivent `size_limit`, plus 2 Mio pour les données qui entourent le
document. Traefik coupe toute requête qui dure plus de 60 secondes. C'est son délai de lecture
par défaut, et un module ne peut pas le modifier. Un document de 50 Mio demande un débit d'envoi
d'environ 9 Mbit/s.

## Sauvegarde, restauration et clonage

La sauvegarde contient `settings.json`, le logo personnalisé et le volume `privatebin-data`, avec
les documents, les commentaires et le sel du serveur. Les autres fichiers sont régénérés à la
restauration.

La clé de session n'est pas sauvegardée : les utilisateurs se reconnectent après une restauration
ou un clonage. Quand le domaine utilisateur revient après PrivateBin lors d'une restauration,
l'événement `user-domain-changed` le lie à nouveau et redémarre le pod.

Une restauration ou un simple clonage conserve le nom d'hôte de la source. Quand ce nom d'hôte
est déjà utilisé sur le cluster, l'instance n'obtient aucune route : État et Paramètres affichent
un avertissement, et l'enregistrement d'un nouveau nom d'hôte dans Paramètres la publie. Un
déplacement conserve son nom d'hôte et sa route.

Une restauration, un clonage et un déplacement désactivent Let's Encrypt, parce que le DNS peut
encore pointer vers l'ancien nœud. Réactivez-le dans les Paramètres quand le nom d'hôte pointe
vers le nouveau.

## Mise à niveau

Renovate ouvre les pull requests de mise à jour de l'image. Après une mise à jour, le module
écrit à nouveau sa configuration et redémarre PrivateBin. Les documents et les paramètres sont
conservés.

## Désinstallation

```sh
remove-module --no-preserve privatebin1
```

## Dépannage

```sh
runagent -m privatebin1 systemctl --user status privatebin.service privatebin-app.service privatebin-auth.service privatebin-purge.timer
runagent -m privatebin1 cat privatebin/conf.php
journalctl _UID=$(id -u privatebin1)
```

« Votre adresse IP n'est pas autorisée à créer des documents » depuis l'intérieur de votre
réseau : un proxy avec une adresse publique se trouve devant Traefik, ou le client atteint
PrivateBin en passant par Internet. Désactivez la création privée, ou activez la connexion.

Un envoi échoue au bout d'un moment : la requête a duré plus de 60 secondes. Réduisez
`size_limit`, ou utilisez une liaison plus rapide.

Les connexions échouent toujours après une restauration : le domaine utilisateur n'est pas encore
revenu. Elles fonctionnent à nouveau dès que le domaine revient.
