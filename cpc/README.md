# Bomb'n blast — Amstrad CPC 6128

Portage de la version ColecoVision (`../BombnBlast RC1.1d`).
Mode 0 (16 couleurs), double buffer, 128 Ko, disquette DATA.

## Jouer

Disquette : `build/bombnblast.dsk`

    RUN"DISC

Sous Windows, double-cliquer sur `jouer.bat` lance le jeu dans Caprice32.

| Action | Clavier | Joystick |
|---|---|---|
| Deplacer, descendre | fleches | gauche, droite, bas |
| Feu 1 (tourner, valider) | Espace, Return | feu 1 |
| Feu 2 (tourner dans l'autre sens) | X, Copy, fleche haut | feu 2, haut |
| Pause | P, Esc | — |

## Construire

    python tools/build.py

Il faut Python avec Pillow, le SDCC 3.0 du depot (`../SDCC`) et RASM
(variable `KIT` ou `RASM`, voir `tools/build.py`).

Essais dans l'emulateur : `--autotest` construit `bombnblast_test.dsk`, ou le jeu
joue seul. Options : `-DAUTOLEVEL=n`, `-DAUTOFILL` (lignes pleines et
mega-bombe), `-DAUTOGAMEOVER`.

## Organisation

| Fichier | Role |
|---|---|
| `src/game.c` | logique du jeu, derivee de `main.c` ColecoVision |
| `src/sys.c` | texte, clavier/joystick, son, hasard |
| `src/video.s` | affichage double buffer, banques, PSG |
| `src/crt0.s` | demarrage, interruption (60 Hz comme la ColecoVision) |
| `src/loader.asm` | `DISC.BIN`, chargement depuis la disquette |
| `tools/convert.py` | graphismes, niveaux, pieces et sons vers le format CPC |

Memoire : code `#0200-#3FFF`, ecran B `#4000`, tuiles `#8000`, donnees `#9000`,
variables `#B280`, ecran A `#C000`. Banques 4-5 : decors ; banque 6 : sons.

## Pieges de SDCC 3.0 rencontres

- un tableau place a une adresse constante : les tests sur ses elements
  disparaissent (d'ou `pieceByte`) ;
- `(octet - 4) * 4096` est calcule faux ;
- addition de deux variables globales en argument : assembleur refuse.

## Differences avec la ColecoVision

- cases de 4x8 pixels mode 0 (au lieu de 8x8) : meme geometrie, deux fois moins
  de finesse horizontale ; briques, bombes, police et titre redessines ;
- le bruit d'explosion est redessine (bruit blanc qui s'eteint) ;
- la descente rapide est comptee en temps (environ 15 cases/s mesurees) ;
- la fleche haut fait aussi tourner la piece (joysticks a un bouton).
