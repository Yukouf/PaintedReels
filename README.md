<p align="center"><img src="docs/img/banner.jpg" alt="Le problème avec… : vidéos TikTok peintes, 100 % en code" width="100%"></p>

# 🎬 PaintedReels : des vidéos TikTok peintes, 100 % en code

<p align="center">
  <a href="README_en.md">English</a> &bull;
  <strong>Français</strong>
</p>

> **Une série de vidéos verticales d'environ 55 s au format « Le problème avec [sujet] ». Une voix off punchy démonte un sujet en 8 temps, pendant qu'une mascotte vit l'histoire dans des décors peints façon splash art. Décors, personnages, titres, transitions et bruitages sont générés par du code Python (Pillow + NumPy + ffmpeg) : pas de banque d'images, pas d'IA d'image, pas de logiciel de montage.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-NumPy-013243?logo=numpy&logoColor=white)
![ffmpeg](https://img.shields.io/badge/ffmpeg-9-007808?logo=ffmpeg&logoColor=white)
![ElevenLabs](https://img.shields.io/badge/Voix-ElevenLabs%20v3-000000)
![Whisper](https://img.shields.io/badge/Alignement-faster--whisper-412991)
![Format](https://img.shields.io/badge/Format-1080%C3%971920%2060%20i%2Fs-FE2C55?logo=tiktok&logoColor=white)
![Licence](https://img.shields.io/badge/Licence-MIT-yellow.svg)

---

## 🧒 En 30 secondes

1. Tu écris un **script en 9 phrases** (la formule est donnée plus bas).
2. Une **voix de synthèse** (ElevenLabs) le lit, et un script la nettoie et note **l'instant exact de chaque mot**.
3. Le code **peint les décors** une fois (ombres en aplats, encre, lumière néon), puis **anime chaque image** en se calant sur les mots : un titre claque sur « Goku », un trophée se fissure sur « personne ».
4. ffmpeg assemble les images, la voix et les bruitages en une vidéo prête pour TikTok, Reels ou Shorts.

Ce dépôt contient tout pour refaire **exactement le même type de vidéo** sur n'importe quel sujet. Il y a deux exemples complets :
- **ep04**, *Le problème avec Minecraft* (21 s) : la **version 2, recommandée** pour démarrer ;
- **ep02**, *Le problème avec Fortnite (l'abus des collabs)* (56 s) : la version 1, plus longue, avec des transitions plus chargées.

![Les 8 scènes de l'épisode 02](docs/img/mosaique_episode.jpg)

<p align="center"><img src="docs/img/apercu_ile.gif" width="260" alt="Aperçu animé : les skins de licence tombent sur l'île"></p>

## 🆕 Version 2 (ep04) : ce qui a changé

Ces corrections viennent du bilan de l'épisode 03 (GTA VI). Elles sont toutes intégrées à l'exemple `ep04`.

![Six images de l'épisode 04 (Minecraft)](docs/img/12_ep04_minecraft.jpg)

| Problème constaté | Correction |
|---|---|
| La voix change de ton d'une phrase à l'autre, comme si c'était une autre vidéo | Tout le script est lu **en une seule prise**, puis `voix_tts/split_take.py` le découpe en segments ([section 6](#6-la-voix)) |
| Transitions trop chargées (portail, rembobinage, volets, bruitages de montée) | **Fondu enchaîné court** (0,12 s de chaque côté de la coupe) et un simple whoosh discret |
| Mêmes décors d'un épisode à l'autre | **Décors neufs à chaque épisode** ; seule la mascotte reste, c'est la signature de la série |
| Le sujet n'apparaît que dans une ou deux scènes | **L'univers du sujet dans chaque scène** (ep04 : blocs, Steve, Creeper, grotte, maison construite bloc par bloc) |
| Trop de textes en même temps | 2 textes au maximum, et des **sous-titres mot par mot** en bas ([section 8.4](#84-les-sous-titres-mot-par-mot)) |
| Rendu long | Format court (20 à 30 s) : environ 6 minutes de rendu au lieu de 20 |

![Sous-titre mot par mot : le mot prononcé passe en doré](docs/img/13_sous_titres.jpg)

## ✅ Ce qui marche, ❌ ce qui ne marche pas (encore)

**✅ Fait et testé**
- Chaîne complète sous Windows 11 (Python 3.11, ffmpeg 9, carte NVIDIA) : voix → alignement → peinture → rendu → vidéo de 56 s.
- Alignement mot à mot fiable : score de 0,90 à 1,00 sur les 9 segments de l'ep02.
- Rendu en morceaux d'1 s qui reprend après un plantage.
- Ep04 : voix lue en une seule prise puis découpée automatiquement, fondus simples, sous-titres mot par mot. Testé sur un clone vide : même voix alignée au millième de seconde (20,731 s), tous les décors repeints.
- Dépôt autonome : un clone vide refait la voix alignée et repeint tous les décors à partir de zéro.

**❌ Pas encore testé ou pas encore fait**
- `voix_tts/tts_elevenlabs.py` (génération par l'API REST) : écrit mais pas testé. La voix de l'ep02 a été générée avec le connecteur ElevenLabs (MCP).
- macOS et Linux : le code est prévu pour (polices réglables, Whisper sur CPU) mais n'a pas été lancé dessus.
- Pas de musique intégrée : elle s'ajoute au moment de publier, depuis la bibliothèque de la plateforme.

---

## Sommaire

1. [Le résultat, scène par scène](#1-le-résultat-scène-par-scène)
2. [Comment ça marche (vue d'ensemble)](#2-comment-ça-marche)
3. [Installation](#3-installation)
4. [Recette pas à pas pour un nouveau concept](#4-recette-pas-à-pas-pour-un-nouveau-concept)
5. [Écrire le script : la formule en 9 segments](#5-écrire-le-script--la-formule-en-9-segments)
6. [La voix : génération, nettoyage, alignement](#6-la-voix)
7. [Le moteur d'images : comment une scène est construite](#7-le-moteur-dimages)
8. [Mots-clés, transitions, bruitages](#8-mots-clés-transitions-bruitages)
9. [Aperçus et rendu final](#9-aperçus-et-rendu-final)
10. [Charte : les règles qui donnent « le style »](#10-charte--les-règles-qui-donnent-le-style)
11. [Problèmes connus et solutions](#11-problèmes-connus-et-solutions)
12. [Droits, sources et bonnes pratiques](#12-droits-sources-et-bonnes-pratiques)

---

## 1. Le résultat, scène par scène

| # | Voix (résumé) | Ce qu'on voit | Capture |
|---|---|---|---|
| 1 | « Fortnite a un problème… et c'est pas les tricheurs. » | La mascotte tombe du ciel sur un toit. Le titre **FORTNITE** claque, puis **TRICHEURS** est barré. | <img src="docs/img/01_accroche.jpg" width="140"> |
| 2 | « Goku, Dark Vador, Spider-Man et Peter Griffin… sur la même île. » | Quatre silhouettes **anonymes** (un « ? » à la place du visage) tombent, chacune avec son étiquette de prix. | <img src="docs/img/02_ile.jpg" width="140"> |
| 3 | « Le jeu n'a plus d'identité… une vitrine de pubs. » | Une rue de nuit couverte de panneaux « PUB ». La mascotte est oubliée sous la poussière. | <img src="docs/img/03_vitrine.jpg" width="140"> |
| 4 | « Avant… la météorite, Tilted Towers, le trou noir. » | Rembobinage VHS vers un crépuscule : une météorite passe, des tours sortent de terre, un trou noir s'ouvre. | <img src="docs/img/04_chapitre1.jpg" width="140"> |
| 5 | « Mais pourquoi Epic fait ça ? » | Un « ? » en néon qui grésille sous la pluie. | <img src="docs/img/05_pourquoi.jpg" width="140"> |
| 6 | « Une collab rapporte plus qu'une idée… peur de le rater. » | Une usine : les skins défilent sur un tapis roulant, une pluie de pièces tombe et un compte à rebours passe au rouge. | <img src="docs/img/06_boutique.jpg" width="140"> |
| 7 | « Quand tout le monde est une star, personne ne l'est. » | Le trophée reçoit des confettis, puis devient gris et se fissure. | <img src="docs/img/07_trophee.jpg" width="140"> |
| 8 | « 44,7 millions de joueurs… Et vous, c'était mieux avant ? » | Des affiches sur un mur à tags, puis un zoom sur la mascotte et une flèche vers les commentaires. | <img src="docs/img/08_question.jpg" width="140"> |
| 9 | « Et c'est pour ça que… » | Retour à l'accroche : la vidéo **boucle** sans coupure. | |

Format : **1080×1920, 60 i/s, ≈ 55 s**, H.264 + AAC, son normalisé à −14 LUFS (standard TikTok/Reels/Shorts).

---

## 2. Comment ça marche

```mermaid
flowchart LR
    A[Script en 9 segments<br/>balises de ton eleven_v3] --> B[ElevenLabs<br/>une prise, découpée par segment]
    B --> C[build_new_voice.py<br/>nettoyage, débit, pauses<br/>+ faster-whisper]
    C --> D[timeline.json<br/>chaque mot horodaté]
    C --> E[voix_complete.wav<br/>+ boucle seg09]
    D --> F[epXX_splash.py<br/>scènes animées sur les mots]
    G[splash.py<br/>moteur de peinture] --> F
    F --> H[Calques peints en cache<br/>cache/*.png]
    F --> I[Images 1080×1920<br/>rendu en morceaux d'1 s]
    E --> J[Mixage voix + bruitages]
    I --> K[ffmpeg → epXX_splash_tiktok.mp4]
    J --> K
```

L'idée centrale : **tout est synchronisé sur les mots de la voix**. Après l'alignement, `T(3, "vitrine")` renvoie l'instant exact où le mot « vitrine » est prononcé dans le segment 3. Chaque animation, mot-clé ou bruitage est accroché à un mot comme celui-ci. Si tu changes la voix, tout se recale automatiquement.

### Arborescence

```
PaintedReels/
├── README.md
├── requirements.txt
├── voix_tts/
│   ├── tts_elevenlabs.py      # génère seg01..09.mp3 via l'API ElevenLabs (méthode v1)
│   ├── split_take.py          # découpe une prise unique en seg01..09.mp3 (méthode v2)
│   └── build_new_voice.py     # nettoie + aligne la voix -> timeline.json
├── ep04/                      # exemple v2 (Minecraft) : même structure que ep02, plus :
│   ├── voix_brute/            # (à fournir) la prise unique, ex. prise.mp3
│   └── splash/captions.py     # sous-titres mot par mot
├── ep02/                      # un dossier par épisode (epXX)
│   ├── script_ep02_eleven_v3.txt
│   ├── voix_new/              # (généré) seg01..09.mp3 + traite/*.wav
│   ├── voix/                  # (généré) seg09_boucle.mp3 + .json
│   ├── timeline.json          # (généré)
│   ├── voix_complete.wav      # (généré)
│   └── splash/
│       ├── splash.py          # le moteur (peinture, lumière, titres, finitions)
│       ├── ep02_splash.py     # l'épisode : décors, scènes, transitions, son, rendu
│       ├── cache/             # (généré) calques peints, réutilisés d'un rendu à l'autre
│       └── parts/             # (généré) morceaux vidéo d'1 s (reprise après plantage)
└── docs/img/                  # captures du README
```

> `splash.py` déduit le dossier de l'épisode de **son propre emplacement** (dossier parent de `splash/`). Pour un nouvel épisode, il suffit donc de copier `splash/` dans `ep05/` : il lira `ep05/timeline.json` et aura son propre `cache/`.

---

## 3. Installation

Testé sous **Windows 11, Python 3.11, ffmpeg 9**, avec une carte NVIDIA pour l'alignement (le CPU marche aussi, en plus lent).

```powershell
# 1. ffmpeg dans le PATH (https://www.gyan.dev/ffmpeg/builds/ ou winget install ffmpeg)
ffmpeg -version

# 2. moteur vidéo
python -m pip install numpy pillow

# 3. environnement séparé pour l'alignement de la voix (évite les conflits de versions)
python -m venv .tts
.tts\Scripts\python.exe -m pip install faster-whisper torch --index-url https://download.pytorch.org/whl/cu128
#   sans carte NVIDIA : .tts\Scripts\python.exe -m pip install faster-whisper   (le script bascule tout seul sur CPU)
```

**Polices.** Les titres utilisent *Palatino Linotype Bold* (`palab.ttf`) et les sous-titres *Bahnschrift*, toutes deux livrées avec Windows. Sur macOS ou Linux, indique d'autres polices :

```bash
export FONT_TITLE=/chemin/vers/une-serif-grasse.ttf
export FONT_SUB=/chemin/vers/une-sans-condensee.ttf
```

**Compte ElevenLabs.** L'offre gratuite (10 000 crédits par mois) suffit largement. Un épisode court lu en une prise coûte environ 450 crédits (ep04), un épisode de 55 s environ 1 000 à 1 700.

---

## 4. Recette pas à pas pour un nouveau concept

Exemple : un épisode 05 sur « Le problème avec les Battle Pass ».

```powershell
# 0. nouveau dossier d'épisode, en partant de l'ep04 (version 2)
mkdir ep05\splash
copy ep04\splash\splash.py ep05\splash\
copy ep04\splash\captions.py ep05\splash\
copy ep04\splash\ep04_splash.py ep05\splash\ep05_splash.py
```

1. **Écrire le script** dans `ep05/script_ep05_eleven_v3.txt`, au même format que celui de l'ep04 ([section 5](#5-écrire-le-script--la-formule-en-9-segments)).
2. **Générer la voix en une seule prise** : colle tout le texte (sans les `segXX :`, une phrase par paragraphe) dans ElevenLabs, avec **une seule balise de ton** au début, par exemple `[confident]`. Enregistre le fichier sous `ep05/voix_brute/prise.mp3`. Tu peux aussi t'enregistrer toi-même : le reste de la chaîne ne change pas.
3. **Découper, nettoyer et aligner la voix** :
   ```powershell
   .tts\Scripts\python.exe voix_tts/split_take.py --ep ep05 ep05/voix_brute/prise.mp3
   .tts\Scripts\python.exe voix_tts/build_new_voice.py --ep ep05
   ```
   Vérifie que chaque ligne affiche `match` **≥ 0,85**. Sinon, voir la [section 11](#11-problèmes-connus-et-solutions).
4. **Adapter `ep05_splash.py`** ([sections 7](#7-le-moteur-dimages) et [8](#8-mots-clés-transitions-bruitages)) :
   - le numéro dans `finish_frame` (`"LE PROBLÈME AVEC... #05"`) et dans `cover()` ;
   - des **décors neufs** (`build_all`) et des **scènes** (`scX`) qui montrent l'univers de ton sujet ;
   - tous les appels `T(segment, "mot")`, pour qu'ils pointent vers des mots de **ton** script ;
   - `SCENES`, `sfx_events()` et les remplacements des sous-titres (`fix=`).
5. **Peindre les décors** (une seule fois, mis en cache) : `python ep05_splash.py --build`
6. **Contrôler une planche d'aperçu** : `python ep05_splash.py --sheet` (ou `--times 2.5,8.6,14 planche.png`, ou `--frame 12.3`).
7. **Rendre la vidéo** : `python ep05_splash.py` → `ep05/splash/ep05_splash_tiktok.mp4`
8. **Couverture** : `python ep05_splash.py --cover`

---

## 5. Écrire le script : la formule en 9 segments

Le format repose sur une structure fixe d'environ 55 s. Chaque segment correspond à une scène :

| Seg | Rôle | Durée | Modèle de phrase (ep02) |
|---|---|---|---|
| 01 | **Accroche + fausse piste** | 3 à 4 s | « *[Sujet]* a un problème… et c'est pas *[le reproche évident]*. » |
| 02 | **Le constat**, concret et visuel | 6 à 8 s | « Aujourd'hui, dans une même partie, tu croises… » |
| 03 | **La conséquence** | 6 à 8 s | « Résultat : le jeu n'a plus d'identité… » |
| 04 | **« Avant… »** : la nostalgie, avec 3 exemples précis | 8 à 9 s | « Avant, c'était autre chose. Au chapitre un… » |
| 05 | **La question pivot** (très courte) | 1 à 2 s | « Mais pourquoi *[responsable]* fait ça ? » |
| 06 | **La vraie raison** (souvent l'argent) | 7 à 8 s | « Parce qu'une collab, ça rapporte plus qu'une idée… » |
| 07 | **La phrase-punchline** philosophique | 6 s | « Quand tout le monde est une star, personne ne l'est. » |
| 08 | **Un fait vérifiable + question au public** | 9 à 10 s | « …plus de quarante millions de joueurs… Et vous, c'était mieux avant ? » |
| 09 | **La boucle** : début de phrase qui relance l'accroche | 1 s | « Et c'est pour ça que… » |

La boucle (seg09) est posée juste après la question finale. Comme la vidéo se termine sur l'image du début, le spectateur entend « Et c'est pour ça que… » enchaîné avec « *Fortnite a un problème…* ». Beaucoup de gens la regardent alors une deuxième fois sans s'en rendre compte, ce qui aide le taux de complétion.

### Format du fichier script

```
seg01 :
[confident] Fortnite a un problème... [dramatic pause] et c'est pas les tricheurs.

seg02 :
[matter-of-fact] Aujourd'hui, dans une même partie, tu croises Goku, Dark Vador, Spider-Man [laughs] et Peter Griffin. Sur la même île.
```

- Chaque segment tient sur **une seule ligne**, juste sous `segXX :`.
- Les `[balises]` sont des indications de ton pour le modèle **eleven_v3**. Elles ne sont pas prononcées et l'alignement les ignore. Celles qui marchent bien : `[confident]`, `[sarcastic]`, `[nostalgic]`, `[excited]`, `[curious]`, `[serious]`, `[frustrated]`, `[thoughtful]`, `[slowly]`, `[upbeat]`, `[playful]`, `[dramatic pause]`, `[laughs]`.
- **Écris les nombres en toutes lettres** (« quarante millions », « chapitre un ») : la voix les lit mieux, et l'alignement retrouve plus facilement les mots.
- Si un nom propre est mal prononcé, écris-le **comme il se prononce**. Pour l'Ep.01, on a écrit « Pokémonne » au lieu de « Pokémon ». L'alignement accepte ces variantes (voir `norm()` dans `build_new_voice.py`).
- Choisis des mots-clés **visuels** : chaque nom que tu prononces doit pouvoir devenir une image ou un mot à l'écran.

Le script complet de l'exemple est dans [`ep02/script_ep02_eleven_v3.txt`](ep02/script_ep02_eleven_v3.txt).

---

## 6. La voix

### 6.1 Génération (ElevenLabs)

- Voix : **« Hugo - Punchy French Creator »** (`voice_id 3Tp5mYhT9wrfnry9pzvV`, bibliothèque publique ElevenLabs). Elle est française, énergique et a un ton de créateur de contenu.
- Modèle : **`eleven_v3`**, le seul qui comprend les balises `[ton]`.
- **Une seule prise pour tout le script (version 2).** Générer chaque phrase séparément avec un ton différent (`[sarcastic]`, `[nostalgic]`…) donne une voix qui change d'une phrase à l'autre : on a l'impression de passer à une autre vidéo. On génère donc tout le texte d'un coup, avec une seule balise de ton au début, puis `voix_tts/split_take.py` le découpe :
  - Whisper horodate chaque mot de la prise ;
  - les mots sont alignés sur le texte du script, segment par segment ;
  - la prise est coupée au milieu du silence entre deux segments, dans `epXX/voix_new/seg01.mp3 … seg09.mp3`.
- Ça marche aussi avec **ta propre voix** enregistrée au téléphone : lis tout en une prise, avec une seconde de silence entre les phrases.
- L'ancienne méthode, un fichier par segment, reste possible : `voix_tts/tts_elevenlabs.py` (API REST, clé dans `ELEVENLABS_API_KEY`) ou l'interface web, en enregistrant directement les `segXX.mp3`.

### 6.2 Nettoyage et alignement : `build_new_voice.py`

Pour chaque segment, le script :

1. **Nettoie** le son avec ffmpeg :
   - `highpass=70 Hz` ;
   - suppression des silences au début et à la fin ;
   - silences internes **ramenés à 0,38 s maximum** (`MAXPAUSE`), ce qui donne le rythme « sans temps mort » ;
   - **débit accéléré de 6 %** (`atempo=1.06`, réglable avec `--tempo`) ;
   - `loudnorm` à −16 LUFS, pour que tous les segments aient le même volume.
2. **Transcrit** le segment avec **faster-whisper** (modèle `small`, français, horodatage par mot).
   - Il fusionne les morceaux que Whisper coupe mal (`c` + `'est` → `c'est`, `Spider` + `-Man`).
   - Il relance Whisper sur la fin du fichier quand celui-ci s'arrête trop tôt, ce qui arrive souvent sur les segments longs.
3. **Aligne** la transcription sur le texte du script (`difflib`). On garde ainsi l'orthographe du script, et les mots manqués sont interpolés.
4. **Assemble** tous les segments : début à 0,8 s, puis 0,3 s de blanc entre deux segments.
   - `timeline.json` contient chaque mot avec son instant `t` et sa durée `d`.
   - `voix_complete.wav` contient la voix entière.
   - `voix/seg09_boucle.mp3` et son `.json` contiennent la boucle.

Format de `timeline.json` :

```json
{"total": 54.883,
 "segments": [{"seg": 1, "start": 0.8, "dur": 3.48, "text": "Fortnite a un problème...",
               "words": [{"w": "Fortnite", "t": 0.80, "d": 0.42}, {"w": "a", "t": 1.22, "d": 0.08}, "…"]}]}
```

Le score `match` affiché par segment doit être **≥ 0,85**. En dessous, c'est le signe d'une phrase mal prononcée ou mal transcrite.

---

## 7. Le moteur d'images

### 7.1 Le principe « peinture »

Rien n'est dessiné à la main. Chaque élément est une **forme vectorielle** (polygone, ellipse, texte). `splash.py` la transforme en peinture :

- `shade(mask, couleur, lumière)` : **3 aplats** (ombre / moyen / lumière) aux bords tracés au pinceau, des hachures à l'encre dans l'ombre, un **liseré de lumière néon** de l'autre côté (le contre-jour) et quelques reflets ;
- `Canvas.over(..., ink=5)` : un contour à l'encre ;
- `Canvas.paint(r)` : un filtre **Kuwahara** (effet de peinture à l'huile), une texture de coups de pinceau et des variations de teinte chaud/froid ;
- `Light(dir_clé, couleur_clé, dir_contre-jour, couleur_contre-jour, ambiance)` : **la lumière définit l'ambiance de chaque scène**. Par exemple : clé dorée + contre-jour violet pour la ville, clé froide + contre-jour rose pour la nuit.

Chaque décor est peint **une seule fois** (`--build`), puis enregistré en PNG transparent dans `cache/`. Le rendu image par image ne fait ensuite qu'empiler ces calques, ce qui est rapide.

![Calques d'une scène](docs/img/calques.jpg)

### 7.2 Coordonnées et caméra

- Les calques sont peints sur un **canevas plus grand que l'image** : `CW×CH = (1080+2·120) × (1920+2·120)`. La marge `M = 120` laisse de la place aux mouvements de caméra.
- `cam_layer(calque, zoom, px, py)` cadre un calque. On donne à chaque plan **un zoom un peu différent** (fond ×0,97, décor ×0,99, personnage ×1,0, premier plan ×1,03…), ce qui crée la **parallaxe**.
- `to_frame(x, y, z, dx, dy)` convertit un point du canevas en point de l'image. On s'en sert pour placer un effet lumineux exactement sur un objet.

### 7.3 La mascotte (`rig`)

`hero()` (dans `splash.py`) dessine la mascotte : une manette crème, une cape rouge, des boutons lumineux, des lunettes violettes. Les expressions disponibles sont `determined`, `happy`, `sad`, `shock` et `strain`. Dans un épisode, on la déclare par scène :

```python
HEROES = {"A": (640, 1560, 1.9), "R": (930, 1620, 1.0), "I": (660, 1620, 1.15), ...}
#          préfixe : (x des pieds, y du sol, échelle)   -> calques I_hero, I_cape, I_meta, I_emis, I_lens
```

`rig(f, "I", "", zoom, dx, dy, t, ...)` l'anime :

- **clignement des yeux** toutes les ~3,4 s ;
- **respiration** ;
- **bouche synchronisée** sur le volume de la voix (`talk=True`, enveloppe calculée dans `cache/voice_env.npy`) ;
- **cape au vent** ;
- **écrasement et étirement** (`sx`, `sy`) avec `spring(t, t0, amplitude)`, pour les réactions de type « boing » sur un mot.

### 7.4 Anatomie d'une scène

Toutes les scènes ont la même structure (exemple simplifié de `scI`, l'île) :

```python
def scI(t):
    tq = math.floor(t * 12) / 12            # personnages animés "en deux" (12 i/s) = rendu dessin animé
    z = 1.0 + 0.08 * inout(clamp(...))      # lent zoom avant pendant tout le segment
    f = cam_layer(L_("I_bg"), z * 0.98, 0, 0)               # 1. décor
    # 2. éléments qui apparaissent SUR UN MOT de la voix
    if t > T(2, "Goku") - 0.08: ... silhouette qui tombe + spring() à l'atterrissage
    rig(f, "I", "", z * 1.01, 0, 0, t, talk=True)           # 3. la mascotte
    arr = np.asarray(f.convert("RGB"), np.float32)
    hero_glow(arr, ...); glow_draw(arr, ...); embers(arr, ...)   # 4. lumières additives, particules
    f = finish_frame(arr, t)                # 5. étalonnage, vignette, grain, "boil", bandeau "LE PROBLÈME AVEC... #02"
    KW(f, "GOKU", 130, 420, T(2, "Goku") - 0.08, ..., t)    # 6. mots-clés par-dessus
    stamp(f, "MÊME ÎLE", 170, W/2, 430, T(2, "même", 2), t)
    return f
```

`finish_frame` applique aussi le **« boil »** : les contours ondulent de ~2 px, 8 fois par seconde, comme une animation dessinée image par image. C'est ce qui rend la peinture « vivante », même sur un plan fixe.

### 7.5 Réutiliser des décors

L'ep02 réutilise plusieurs décors du moteur et de l'ep01 :

| Décor | Usage dans l'ep02 |
|---|---|
| `A_*` (toit de la ville) | accroche et boucle |
| `N_*` (ville de nuit + néon « ? ») | scènes 3 et 5 |
| `K_fac`, `K_belt`, `K_gear` (usine) | boutique |
| `C_*` (trophée) | scène 7 |
| `R_*` (mur à tags) | scène 8 |

Il y ajoute des décors neufs : `I_*` (île), `V_street`, `H_*` (crépuscule, tours, colline) et des affiches. Pour un nouveau sujet, commence par **réutiliser et recolorer** : un nouveau décor demande 30 à 80 lignes et 1 à 2 minutes de peinture.

---

## 8. Mots-clés, transitions, bruitages

### 8.1 Les mots à l'écran

| Fonction | Rendu | Quand l'utiliser |
|---|---|---|
| `KW(f, "TEXTE", taille, y, t_in, t_out, t, style="gold")` | Titre en lettres crème sur un **coup de pinceau** coloré (`gold`, `teal`, `orange`), avec un reflet qui balaie le texte | Le mot important de la phrase |
| `KW(..., strike=t)` | Le même titre, **barré en rouge** à l'instant `t` | Fausse piste, idée démontée (« TRICHEURS », « CATALOGUE ») |
| `SB(f, "TEXTE", taille, y, t_in, t_out, t)` | Sous-titre sobre, en capitales espacées | Contexte (« AUJOURD'HUI, DANS UNE PARTIE ») |
| `stamp(f, "TEXTE", taille, x, y, t_in, t, rot=-5)` | Mot **tamponné** qui claque (échelle 1,6 → 1), penché | La chute de la phrase (« MÊME ÎLE », « = PERSONNE ») |

Règles :
- **Un ou deux mots à l'écran à la fois.** Ce n'est pas un sous-titrage, c'est une ponctuation visuelle.
- Le mot apparaît **0,05 à 0,1 s avant** d'être prononcé : `T(seg, "mot") - 0.08`.
- On garde la **même hauteur** (`y` ≈ 400 à 600) d'un mot à l'autre, et on alterne les couleurs.

### 8.2 Les transitions (sans coupure sèche)

**Version 2 (ep04), recommandée : un fondu enchaîné court.** La fonction `render()` mélange les deux scènes pendant 0,12 s de chaque côté de la coupe (`FADE`), avec un seul whoosh discret. C'est sobre, rapide à calculer, et la vidéo reste d'un seul tenant.

**Version 1 (ep02) :** chaque changement de scène se fait **0,1 s avant** le début du segment suivant, avec trois familles d'effets. Elles en jettent, mais accumulées elles cassent la continuité : à utiliser une ou deux fois par vidéo au maximum.

![Portail](docs/img/09_transition_portail.jpg)
![Rembobinage](docs/img/10_transition_rembobinage.jpg)
![Volet](docs/img/11_transition_volet.jpg)

```python
SCENES = [(0.0, scA), (segstart(2) - 0.1, scI), (segstart(3) - 0.1, scV), ...]
TRANS = {1: ("portal", spec_lens("A", camA, 1)),   # la caméra plonge dans un objet (œil, écran, néon)
         2: ("wipe", "cloud"),                      # un objet passe devant : "cloud", "box", "column"
         3: ("rewind", None),                       # rembobinage VHS : idéal pour « Avant… »
         ...}
```

- `portal` : il faut une fonction `spec` qui donne le centre et la taille de l'objet dans lequel on plonge, au moment de la transition (`spec_lens` = la lunette du héros, `spec_qdot` = le point du « ? » néon).
- `rewind` : la scène précédente se rembobine en accéléré, avec un effet VHS, puis la caméra bascule verticalement.
- `wipe` : un objet flou au premier plan traverse l'écran et cache le raccord.

### 8.3 Le son

- **Pas de musique** dans l'ep02 : voix + bruitages uniquement. C'est un choix, pour laisser l'utilisateur ajouter un son tendance directement dans TikTok.
  - Pour remettre une musique, ajoute-la comme entrée de `build_audio()`, mixée environ 10 dB sous la voix avec `sidechaincompress` : la musique baisse quand la voix parle.
- Les bruitages sont **synthétisés par ffmpeg** (`SFX` : `whoosh`, `riser`, `pop`, `thud`, `impact`, `ding`, `zap`, `crumble`, `strike`, `rewind`, `click`, `buzz`…). Il n'y a aucun fichier externe, donc aucun problème de droits.
- `sfx_events()` place chaque bruitage **sur un mot** :
  ```python
  ev += [("strike", T(1, "tricheurs") + 0.55)]           # le trait rouge qui barre
  ev += [("thud", T(2, "Goku") + 0.12), ("ding", ...)]   # atterrissage + étiquette de prix
  ```
  Les transitions reçoivent automatiquement un `riser` + `whoosh` (portail) ou un `whoosh` (volet).
- Le mixage final est normalisé à **−14 LUFS**, le niveau des plateformes.

### 8.4 Les sous-titres mot par mot

`captions.py` (dans `ep04/splash/`) affiche le texte de la voix en bas de l'écran, 1 à 3 mots à la fois. Le mot prononcé passe en **doré** avec un petit rebond, les autres restent crème avec un contour sombre, dans la police des titres.

```python
from captions import Captions
CAP = Captions(TL, SHIFT, LOOP_START, mots_de_la_boucle, y=1520, fix={"trois": "3"})
...
CAP.draw(image, t)   # dans render(), après le fondu
```

- Les groupes de mots suivent la ponctuation du script et les pauses de la voix.
- `fix` remplace un mot partout où il apparaît (« quatre-vingt-dix-neuf » → « 99 »). Attention, c'est global : `{"six": "VI"}` transformerait aussi « cinq virgule six ».
- `y=1520` laisse les sous-titres au-dessus des boutons TikTok. Ne descends pas plus bas que 1550.
- Ils remplacent CapCut pour cette étape : pas de logiciel de montage, et tout reste calé au centième de seconde.

---

## 9. Aperçus et rendu final

```powershell
python ep02_splash.py --build                    # peint les calques manquants (cache/)
python ep02_splash.py --frame 14.2               # une image -> apercu_14.20.png
python ep02_splash.py --times 2.5,8.6,16 pl.png  # planche de vignettes aux instants choisis
python ep02_splash.py --sheet                    # planche complète (une vignette toutes les 2 s)
python ep02_splash.py --audio                    # mixage seul -> audio_splash.wav
python ep02_splash.py                            # vidéo finale -> ep02_splash_tiktok.mp4
python ep02_splash.py --cover                    # couverture -> couverture_ep02_splash.png
```

**Toujours faire une planche avant le rendu complet.** Elle prend environ une minute et permet de voir les décors trop clairs, les mots qui se chevauchent ou les objets mal placés.

### Le rendu

- La vidéo est rendue en **morceaux d'1 s** (`parts/partXXX.mp4`) par **7 processus en parallèle** (`EP_WORKERS=7`).
- Chaque morceau terminé crée un fichier `.ok`. **Si le rendu plante, relance la même commande : il reprend là où il s'était arrêté.**
- ⚠️ **Avant un nouveau rendu complet, vide `parts/`** (`del parts\*`). Sinon, les anciens morceaux marqués `.ok` sont réutilisés.
- Temps constaté : environ 18 s par morceau d'1 s avec 7 processus. Ça fait **~20 minutes** pour 56 s de vidéo, puis environ 1 minute pour le mixage et l'encodage final (`libx264 -crf 21 -preset slow`, `+faststart`).
- Mémoire : chaque processus consomme 1 à 2 Go. En cas de `MemoryError`, baisse `EP_WORKERS` (`$env:EP_WORKERS=4`) et libère de l'espace disque, car le fichier d'échange de Windows en dépend.

---

## 10. Charte : les règles qui donnent « le style »

**Image**
- 3 aplats d'ombre, contour à l'encre, contre-jour néon. Il n'y a jamais de dégradé « numérique » lisse sur les objets.
- **Une couleur dominante par scène** et une couleur néon d'accent :
  - île : bleu / vert, accent blanc chaud ;
  - vitrine : nuit violette, accents rose / cyan ;
  - chapitre 1 : crépuscule orange, accent violet ;
  - boutique : brique, accent or ;
  - trophée : noir et or.
- Les personnages et les effets sont animés **« en deux »** (12 i/s), mais la caméra bouge à 60 i/s. Ce mélange donne le rendu « série animée ».
- La caméra n'est jamais immobile : lent zoom avant de 6 à 10 % par scène, et parallaxe entre les plans.
- Le bandeau discret « LE PROBLÈME AVEC… #NN » reste en haut sur toute la vidéo : c'est l'identité de la série.
- **Des décors neufs à chaque épisode.** Les abonnés remarquent vite un décor recyclé. Seule la mascotte revient.
- **L'univers du sujet dans chaque scène**, pas seulement dans l'accroche.

**Rythme**
- Un événement visuel toutes les **1 à 2 secondes** au maximum : un mot qui claque, un objet qui tombe, un effet lumineux.
- Chaque réaction de la mascotte (`spring`) tombe **sur un mot**.
- Il n'y a aucune coupure sèche : chaque scène se termine par un fondu court. Les transitions spectaculaires restent rares.
- 2 textes à l'écran au maximum, plus les sous-titres.
- La fin boucle sur le début.

**Voix**
- Débit +6 %, pauses de 0,38 s au maximum, volume constant.
- **Un ton constant** : tout le script en une prise, une seule balise de ton.

---

## 11. Problèmes connus et solutions

| Symptôme | Cause | Solution |
|---|---|---|
| `match` faible (< 0,5) sur un segment long | Whisper s'arrête au milieu du fichier | C'est déjà géré : le script relance Whisper sur la suite. Si ça persiste, régénère la prise. |
| `KeyError: 'identité'` au rendu | Le mot est collé à son article dans la timeline (`d'identité`, `l'île`) | Cherche le début réel du mot : `T(3, "d'identit")`. `T()` compare le **début** des mots. |
| `KeyError` sur un mot répété | `T(seg, mot)` prend la 1re occurrence | Utilise `T(seg, "même", 2)` pour la 2e. |
| `x1 must be greater than or equal to x0` (PIL) | Le rayon d'un rectangle arrondi dépasse sa taille | C'est corrigé dans `tr_portal` (rayon et taille bornés). Fais de même dans tes propres effets. |
| `MemoryError` pendant le rendu | Trop de processus, ou pas assez d'espace disque pour le fichier d'échange | `EP_WORKERS=4` et libère de l'espace. |
| Le rendu « reprend » des images d'une vieille version | Des fichiers `.ok` sont restés dans `parts/` | Vide `parts/` avant un rendu complet. |
| Un décor modifié n'a pas changé | Il est déjà peint en cache | Supprime `cache/<nom>.png`, puis relance `--build`. |
| La bouche de la mascotte est décalée après un changement de voix | L'enveloppe est en cache | Supprime `cache/voice_env.npy`. |
| Ciel « brûlé », tout blanc | Soleil trop fort dans `sky()` | Baisse la couleur du soleil et `rays` (ex. `(170,150,110)`, `rays=0.15`). |
| Nom propre mal prononcé | Le TTS lit l'orthographe | Écris-le comme il se prononce dans le script (« Pokémonne »). |

---

## 12. Droits, sources et bonnes pratiques

- **Personnages de jeux : deux approches.**
  - ep02 : les « skins de licence » sont des **silhouettes anonymes avec un « ? »**, et les noms (Goku, Dark Vador…) n'apparaissent qu'en **texte**. C'est l'option la plus prudente, mais elle rend la vidéo moins parlante.
  - ep04 : **fan art** reconnaissable, redessiné dans le style de la série (Steve et le Creeper en pixels, blocs inspirés de Minecraft). Pas de logo, pas de capture du jeu, pas d'image officielle décalquée. Le fan art est une pratique courante, mais les personnages restent la propriété de leurs éditeurs : c'est à toi de juger le risque, surtout si tu monétises.
  - Dans tous les cas, ces vidéos ne sont **pas officielles**. Minecraft est une marque de Mojang / Microsoft, Fortnite d'Epic Games.
- La mascotte et les décors de la série sont originaux.
- **Vérifie chaque chiffre que tu cites et garde la source.** Pour l'ep04, *plus de 300 millions d'exemplaires vendus* est le chiffre annoncé par Mojang en octobre 2023. Pour l'ep02, *44,7 millions de joueurs le 4 novembre 2023* (retour de Fortnite OG) est un chiffre annoncé par Epic Games, et repris par :
  - [Fortune](https://fortune.com/2023/11/06/fortnite-record-players-epic-games-fortniteog/) ;
  - [Game Informer](https://www.gameinformer.com/news/2023/11/06/fornite-had-its-biggest-day-ever-with-44-million-players-thanks-to-throwback-og).
- **Voix de synthèse.** Respecte les conditions d'utilisation d'ElevenLabs pour un usage commercial / réseaux sociaux. Elles dépendent de ton offre : vérifie l'attribution exigée en offre gratuite. Pense à cocher l'étiquette « contenu généré par IA » sur TikTok.
- **Pas de musique sous droits dans le fichier.** Ajoute plutôt un son depuis la bibliothèque de la plateforme au moment de publier.

---

### Crédits

Moteur, décors, mascotte, bruitages : code original (Python, Pillow, NumPy, ffmpeg). Voix : ElevenLabs (*eleven_v3*, voix « Hugo »). Alignement : faster-whisper.
