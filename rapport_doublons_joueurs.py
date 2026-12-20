# -*- coding: utf-8 -*-
"""
Rapport des joueurs en double : écrit doublons_joueurs.txt, à côté de ce fichier.

Lance-le dans Thonny (bouton vert). Il charge ta base comme le jeu, puis liste :
  1. les fusions FAITES automatiquement (ou par tes décisions), pour que tu puisses les vérifier ;
  2. les paires DOUTEUSES (noms proches, même date de naissance) que le jeu n'a PAS fusionnées ;
  3. les JUMEAUX probables (même nom de famille, même date, prénoms différents), jamais fusionnés automatiquement.

Pour décider, ajoute des lignes dans fusions_joueurs.json (à côté de donnees.py) :
  {"identifiant à supprimer": "identifiant à garder"}  -> fusionne les deux fiches ;
  {"identifiant": "identifiant"}                       -> ce joueur ne sera jamais fusionné automatiquement.
Exemple : {"wd:Q123": "543499", "1791": "1791"}

Il ne modifie ni ta base ni fusions_joueurs.json.
"""

# --- Importations -------------------------------------------------------------------

import os  # Chemin du fichier rapport

import donnees as d  # Chargement de la base (la fusion des doublons est faite pendant le chargement)

# Fichier écrit par ce script (dans le même dossier que les données)
FICHIER_RAPPORT = os.path.join(d.DOSSIER, "doublons_joueurs.txt")

# Explication affichée pour chaque type de paire non fusionnée
EXPLICATIONS = {
    "douteux": "noms proches : même joueur ?",
    "jumeaux": "même nom de famille, prénoms différents : sans doute des frères jumeaux",
}


def carriere_courte(qid):
    """Carrière d'un joueur sur une ligne (« 2016-2020 Ajax, 2020-2024 West Ham »)."""
    # Joueur absent de la base (fiche supprimée par une fusion) : rien à afficher
    if qid not in d.JOUEURS:
        return "(fiche fusionnée)"
    # Une entrée « début-fin Club » par passage, séparées par des virgules
    return ", ".join(f"{debut or '?'}-{fin or '?'} {nom}" for debut, fin, nom in d.carriere_affichee(qid))


def main():
    """Charge la base, puis écrit le rapport."""
    print("Chargement de la base (peut prendre un moment la première fois)...")
    # Chargement complet de la base (avec la fusion des doublons)
    if not d.charger_fichier():
        print("joueurs_brut.json introuvable : lance d'abord le jeu (ou telecharger_transfermarkt.py).")
        return
    # Résumé de la fusion calculé pendant le chargement
    resume = d.RESUME_DOUBLONS_JOUEURS
    lignes = ["RAPPORT DES JOUEURS EN DOUBLE", ""]

    # --- Partie 1 : fusions faites
    lignes += [f"1. FUSIONS FAITES ({resume['fusionnes']})",
               "   (fiche gardée <- fiche supprimée : raison ; carrière réunie)", ""]
    for garde, nom_garde, supprime, nom_supprime, raison in resume["details"]:
        # Une ligne pour la fusion, une ligne pour la carrière réunie
        lignes.append(f"   {nom_garde} [{garde}] <- {nom_supprime} [{supprime}] : {raison}")
        lignes.append(f"      {carriere_courte(garde)}")
    lignes += ["", '   Fusion fausse ? Ajoute {"identifiant": "identifiant"} pour l\'un des deux joueurs dans fusions_joueurs.json.', ""]

    # --- Parties 2 et 3 : paires non fusionnées, classées par type
    for numero, verdict, titre in ((2, "douteux", "PAIRES DOUTEUSES"), (3, "jumeaux", "JUMEAUX PROBABLES")):
        # Paires de ce type
        paires = [p for p in resume["douteux"] if p[0] == verdict]
        lignes += [f"{numero}. {titre} ({len(paires)}) : {EXPLICATIONS[verdict]}", ""]
        for _, id_a, nom_a, id_b, nom_b, naissance in paires:
            # Les deux joueurs et leur carrière, pour comparer
            lignes.append(f"   {naissance} : {nom_a} [{id_a}]  /  {nom_b} [{id_b}]")
            lignes.append(f"      {nom_a} : {carriere_courte(id_a)}")
            lignes.append(f"      {nom_b} : {carriere_courte(id_b)}")
        lignes += ["", '   Même joueur ? Ajoute {"identifiant à supprimer": "identifiant à garder"} dans fusions_joueurs.json.', ""]

    # Écriture du fichier
    with open(FICHIER_RAPPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    # Bilan dans la console de Thonny
    print(f"{resume['fusionnes']} fusions faites, {len(resume['douteux'])} paires à vérifier.")
    print(f"Rapport écrit dans {FICHIER_RAPPORT}")


# Lancement du script quand on l'exécute directement (pas quand on l'importe)
if __name__ == "__main__":
    main()
