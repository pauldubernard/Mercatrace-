# -*- coding: utf-8 -*-
"""
Diagnostic d'un club : pourquoi apparaît-il plusieurs fois dans le jeu ?

Lance ce fichier dans Thonny (bouton vert) et tape le nom, ou le début du nom, d'un club (par exemple : chelsea).
Il affiche toutes les écritures de ce club dans la base, d'où elles viennent (numéro Transfermarkt ou non), à quel club
du jeu chacune est rattachée, et pour les clubs qui restent séparés, les chiffres qui expliquent pourquoi (joueurs en
commun, séjours identiques). Copie-moi le résultat : il montre exactement la cause chez toi.
"""

# --- Importations -------------------------------------------------------------------

import os  # Chemin du fichier donnees.py réellement utilisé

import donnees as d  # Base de données et règles du jeu

# --- Réglage ------------------------------------------------------------------------

RECHERCHE = ""  # Club à examiner ; laisse vide pour qu'on te le demande


def main():
    """Charge la base, trouve les écritures du club cherché et explique les regroupements."""
    texte = RECHERCHE or input("Nom (ou début de nom) du club à examiner : ").strip()
    # Version du module réellement utilisé (pour vérifier que les fichiers sont à jour)
    print(f"Module donnees : version {d.VERSION_DONNEES}, fichier {os.path.abspath(d.__file__)}")
    if not d.charger_fichier():
        print("joueurs_brut.json introuvable : lance d'abord telecharger_transfermarkt.py.")
        return
    cible = d.normaliser(texte)
    # Toutes les écritures de la base qui contiennent le texte, regroupées par club final du jeu
    groupes = {}
    for club_id, nom in d.CLUBS.items():
        if cible and cible in d.normaliser(nom):
            groupes.setdefault(d.CLE_PAR_ID.get(club_id), []).append((club_id, nom))
    if not groupes:
        print(f"Aucune écriture ne contient « {texte} ».")
        return
    print(f"\n{len(groupes)} club(s) distinct(s) dans le jeu pour « {texte} » :\n")
    for cle, ecritures in sorted(groupes.items(), key=lambda g: -len(d.JOUEURS_PAR_CLUB.get(g[0], ()))):
        joueurs = len(d.JOUEURS_PAR_CLUB.get(cle, ()))
        print(f"* AFFICHÉ « {d.NOMS_CLUBS.get(cle, cle)} » : {joueurs} joueurs (clé interne : {cle!r})")
        for club_id, nom in ecritures:
            origine = "numéro Transfermarkt" if str(club_id).isdigit() else "sans numéro (Wikidata, saisi à la main ou nom)"
            print(f"      - écriture « {nom} » (id {club_id}, {origine}) -> clé {d.cle_club(nom)!r}")
    # Pour chaque paire de clubs restés séparés : ce qu'ils ont en commun
    cles = [c for c in groupes if c is not None]
    if len(cles) > 1:
        print("\nClubs restés SÉPARÉS : pourquoi ?")
        # Séjours de chaque joueur dans chaque club, pour compter ceux qui coïncident
        sejours = {c: {} for c in cles}
        for qid, fiche in d.JOUEURS.items():
            for club_id, debut, fin in fiche["carriere"]:
                cle = d.CLE_PAR_ID.get(club_id)
                if cle in sejours:
                    sejours[cle].setdefault(qid, []).append((d._annee_entiere(debut), d._annee_entiere(fin)))
        for i, a in enumerate(cles):
            for b in cles[i + 1:]:
                communs = set(sejours[a]) & set(sejours[b])
                identiques = sum(1 for q in communs if any(d._sejours_identiques(x, y) for x in sejours[a][q] for y in sejours[b][q]))
                memes_mots = d.cle_sans_mentions(a) == d.cle_sans_mentions(b)
                print(f"  - {d.NOMS_CLUBS.get(a, a)} / {d.NOMS_CLUBS.get(b, b)} : {len(communs)} joueurs passés par les deux, "
                      f"{identiques} avec le MÊME séjour ; mêmes mots à une mention près : {'oui' if memes_mots else 'non'}")
        print("\nLecture : peu de séjours identiques = le jeu les considère comme deux clubs différents (par prudence).\n"
              "Si ce sont pourtant le même club, ajoute dans fusions_clubs.json une ligne "
              '{"écriture à retirer": "écriture à garder"}.')
    # Ce que le jeu propose quand on tape ce texte
    print("\nSuggestions affichées dans le jeu pour ce texte :", [d.NOMS_CLUBS[c] for c in d.suggestions_clubs(texte)])


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
