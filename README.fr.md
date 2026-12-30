# ns8-privatebin

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[PrivateBin](https://privatebin.info/) pour [NethServer 8](https://github.com/NethServer/ns8-core).
Partagez du texte et des fichiers avec un chiffrement de bout en bout. Le navigateur chiffre
chaque document avant son envoi, et le serveur ne voit jamais son contenu.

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

Le module exécute l'image officielle `privatebin/nginx-fpm-alpine` dans un pod rootless, avec un
système de fichiers racine en lecture seule. Il n'a pas besoin de base de données : les documents
sont des fichiers dans le volume `privatebin-data`.

Par défaut, seuls vos réseaux privés peuvent créer des documents. Tout le monde peut ouvrir un
lien. Un document peut donc être partagé avec une personne extérieure. Un domaine utilisateur est
facultatif, pour demander une connexion avant la création de documents.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : pour l'administrateur NS8. Installation,
  paramètres, protection contre les abus, connexion, sauvegarde, dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour les personnes qui partagent. Créer un
  document, expiration, destruction après lecture, mot de passe, pièces jointes, pourquoi le lien
  contient la clé.
- [Architecture](docs/fr/architecture.md) : conteneurs, chiffrement, service annexe de connexion,
  réseau, sauvegarde et actions.

## Démarrage rapide

```sh
add-module ghcr.io/stephdl/privatebin:latest 1
```

La sortie de la commande renvoie le nom de l'instance, par exemple `privatebin1`. Remplissez
ensuite la page Paramètres. En ligne de commande, `configure-module` exige tous les champs sauf
`logo` : voir le [guide de l'administrateur](docs/fr/admin-guide.md#paramètres).

Let's Encrypt exige pour `host` un nom de domaine public valide, qui pointe vers le nœud. Ouvrez
`https://privatebin.example.org/` depuis votre réseau et créez un premier document.

## Limites connues

- PrivateBin n'a ni captcha ni filtre de contenu : le serveur ne peut pas lire les documents.
- Sans connexion et avec la création ouverte à Internet, seul un délai par adresse ralentit le
  spam. Un bot qui dispose de nombreuses adresses n'est pas arrêté.
- Traefik coupe une requête après 60 secondes. Un document de 50 Mio demande environ 9 Mbit/s en
  envoi.
- Les sessions de connexion sont des cookies signés. La déconnexion retire le cookie du
  navigateur, mais un cookie copié reste valide jusqu'à son expiration.
- Les discussions restent activées : l'éditeur de PrivateBin ne démarre pas sans elles.

## Tests

Les tests Robot Framework dans [tests/](tests/) s'exécutent sur un nœud NS8, dans l'un de ces
deux scénarios :

- `install` installe l'image à tester sur un nœud vierge.
- `update` installe la version publiée de la forge stephdl, puis la met à jour vers l'image à
  tester.

Les deux vérifient les paramètres, le délai, la règle des réseaux privés, les limites de taille,
le logo, un document enregistré qui survit à la mise à jour, la connexion avec un domaine
OpenLDAP de test, la protection contre la force brute et la minuterie de purge. La CI exécute les
deux scénarios. `test-module.sh` exécute `install` :

```sh
./test-module.sh <leader address> ghcr.io/stephdl/privatebin:latest
```

Les tests unitaires n'ont besoin que de podman. Ils s'exécutent dans un conteneur et ne modifient
rien dans l'arborescence des sources :

```sh
tests/unit/run.sh
```

Ils couvrent les règles d'accès, les sessions, la vérification des comptes et la protection
contre la force brute du serveur de connexion, sur l'image Python de son Containerfile. Ils
exécutent aussi la configuration générée et la validation des paramètres sur Python 3.11 et 3.13,
les versions du core NS8. Ils vérifient enfin quels services la page État liste, ce qu'indique sa
carte de nettoyage et comment la page Documents lit un lien collé, sur la version de Node de
`build-images.sh`.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais, portugais
du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les pages de
`docs/` sont traduits en français, espagnol, italien et allemand, dans `README.<lang>.md` et
`docs/<lang>/`.
