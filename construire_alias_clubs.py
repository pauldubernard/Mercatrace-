# -*- coding: utf-8 -*-
"""
Fabrique alias_clubs.json : le dictionnaire des variantes de noms de clubs.

Source : le projet libre « openfootball/clubs » (domaine public) qui donne, pour des milliers de clubs, leur nom
officiel et toutes leurs variantes (par exemple « Tottenham Hotspur FC » : Tottenham, Spurs, Tottenham H.,
Tottenham Hotspur Football Club). Le jeu s'en sert pour reconnaître qu'« Man Utd », « Man. United » et
« Manchester United FC » sont le même club, sans deviner.

Ce script n'est à lancer que pour mettre le dictionnaire à jour (il faut Internet) ; alias_clubs.json est déjà fourni.
Il garde les clubs d'Europe, du Moyen-Orient (Arabie saoudite...) et d'Amérique du Sud, et écrit une liste de
[nom officiel, [variantes]]. Les variantes ambiguës sont écartées plus tard, au chargement (voir donnees.py).
"""

# --- Importations -------------------------------------------------------------------

import io  # Lecture du fichier zip en mémoire
import json  # Écriture de alias_clubs.json
import os  # Chemins de fichiers
import urllib.request  # Téléchargement
import zipfile  # Ouverture de l'archive téléchargée

# --- Réglages -----------------------------------------------------------------------

# Archive du projet (dépôt public)
URL = "https://codeload.github.com/openfootball/clubs/zip/refs/heads/master"

# Continents gardés (dossiers du dépôt)
DOSSIERS = ("europe/", "middle-east/", "south-america/")

# Fichier écrit, à côté de ce script
FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alias_clubs.json")


def analyser(texte):
    """Lit un fichier de clubs au format football.db ; renvoie une liste de [nom officiel, [variantes]]."""
    clubs = []
    courant = None
    for ligne in texte.splitlines():
        # Les commentaires (# ...) sont ignorés
        ligne = ligne.split("#")[0].rstrip()
        if not ligne.strip() or ligne.lstrip().startswith("="):
            continue
        if ligne[0] in " \t":
            # Ligne de variantes : « | Arsenal | FC Arsenal »
            if ligne.strip().startswith("|") and courant is not None:
                courant[1] += [v.strip() for v in ligne.strip().strip("|").split("|") if v.strip()]
            continue
        # Ligne de club : « Arsenal FC, 1886, @ Emirates Stadium, London » -> le nom est avant la première virgule
        nom = ligne.split(",")[0].split("@")[0].strip()
        if nom:
            courant = [nom, []]
            clubs.append(courant)
    return clubs


def main():
    """Télécharge la base libre, la lit et écrit alias_clubs.json."""
    print("Téléchargement de openfootball/clubs...")
    donnees = urllib.request.urlopen(URL, timeout=120).read()
    archive = zipfile.ZipFile(io.BytesIO(donnees))
    clubs = []
    for nom in sorted(archive.namelist()):
        # Fichiers de clubs seulement (pas les stades ni les traductions), dans les continents gardés
        chemin = nom.split("/", 1)[1] if "/" in nom else nom
        if nom.endswith(".clubs.txt") and ".lang." not in nom and chemin.startswith(DOSSIERS):
            clubs += analyser(archive.read(nom).decode("utf-8", errors="replace"))
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(clubs, f, ensure_ascii=False)
    print(f"{len(clubs)} clubs, {sum(len(c[1]) for c in clubs)} variantes écrits dans {FICHIER}")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
