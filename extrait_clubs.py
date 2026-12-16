# -*- coding: utf-8 -*-
"""
Extrait des clubs de ta base, à envoyer pour que je voie les VRAIES écritures (et plus seulement des exemples inventés).

Lance ce fichier dans Thonny (bouton vert). Il écrit extrait_clubs.txt, dans le même dossier, avec :
  - des statistiques sur ta base (combien de clubs ont un numéro Transfermarkt, combien n'en ont pas) ;
  - les clubs les plus peuplés (les plus célèbres), chacun avec TOUTES ses écritures dans la base, leur origine, et ses
    « voisins » : les autres clubs dont le nom commence par le même mot (c'est là qu'on voit les doublons).
Envoie-moi ce fichier (clique sur le trombone du chat). Il ne contient que des noms de clubs et des chiffres.
"""

# --- Importations -------------------------------------------------------------------

import os  # Chemins de fichiers

import donnees as d  # Base de données et règles du jeu

# --- Réglages -----------------------------------------------------------------------

NB_CLUBS = 350  # Nombre de clubs détaillés (les plus peuplés)
MAX_VOISINS = 8  # Nombre maximum de voisins affichés par club

# Fichier écrit (dans le dossier du script)
FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extrait_clubs.txt")


def origine(club_id):
    """Origine d'une écriture selon son identifiant : numéro Transfermarkt, Wikidata, saisie à la main ou nom."""
    texte = str(club_id)
    if texte.isdigit():
        return "TM"
    if texte.startswith("wd:"):
        return "WD"
    if texte.startswith("manuel:"):
        return "MAIN"
    return "AUTRE"


def main():
    """Charge la base et écrit l'extrait."""
    if not d.charger_fichier():
        print("joueurs_brut.json introuvable : lance d'abord telecharger_transfermarkt.py.")
        return
    # Écritures regroupées par club final du jeu
    groupes = {}
    for club_id, nom in d.CLUBS.items():
        cle = d.CLE_PAR_ID.get(club_id)
        if cle and d.JOUEURS_PAR_CLUB.get(cle):
            groupes.setdefault(cle, []).append((club_id, nom))
    # Statistiques générales
    origines = {}
    for ecritures in groupes.values():
        for club_id, _ in ecritures:
            origines[origine(club_id)] = origines.get(origine(club_id), 0) + 1
    lignes = ["EXTRAIT DES CLUBS", "=" * 60, f"Version du module donnees : {d.VERSION_DONNEES}",
              f"{len(d.JOUEURS)} joueurs, {len(groupes)} clubs dans le jeu, {len(d.CLUBS)} écritures au total",
              "Origine des écritures utilisées (TM = numéro Transfermarkt, WD = Wikidata, MAIN = saisi à la main, AUTRE) : "
              + ", ".join(f"{k} {v}" for k, v in sorted(origines.items())),
              f"Rapprochements automatiques : {d.RESUME_IDENTIFICATION['fusionnes']} par les joueurs, "
              f"{d.RESUME_RACCOURCIS['fusionnes']} noms courts ou mentions, {len(d.JEUNES_MASQUES)} équipes de jeunes retirées", ""]
    # Premier mot de chaque club : sert à trouver les voisins
    par_premier = {}
    for cle in groupes:
        par_premier.setdefault(d.cle_sans_mentions(cle).split()[0], []).append(cle)
    # Les clubs les plus peuplés, avec toutes leurs écritures et leurs voisins
    top = sorted(groupes, key=lambda c: -len(d.JOUEURS_PAR_CLUB[c]))[:NB_CLUBS]
    for cle in top:
        lignes.append(f"== {d.NOMS_CLUBS.get(cle, cle)} ({len(d.JOUEURS_PAR_CLUB[cle])} joueurs) clé={cle!r}")
        for club_id, nom in groupes[cle]:
            lignes.append(f"     [{origine(club_id)}] {nom!r}")
        voisins = [v for v in par_premier.get(d.cle_sans_mentions(cle).split()[0], []) if v != cle]
        voisins.sort(key=lambda v: -len(d.JOUEURS_PAR_CLUB[v]))
        if voisins:
            lignes.append("     voisins : " + " | ".join(f"{d.NOMS_CLUBS.get(v, v)} ({len(d.JOUEURS_PAR_CLUB[v])})"
                                                          for v in voisins[:MAX_VOISINS]))
    with open(FICHIER, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    print(f"Extrait écrit : {FICHIER}")
    print("Envoie-moi ce fichier (trombone du chat).")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
