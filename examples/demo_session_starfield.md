# Session : starfield

- Durée : 60 min
- FPS moyen : 47.0, 1% low : 19.0
- CPU moyen : 93.0%, GPU moyen : 61.0%
- Temp. GPU max : 86.0°C
- VRAM max : 7.7 Go
- RAM max : 93.0%
- Défaillances : 1 x erreur matérielle WHEA

## Constats

### 🔴 Erreur matérielle (WHEA)
1 erreur(s) matérielle(s) signalée(s) par Windows : Erreur matérielle corrigée ; composant : processeur ; cache hierarchy error

**Pistes d'amélioration :**
- **Revenir aux fréquences d'origine** (matériel) — Si GPU/CPU/RAM sont overclockés (y compris OC automatique, XMP agressif), revenez aux réglages par défaut et testez à nouveau avant de conclure à un défaut matériel.
- **Tests de stabilité** (logiciel) — OCCT / Prime95 (CPU), FurMark ou 3DMark Stress Test (GPU), TestMem5 ou MemTest86 (RAM) : isolez le composant fautif avant toute intervention.
- **Mettre à jour le BIOS / chipset** (BIOS) — Les mises à jour BIOS corrigent souvent des erreurs WHEA (microcode CPU, AGESA AMD). Mettez aussi à jour les pilotes de chipset.

### 🟠 Goulot d'étranglement CPU
CPU saturé (93% moyen, cœur le plus chargé 100%) alors que le GPU n'est qu'à 61%. Le processeur limite les FPS.

**Pistes d'amélioration :**
- **Fermer les processus d'arrière-plan** (réglage) — Avant de jouer, fermez les applications lourdes (navigateur, launchers inutiles). Activez le Mode Jeu de Windows et le Game Mode Xbox pour prioriser le CPU du jeu.
- **Priorité haute pour le jeu** (réglage) — Via le Gestionnaire des tâches > Détails, passez la priorité du processus du jeu en 'Haute'. À tester jeu par jeu.
- **Réduire les réglages dépendant du CPU** (réglage in-game) — Distance d'affichage, densité de foule, nombre d'NPC, physique : ce sont ces réglages qui pèsent sur le CPU, pas la résolution.

### 🟠 VRAM saturée
7.7 Go de VRAM utilisés sur 8.0 Go. Au-delà, les textures débordent en RAM système et provoquent des chutes de FPS et des micro-freezes.

**Pistes d'amélioration :**
- **Aligner la qualité de textures sur la VRAM** (réglage in-game) — Choisissez le preset dont l'usage VRAM reste inférieur à ~90% de votre mémoire graphique, et désactivez les mods HD de textures.
- **Réduire la qualité des textures ou activer le streaming** (réglage in-game) — Baissez d'un cran les textures et anisotropie si le jeu propose un 'pool de streaming' réglable, augmentez-le.
- **Panneau de configuration NVIDIA** (réglage) — Mode de gestion de l'alimentation : 'Privilégier les performances maximales'. 'Réserve de cache shader' : 'Préférer aucun'.

### 🟠 Température GPU élevée
Température GPU maximale de 86°C. Au-delà de ~83-85°C, la carte réduit ses horloges (thermal throttling) et perd des performances.

**Pistes d'amélioration :**
- **Dépoussiérer la machine** (matériel) — Un dépoussiérage des dissipateurs et ventilateurs (GPU, CPU, radiateurs) et un repaste tous les 2-3 ans redonnent 5-10°C.
- **Courbe de ventilateurs plus agressive** (réglage) — Via MSI Afterburner (GPU) ou le BIOS/Armoury Crate (CPU), anticipez la montée en température avant 80°C.
- **Améliorer la circulation d'air du boîtier** (matériel) — Vérifiez le sens des ventilateurs, ajoutez des intake en façade et un exhaust en haut/arrière. Un boîtier grillé étouffe le GPU.
- **Limiter les FPS** (réglage in-game) — Un cap FPS (in-game, RTSS ou panneau NVIDIA) légèrement sous le maximum stable réduit la température et supprime les micro-freezes.

### 🟠 Throttling détecté
Le GPU a réduit sa puissance environ 95s pendant la session (limite thermique ou de puissance).

**Pistes d'amélioration :**
- **Limiter les FPS** (réglage in-game) — Un cap FPS (in-game, RTSS ou panneau NVIDIA) légèrement sous le maximum stable réduit la température et supprime les micro-freezes.
- **Ajuster la limite de puissance GPU** (réglage) — Dans MSI Afterburner, réduire le Power Limit de 5-10% coûte très peu de FPS mais élimine le throttling par puissance sur la plupart des cartes.
- **Améliorer la circulation d'air du boîtier** (matériel) — Vérifiez le sens des ventilateurs, ajoutez des intake en façade et un exhaust en haut/arrière. Un boîtier grillé étouffe le GPU.

### 🟠 Chutes de FPS importantes (stutter)
FPS moyen 47 mais 1% low à 19 : des micro-freezes marquent la session malgré une moyenne correcte.

**Pistes d'amélioration :**
- **Laisser finir la compilation des shaders** (réglage in-game) — Les chutes en début de partie viennent souvent de la compilation des shaders : lancez un benchmark ou une partie tranquille au préalable, et ne changez pas de pilote en cours de vie du jeu.
- **Activer XMP/EXPO** (BIOS) — Sans XMP (Intel) ou EXPO (AMD), la RAM tourne à sa fréquence de base (2133-2400 MHz) et pénalise les 1% low de 10-20%. Activez-le dans le BIOS.
- **Activer NVIDIA Reflex** (réglage) — Dans les jeux qui le supportent, Reflex + Boost réduit la latence et stabilise le rendu. Disponible aussi via le panneau NVIDIA sur les jeux compatibles.
- **Tester l'accélération GPU planifiée (HAGS)** (réglage) — Paramètres Windows > Affichage > Graphismes > 'Planification GPU à accélération matérielle' : essayez d'inverser le réglage. Selon le jeu et le pilote, l'un des deux états est nettement plus stable.

### 🟠 Frametimes irréguliers
Variation des frametimes de 42% autour de la moyenne : rendu instable même si la moyenne de FPS semble correcte.

**Pistes d'amélioration :**
- **Limiter les FPS** (réglage in-game) — Un cap FPS (in-game, RTSS ou panneau NVIDIA) légèrement sous le maximum stable réduit la température et supprime les micro-freezes.
- **Activer NVIDIA Reflex** (réglage) — Dans les jeux qui le supportent, Reflex + Boost réduit la latence et stabilise le rendu. Disponible aussi via le panneau NVIDIA sur les jeux compatibles.
- **Tester l'accélération GPU planifiée (HAGS)** (réglage) — Paramètres Windows > Affichage > Graphismes > 'Planification GPU à accélération matérielle' : essayez d'inverser le réglage. Selon le jeu et le pilote, l'un des deux états est nettement plus stable.

### 🟠 RAM système sous pression
93% de RAM utilisée en pointe. Le système pagine, ce qui provoque des micro-freezes.

**Pistes d'amélioration :**
- **Activer XMP/EXPO** (BIOS) — Sans XMP (Intel) ou EXPO (AMD), la RAM tourne à sa fréquence de base (2133-2400 MHz) et pénalise les 1% low de 10-20%. Activez-le dans le BIOS.
- **Libérer de la RAM** (réglage) — Fermez les onglets et applications avant de jouer ; désactivez le démarrage automatique des apps lourdes dans le Gestionnaire des tâches.
- **Envisager plus de RAM** (matériel) — 16 Go devient limite sur les gros titres : 32 Go (2x16) élimine le paging. Vérifiez au préalable que vos 2 slots sont bien occupés par 2 barrettes (dual channel).

### 🟢 Écritures disque importantes en jeu
Jusqu'à 180 Mo/s écrits pendant la session (shaders, captures, enregistrements). Sur un disque HDD, cela cause des saccades.

**Pistes d'amélioration :**
- **Installer le jeu sur un SSD/NVMe** (matériel) — Un jeu sur HDD subit des saccades lors des streams d'assets. Déplacez-le sur un SSD (même SATA) : c'est la mise à niveau au meilleur ratio gain/prix.
- **Cache de shaders sur SSD** (réglage) — Vérifiez que le cache des pilotes (Paramètres > Système > Stockage) et le dossier ShaderCache du jeu sont sur un SSD.
