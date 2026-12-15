"""Knowledge base of recommendations referenced by the rules engine."""
from __future__ import annotations

RECOMMENDATIONS: dict[str, dict[str, str]] = {
    # CPU
    "cpu_background": {
        "category": "réglage",
        "title": "Fermer les processus d'arrière-plan",
        "detail": "Avant de jouer, fermez les applications lourdes (navigateur, "
                  "launchers inutiles). Activez le Mode Jeu de Windows et le "
                  "Game Mode Xbox pour prioriser le CPU du jeu.",
    },
    "cpu_affinity": {
        "category": "réglage",
        "title": "Priorité haute pour le jeu",
        "detail": "Via le Gestionnaire des tâches > Détails, passez la priorité du "
                  "processus du jeu en 'Haute'. À tester jeu par jeu.",
    },
    "settings_draw_distance": {
        "category": "réglage in-game",
        "title": "Réduire les réglages dépendant du CPU",
        "detail": "Distance d'affichage, densité de foule, nombre d'NPC, physique : "
                  "ce sont ces réglages qui pèsent sur le CPU, pas la résolution.",
    },
    # VRAM / textures
    "settings_vram": {
        "category": "réglage in-game",
        "title": "Aligner la qualité de textures sur la VRAM",
        "detail": "Choisissez le preset dont l'usage VRAM reste inférieur à ~90% "
                  "de votre mémoire graphique, et désactivez les mods HD de textures.",
    },
    "settings_texture": {
        "category": "réglage in-game",
        "title": "Réduire la qualité des textures ou activer le streaming",
        "detail": "Baissez d'un cran les textures et anisotropie si le jeu propose "
                  "un 'pool de streaming' réglable, augmentez-le.",
    },
    "nvidia_profile": {
        "category": "réglage",
        "title": "Panneau de configuration NVIDIA",
        "detail": "Mode de gestion de l'alimentation : 'Privilégier les performances "
                  "maximales'. 'Réserve de cache shader' : 'Préférer aucun'.",
    },
    # Thermique
    "dust_clean": {
        "category": "matériel",
        "title": "Dépoussiérer la machine",
        "detail": "Un dépoussiérage des dissipateurs et ventilateurs (GPU, CPU, "
                  "radiateurs) et un repaste tous les 2-3 ans redonnent 5-10°C.",
    },
    "fan_curve": {
        "category": "réglage",
        "title": "Courbe de ventilateurs plus agressive",
        "detail": "Via MSI Afterburner (GPU) ou le BIOS/Armoury Crate (CPU), "
                  "anticipez la montée en température avant 80°C.",
    },
    "case_airflow": {
        "category": "matériel",
        "title": "Améliorer la circulation d'air du boîtier",
        "detail": "Vérifiez le sens des ventilateurs, ajoutez des intake en façade "
                  "et un exhaust en haut/arrière. Un boîtier grillé étouffe le GPU.",
    },
    "settings_cap_fps": {
        "category": "réglage in-game",
        "title": "Limiter les FPS",
        "detail": "Un cap FPS (in-game, RTSS ou panneau NVIDIA) légèrement sous le "
                  "maximum stable réduit la température et supprime les micro-freezes.",
    },
    "power_limit": {
        "category": "réglage",
        "title": "Ajuster la limite de puissance GPU",
        "detail": "Dans MSI Afterburner, réduire le Power Limit de 5-10% coûte très "
                  "peu de FPS mais élimine le throttling par puissance sur la plupart "
                  "des cartes.",
    },
    # Stutter
    "settings_shaders": {
        "category": "réglage in-game",
        "title": "Laisser finir la compilation des shaders",
        "detail": "Les chutes en début de partie viennent souvent de la compilation "
                  "des shaders : lancez un benchmark ou une partie tranquille au "
                  "préalable, et ne changez pas de pilote en cours de vie du jeu.",
    },
    "xmp_ram": {
        "category": "BIOS",
        "title": "Activer XMP/EXPO",
        "detail": "Sans XMP (Intel) ou EXPO (AMD), la RAM tourne à sa fréquence de "
                  "base (2133-2400 MHz) et pénalise les 1% low de 10-20%. Activez-le "
                  "dans le BIOS.",
    },
    "nvidia_reflex": {
        "category": "réglage",
        "title": "Activer NVIDIA Reflex",
        "detail": "Dans les jeux qui le supportent, Reflex + Boost réduit la latence "
                  "et stabilise le rendu. Disponible aussi via le panneau NVIDIA sur "
                  "les jeux compatibles.",
    },
    "hags_toggle": {
        "category": "réglage",
        "title": "Tester l'accélération GPU planifiée (HAGS)",
        "detail": "Paramètres Windows > Affichage > Graphismes > 'Planification GPU "
                  "à accélération matérielle' : essayez d'inverser le réglage. Selon "
                  "le jeu et le pilote, l'un des deux états est nettement plus stable.",
    },
    # RAM
    "close_background": {
        "category": "réglage",
        "title": "Libérer de la RAM",
        "detail": "Fermez les onglets et applications avant de jouer ; désactivez "
                  "le démarrage automatique des apps lourdes dans le Gestionnaire "
                  "des tâches.",
    },
    "more_ram": {
        "category": "matériel",
        "title": "Envisager plus de RAM",
        "detail": "16 Go devient limite sur les gros titres : 32 Go (2x16) élimine "
                  "le paging. Vérifiez au préalable que vos 2 slots sont bien "
                  "occupés par 2 barrettes (dual channel).",
    },
    # Disque
    "game_on_ssd": {
        "category": "matériel",
        "title": "Installer le jeu sur un SSD/NVMe",
        "detail": "Un jeu sur HDD subit des saccades lors des streams d'assets. "
                  "Déplacez-le sur un SSD (même SATA) : c'est la mise à niveau au "
                  "meilleur ratio gain/prix.",
    },
    "shader_cache_ssd": {
        "category": "réglage",
        "title": "Cache de shaders sur SSD",
        "detail": "Vérifiez que le cache des pilotes (Paramètres > Système > "
                  "Stockage) et le dossier ShaderCache du jeu sont sur un SSD.",
    },
    # Fiabilité
    "update_gpu_driver": {
        "category": "logiciel",
        "title": "Mettre à jour le pilote NVIDIA",
        "detail": "Installez le dernier pilote Game Ready depuis nvidia.com "
                  "(choix 'Installation personnalisée > Nettoyage' si les crashes "
                  "ont commencé après une mise à jour).",
    },
    "verify_game_files": {
        "category": "logiciel",
        "title": "Vérifier l'intégrité des fichiers du jeu",
        "detail": "Steam/Battle.net/Epic : 'Vérifier l'intégrité des fichiers'. "
                  "Cela répare les fichiers corrompus, cause fréquente de crashes.",
    },
    "check_overlays": {
        "category": "logiciel",
        "title": "Désactiver les overlays",
        "detail": "Overlays (Discord, GeForce Experience, MSI Afterburner/RivaTuner, "
                  "launchers) provoquent des crashes dans certains jeux. Désactivez-les "
                  "un par un pour identifier le fautif.",
    },
    "ddu_clean_install": {
        "category": "logiciel",
        "title": "Réinstallation propre du pilote avec DDU",
        "detail": "En mode sans échec, désinstallez le pilote avec Display Driver "
                  "Uninstaller (DDU), puis réinstallez le dernier pilote NVIDIA. "
                  "Résout les TDR et resets persistants.",
    },
    "check_overclock": {
        "category": "matériel",
        "title": "Revenir aux fréquences d'origine",
        "detail": "Si GPU/CPU/RAM sont overclockés (y compris OC automatique, "
                  "XMP agressif), revenez aux réglages par défaut et testez à nouveau "
                  "avant de conclure à un défaut matériel.",
    },
    "check_psu": {
        "category": "matériel",
        "title": "Vérifier l'alimentation",
        "detail": "Un GPU haute puissance qui reset sous charge peut indiquer une "
                  "alim limite : câbles PCIe dédiés (pas de daisy-chain), wattage "
                  "conforme aux recommandations NVIDIA pour votre modèle.",
    },
    "stress_test": {
        "category": "logiciel",
        "title": "Tests de stabilité",
        "detail": "OCCT / Prime95 (CPU), FurMark ou 3DMark Stress Test (GPU), "
                  "TestMem5 ou MemTest86 (RAM) : isolez le composant fautif avant "
                  "toute intervention.",
    },
    "update_bios": {
        "category": "BIOS",
        "title": "Mettre à jour le BIOS / chipset",
        "detail": "Les mises à jour BIOS corrigent souvent des erreurs WHEA (microcode "
                  "CPU, AGESA AMD). Mettez aussi à jour les pilotes de chipset.",
    },
}


def format_recommendation(rec_id: str) -> str | None:
    rec = RECOMMENDATIONS.get(rec_id)
    if not rec:
        return None
    return f"**{rec['title']}** ({rec['category']}) — {rec['detail']}"
