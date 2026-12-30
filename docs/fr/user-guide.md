# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse aux personnes qui partagent du texte ou des fichiers avec PrivateBin : un mot
de passe pour un collègue, un journal pour un fournisseur, un fichier trop gros pour un email.
Votre administrateur vous donne l'adresse, par exemple `https://privatebin.example.org/`.

## Comment votre texte reste secret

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

Votre navigateur chiffre le texte avant son envoi, avec une nouvelle clé pour chaque document. Le
serveur ne stocke que le texte chiffré. La clé est la partie du lien située après `#`. Un
navigateur n'envoie jamais cette partie au serveur. Le serveur ne peut donc pas lire votre
document. Votre administrateur ne le peut pas non plus.

C'est aussi pour cela que le lien complet est important. Sans la partie située après `#`,
personne ne peut ouvrir le document, et personne ne peut le récupérer pour vous. Copiez le lien
entier.

Toute personne qui a le lien complet peut lire le document. Envoyez-le par un canal de confiance,
ou ajoutez un mot de passe.

Le projet PrivateBin d'origine utilise AES-256-GCM, avec une clé dérivée par PBKDF2 SHA-256 sur
100000 itérations.

## Créer un document

1. Ouvrez l'adresse. Si votre administrateur demande une connexion, connectez-vous avec votre
   compte d'entreprise.
2. Saisissez ou collez votre texte dans l'éditeur.
3. Choisissez les options, voir ci-dessous.
4. Cliquez sur **Créer**.
5. Copiez le lien avec **Copier le lien**, et envoyez-le.

Depuis l'extérieur du réseau de votre entreprise, vous pouvez obtenir « Votre adresse IP n'est
pas autorisée à créer des documents ». Votre administrateur autorise la création uniquement
depuis le réseau de l'entreprise : connectez-vous à ce réseau, ou à son VPN. L'ouverture d'un
lien fonctionne depuis partout.

## Options

**Expire** : la durée de conservation du document. Passé ce délai, il est supprimé. Votre
administrateur choisit la durée par défaut et la durée la plus longue.

**Effacer après lecture** : le document est supprimé la première fois que quelqu'un l'ouvre. Le
lecteur voit « Les documents de type "Effacer après la lecture" ne peuvent être affichés qu'une
seule fois. Voulez-vous le voir maintenant ? » et confirme avant l'affichage. Utilisez cette
option pour un mot de passe : si le lecteur ne peut pas l'ouvrir, quelqu'un d'autre l'a ouvert
avant lui.

**Mot de passe (recommandé)** : le lecteur doit le saisir, en plus du lien. Envoyez le mot de
passe par un autre canal que le lien, par exemple le lien par email et le mot de passe par
téléphone.

**Autoriser la discussion** : les lecteurs peuvent ajouter des commentaires sous le document. Les
commentaires sont chiffrés avec la même clé.

**Format** : texte brut, code source avec coloration, ou Markdown.

**Attacher un fichier** : quand votre administrateur l'autorise, ajoutez des fichiers. Vous
pouvez aussi faire glisser un fichier sur la page, ou coller une image. Les fichiers sont
chiffrés comme le texte. La limite de taille couvre le document entier.

**QR code** : affiche le lien sous forme de code, pour l'ouvrir sur un téléphone.

## Ouvrir un document

Cliquez sur le lien. Si le document a un mot de passe, saisissez-le. **Texte brut** affiche le
texte seul, pour le copier. **Cloner** commence un nouveau document à partir de celui-ci.
**Télécharger la pièce jointe** enregistre les fichiers.

Si le lien indique que le document n'existe pas, soit il a expiré, soit il a été détruit après
lecture, soit le lien a été coupé. Demandez-en un nouveau à l'expéditeur.

## Se connecter et se déconnecter

Quand votre administrateur demande une connexion, l'éditeur vous envoie vers la page de
connexion. L'ouverture d'un lien n'en demande jamais. Une session dure 8 heures, ou 7 jours avec
**Rester connecté pendant 7 jours**. Déconnectez-vous sur un ordinateur partagé.

Après 10 mots de passe erronés, la connexion bloque votre adresse pendant 15 minutes.

## Bonnes pratiques

N'utilisez pas PrivateBin pour conserver des documents : ils expirent. Gardez-en une copie
ailleurs.

Préférez une expiration courte et la destruction après lecture pour les mots de passe.

Un gros fichier demande une connexion rapide : l'envoi doit se terminer en moins d'une minute.
