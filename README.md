# gpm — Game Performance Monitor

Outil **extrêmement léger** qui tourne en arrière-plan sur un PC de jeu Windows
(GPU NVIDIA) et :

1. **Phase 1 — observation** : détecte automatiquement vos sessions de jeu et
   enregistre CPU, RAM, GPU (usage, VRAM, températures, throttling), disque,
   frametimes, plus les défaillances (crashes, erreurs WHEA, resets du pilote
   graphique).
2. **Phase 2 — analyse** : produit un rapport clair par session (constats,
   goulots d'étranglement, pistes d'amélioration : réglages in-game, Windows,
   BIOS, logiciels tiers), avec synthèse IA optionnelle via l'API Mistral.

## Pourquoi c'est léger

- Python + `psutil` + `nvidia-ml-py` uniquement (aucun SDK lourd, pas de pandas)
- Au repos : un seul check du processus au premier plan toutes les 5 s,
  aucune mesure GPU (0 % CPU, quelques Mo de RAM)
- En jeu : échantillonnage toutes les 2 s, écritures groupées dans SQLite (WAL)
- Les frametimes utilisent [PresentMon](https://game.intel.com/us/stories/intel-presentmon/)
  (ETW, sans injection dans les jeux) s'il est installé — sinon la collecte
  continue sans FPS

## Installation

Windows 10/11, Python 3.10+ :

```bat
pip install -e .
gpm status        :: vérifie config, NVML, PresentMon
gpm init-config   :: écrit %APPDATA%\gpm\config.toml (optionnel)
```

Pour les frametimes (FPS, 1% low) : rien à faire — PresentMon est
**téléchargé automatiquement** à la première session (`auto_download = true`
par défaut). Vous pouvez aussi le pré-installer avec `gpm setup-presentmon`,
ou fournir votre propre chemin via `[presentmon] exe` dans la config.

## Utilisation

```bat
:: Lancer le monitoring en arrière-plan (à démarrer au login, voir ci-dessous)
gpm monitor

:: Lister les sessions enregistrées
gpm sessions

:: Rapport de la dernière session (Markdown + HTML dans %APPDATA%\gpm\reports)
gpm report

:: Rapport d'une session précise ou récapitulatif des 10 dernières
gpm report 3
gpm report --last 10
```

Démarrage automatique : créez un raccourci de
`pythonw.exe -m gpm monitor` dans
`shell:startup` (`pythonw` = sans fenêtre console).

## Version exécutable portable (sans installation)

Le dépôt fournit une spec PyInstaller qui produit **un fichier `.exe` unique et
autonome** (aucune installation de Python requise sur la machine cible) :

```bat
pip install -e ".[build]"
pyinstaller build_exe.spec
```

Résultat dans `dist\` :

| Fichier | Rôle |
|---|---|
| `gpm.exe` | CLI console : `status`, `sessions`, `report`, `init-config` |
| `gpmd.exe` | démon sans fenêtre : équivaut à `gpm monitor` |

Démarrage automatique sans console : raccourci vers `gpmd.exe` dans
`shell:startup` (ou via le Planificateur de tâches, "Exécuter même si
l'utilisateur n'est pas connecté" non nécessaire).

Notes :
- les `.exe` doivent être **compilés sur Windows** pour Windows ;
- au premier lancement, un exe one-file s'auto-extrait dans un dossier temporaire
  (~1-2 s), ensuite l'empreinte mémoire est identique à la version installée ;
- les antivirus signalent parfois à tort les exécutables PyInstaller :
  si besoin, ajoutez une exclusion pour `gpmd.exe`.

### Télécharger les `.exe` sans compiler (GitHub Actions)

Le workflow `.github/workflows/build-exe.yml` compile les deux `.exe` sur un
runner Windows de GitHub :

- **Onglet Actions > build-exe > Run workflow** : les `.exe` apparaissent en
  artefact téléchargeable sur la page du run ;
- en renseignant un tag (ex. `v0.1.0`) dans le champ du même nom, une
  **Release** est créée avec `gpm.exe` et `gpmd.exe` attachés (page Releases) ;
- pousser un tag `v*` fait la même chose automatiquement
  (`git tag v0.1.0 && git push origin v0.1.0`).

## Interface graphique (tableau de bord)

```bat
gpm gui
```

Ouvre un tableau de bord dans votre navigateur (mini-serveur local confiné sur
`127.0.0.1`, port 8765 par défaut, `--port` pour changer ; fermer le terminal
ou Ctrl+C pour arrêter). Aucune dépendance supplémentaire.

Contenu :

- **Conseils par jeu** : agrégation de toutes vos sessions d'un même jeu —
  problèmes récurrents (ex. « goulot CPU sur 3/4 sessions »), tendance de FPS
  (▲ / ▼), et **plan d'action priorisé** : les recommandations les plus
  utiles pour ce jeu, triées par fréquence et gravité ;
- **Historique des sessions** : tableau cliquable (début, durée, FPS, 1% low,
  CPU, GPU, alertes) ;
- **Détail des sessions** : cartes par session avec métriques, alertes colorées
  par gravité et recommandations associées ;
- bannière **« session en cours »** pendant le jeu, avec rafraîchissement
  automatique toutes les 15 s.

## Dépannage

Si une commande se ferme immédiatement (fenêtre qui clignote), le crash est
désormais capturé : le message reste affiché à l'écran et le traceback complet
est écrit dans `%APPDATA%\gpm\error.log`. Joignez ce fichier à un signalement.

- `gpm gui` ne démarre pas : vérifiez `error.log` ; réessayez depuis une
  invite de commandes (pas un double-clic) pour voir la sortie en direct.
- Pas de FPS dans les rapports : lancez `gpm setup-presentmon` puis relancez
  une session ; vérifiez avec `gpm status`.
- Antivirus : les exécutables PyInstaller sont parfois signalés à tort ;
  ajoutez une exclusion pour `gpm.exe` / `gpmd.exe` / `PresentMon-1.7.1-x64.exe`.

## Synthèse IA (optionnelle)

Dans `%APPDATA%\gpm\config.toml` :

```toml
[analysis]
llm_enabled = true
llm_model = "mistral-small-latest"
# Recommandé : plutôt que de stocker la clé ici :
#   setx MISTRAL_API_KEY "votre-clé"
```

Sans clé configurée, tout fonctionne hors-ligne avec le moteur de règles seul.

## Ce qui est mesuré

| Domaine | Métriques |
|---|---|
| CPU | usage total et par cœur, fréquence |
| RAM | usage, swap |
| GPU (NVML) | usage, VRAM, température, puissance, horloges, throttling |
| Disque | lecture/écriture Mo/s |
| Fluidité (PresentMon) | FPS, frametime moyen, 1 % low, jitter |
| Fiabilité | crashes/hangs (Event 1000/1001/1002), WHEA, TDR pilote GPU (4101) |

## Analyse automatique (moteur de règles)

- GPU-bound (sain) vs goulot CPU
- Saturation VRAM, pression RAM
- Températures GPU et throttling thermique/puissance
- Stutter (1 % low, jitter des frametimes)
- Écritures disque lourdes en jeu
- Crashes, resets pilote, erreurs matérielles WHEA

Chaque constat pointe vers des recommandations concrètes de la base
`analysis/recommendations.py` (réglages in-game, pilotes, DDU, XMP/EXPO,
cap FPS, airflow, alimentation, etc.).

## Architecture

```
src/gpm/
├── monitor.py            boucle arrière-plan (idle 5 s / jeu 2 s)
├── session.py + winapi.py  détection de session (ctypes Win32)
├── collectors/           cpu_ram, gpu_nvidia (NVML), disk, presentmon
├── faults.py             Event Log via wevtutil
├── storage.py            SQLite (WAL) + rétention
├── report.py             rapports Markdown + HTML
└── analysis/             règles, recommandations, synthèse IA optionnelle
```

## Limites connues

- Windows uniquement (detection Win32, NVML, wevtutil) ; les tests tournent
  sur n'importe quel OS via mocks
- PresentMon capture le PID détecté au lancement de session ; un jeu qui
  relance son processus en cours de session perd le suivi des frametimes
- Les rapports portent sur une carte GPU (index 0) ; multi-GPU non géré
