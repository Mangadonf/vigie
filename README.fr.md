# Vigie

[English](README.md)

Un petit serveur de télésurveillance SIA DC-09 à héberger chez soi, pour voir ce qu'une alarme envoie vraiment et le comparer à la norme. Il a été écrit pour tester les alarmes UniFi Protect, et accepte toute centrale qui envoie du `SIA-DCS` ou de l'`ADM-CID` en DC-09.

![Accueil avec une alarme en cours](docs/home.jpg)

- **Récepteur** en TCP et UDP, en clair ou chiffré en AES 128, 192 et 256.
- **Interface web** : état de l'alarme, journal en direct, essais et bilan de conformité, sur téléphone et ordinateur.
- **Huit langues** : français, anglais, espagnol, portugais, allemand, italien, chinois simplifié et arabe.
- **Essais de panne** : Vigie peut refuser, se taire ou répondre en retard, pour voir comment l'alarme réagit.
- **Manuel intégré** dans chaque langue : à quoi sert Vigie, comment brancher une alarme, lire une trame et régler un problème.
- **Simulateur** pour tout essayer sans alarme. Ses trames sont exclues du bilan.

> Vigie est un outil de test. Il n'appelle personne et ne remplace pas un télésurveilleur professionnel.

| Journal | Manuel | Téléphone |
| --- | --- | --- |
| ![Journal avec une trame décodée](docs/log.jpg) | ![Manuel intégré](docs/manual.jpg) | <img src="docs/phone.jpg" alt="Téléphone, mode sombre" width="220"> |

## Installer avec Docker

```bash
git clone https://github.com/Mangadonf/vigie.git && cd vigie
```

```bash
cp config.example.json config.json
```

Modifie `config.json` (voir [Réglages](#réglages)), puis :

```bash
docker compose up -d --build
```

```bash
docker logs vigie
```

Le journal affiche le code d'installation demandé au premier accès. Il te faut aussi une application de codes.

L'interface écoute sur `127.0.0.1:8391`, en HTTP. Place un mandataire HTTPS devant : sans HTTPS, le navigateur refuse le cookie de session, sauf sur `localhost`.

`compose.yaml` utilise le réseau de l'hôte, ce qui demande Linux. `config.json` doit être lisible par l'utilisateur 10001 du conteneur.

### Sur un NAS Synology

1. Copie le projet dans un dossier partagé comme `docker/vigie`, avec ton `config.json`.
2. Dans Container Manager, crée un projet depuis ce dossier. Le code d'installation est dans le journal du conteneur.
3. Dans Panneau de configuration, Portail de connexion, Avancé, Proxy inversé, envoie `https://*:8392` vers `http://127.0.0.1:8391`.
4. Dans Sécurité, Certificat, Paramètres, donne à `*:8392` un certificat valide.
5. Ajoute à `web.hosts` le nom saisi dans le navigateur.

Pour mettre à jour, remplace les fichiers, arrête le projet, augmente la version d'`image` dans sa configuration YAML (par exemple `vigie:1.7`), enregistre et choisis de le créer et le démarrer. Sans nouvelle version, Container Manager garde l'ancienne image.

## Première utilisation

1. Ouvre l'interface, saisis le code d'installation, choisis un mot de passe et scanne le QR code avec une application d'authentification.
2. Dans **Essais**, envoie une trame simulée. Elle apparaît dans **Journal**.
3. Dans UniFi Protect, ouvre Integrations, puis la réponse aux alarmes, et choisis l'option personnalisée SIA DC-09. Les noms des menus peuvent changer selon la version. Saisis l'adresse du serveur, le port `3910`, le numéro de compte de `config.json` (`1234` dans l'exemple), la clé de chiffrement s'il y en a une, et `L0` comme préfixe de ligne.
4. Déclenche un vrai événement. **Accueil** colore chaque signal envoyé par ton alarme, **Journal** montre la trame décodée et **Norme** liste les écarts au DC-09.
5. Dans **Essais**, choisis une panne comme le silence, déclenche à nouveau l'alarme et regarde dans **Norme** combien de fois elle réessaie.

La page **Manuel** explique chaque écran, les parties d'une trame et les problèmes courants.

## Réglages

| Clé | Rôle |
| --- | --- |
| `port` | Port DC-09, en TCP et UDP. 3910 est la valeur par défaut d'UniFi Protect |
| `allow` | Adresses ou réseaux qui peuvent envoyer des trames. `0.0.0.0/0` les accepte toutes |
| `internet_port` | Facultatif. Port que Vigie ouvre sur ta box, en TCP et UDP. Voir [plus bas](#recevoir-depuis-internet) |
| `window_past`, `window_future` | Écart d'horloge accepté pour les trames chiffrées, en secondes |
| `web.hosts` | Noms acceptés dans la barre d'adresse du navigateur |
| `web.proxies` | Mandataires crus sur l'adresse du visiteur |
| `accounts` | Une entrée par numéro de compte (3 à 16 chiffres hexadécimaux) |
| `accounts.*.key` | Clé AES de 32, 48 ou 64 chiffres hexadécimaux, `"auto"` pour que Vigie en crée une et l'affiche dans la page Sécurité, ou `null` |
| `accounts.*.require_encryption` | `true` ignore les trames en clair |

### Recevoir depuis Internet

Mets `"internet_port": 43910`, `"key": "auto"` pour le compte et `"0.0.0.0/0"` dans `allow`. Vigie demande à la box d'ouvrir ce port en TCP et UDP, toujours le même, le renouvelle toutes les 30 minutes et le referme quand elle s'arrête. La box doit proposer NAT-PMP, en général fourni avec l'UPnP : sur UniFi, les deux sont dans les réglages Internet.

Par ce port, seules les trames chiffrées d'un compte connu reçoivent une réponse. Ton réseau local peut toujours en envoyer en clair.

Après 20 trames sans réponse en une minute, une adresse d'Internet n'est plus lue jusqu'à la fin de cette minute. Vigie garde au plus 2 000 de ces trames par jour, réduites à 512 octets, pour protéger le disque.

Si tu ouvres le port toi-même, mets une clé et `require_encryption`. Sans cela, il suffit de deviner le numéro de compte pour envoyer de fausses alarmes. N'expose jamais l'interface web : passe par un VPN.

Une alarme avec secours cellulaire envoie ses trames depuis Internet quand elle bascule. Un récepteur placé derrière la connexion qui vient de tomber ne peut pas les recevoir : pour tester ce cas, héberge Vigie ailleurs.

### Recevoir les événements UniFi Protect

Ubiquiti ne publie pas la liste des événements que Protect envoie en DC-09. Pour tout le reste (personnes, véhicules, animaux, colis, sonnette, bruits, capteurs, pannes), Vigie accepte aussi les webhooks de Protect. Ils sont journalisés et comptés à part, et n'entrent jamais dans le bilan de conformité.

Dans Protect, crée une automatisation, choisis l'action Webhook, puis « Custom Webhook » : adresse `https://<vigie>/api/protect`, méthode POST, authentification Bearer avec le jeton affiché dans la page Sécurité. Garde le contenu par défaut. Le nom utilisé dans l'adresse doit figurer dans `web.hosts`.

Les noms des déclencheurs viennent de sources communautaires, car Ubiquiti ne les publie pas. Un déclencheur inconnu est noté « Autre signal » avec son nom d'origine. Les vignettes ne sont jamais gardées.

## Lancer sans Docker

Il faut Python 3.10 ou plus récent.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m vigie config.json
```

Tests : `.venv/bin/python -m unittest`

## Mot de passe perdu

```bash
docker exec vigie python -m vigie reset-admin config.json
```

Redémarre le conteneur : un nouveau code d'installation apparaît dans son journal. Les trames sont conservées. Sans Docker, lance `.venv/bin/python -m vigie reset-admin config.json`, puis redémarre.

## Réponses

| Situation | Réponse |
| --- | --- |
| Trame valide | `ACK`, chiffré si la trame l'était, horodaté si elle l'était |
| Trame chiffrée hors de la fenêtre de temps (-40 s, +20 s) | `NAK` avec l'heure du serveur |
| Trame en clair hors de la fenêtre | `ACK`, écart noté dans le bilan |
| Format non pris en charge ou événement illisible | `DUH` |
| Compte inconnu, ou chiffrement exigé mais absent | aucune |
| CRC, longueur ou structure faux, déchiffrement impossible, trame chiffrée sans heure valide | aucune |

L'événement est enregistré avant l'envoi de l'`ACK`, avec les octets exacts reçus. Les lignes sont chaînées en SHA-256.

## Sur quoi repose le bilan de conformité

- **Référence principale : la [bibliothèque open source publiée avec la SIA](https://github.com/Swissdotnet/sia-dc-09-library)**. Elle sert pour la forme des réponses, la fenêtre de temps, le silence pour un compte inconnu et le contenu des données. Son code n'est pas repris.
- **L'édition 2021 de la norme, lue en partie seulement** : CRC, longueur, séquence, compte, chiffrement.
- **Des trames réelles publiées** : une d'UniFi et un exemple de la norme.

Vigie n'a pas été vérifiée face au texte officiel complet, et l'édition 2026 n'a pas été lue. Celle-ci ajoute la mise en service automatique et la rotation des clés. La bibliothèque accepte le numéro de séquence 0000 ; le texte donne 0001 à 9999, et Vigie suit le texte.

Pas encore fait : réponses `RSP`, commandes à distance, supervision de la liaison. Vigie n'est pas certifiée et n'est affiliée ni à la SIA ni à Ubiquiti.

## Sécurité

Mot de passe Argon2id et code à usage unique, blocage après cinq échecs, liste d'adresses, limites par adresse, dépendances vérifiées par empreinte, politique de contenu stricte sans ressource externe, conteneur sans privilège en lecture seule.

Tu as trouvé une faille ? Signale-la en privé depuis l'onglet Security du dépôt, pas dans une issue publique.

## Contribuer

Les textes sont dans `vigie/static/i18n`, un fichier JSON par langue, et le manuel dans `vigie/static/manual`, un fichier texte par langue. Pour ajouter une langue, copie `en.json` et `en.txt`, traduis-les et ajoute la langue à `LANGS` dans `vigie/static/app.js` ; les tests vérifient qu'il ne manque rien. Les traductions autres que le français et l'anglais n'ont pas été relues par des natifs : les corrections sont bienvenues.

## Licence

[MIT](LICENSE)
