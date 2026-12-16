# -*- coding: utf-8 -*-
"""
Vérification rapide de la base, sans internet et sans ouvrir le jeu.

Pour chaque joueur de la liste NOMS_A_VERIFIER, le script affiche :
  - sa carrière telle qu'elle est enregistrée dans joueurs_brut.json (après tes fusions de clubs) ;
  - les clubs que le JEU reconnaît pour lui (équipes de jeunes rattachées, FC/CF ignorés...).
Il termine par un bilan : combien de joueurs ont 1, 2, 3... clubs. Un grand nombre de joueurs à 1 seul club
signale des carrières incomplètes.

Modifie la liste ci-dessous pour tester d'autres joueurs. Le script ne modifie jamais la base.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import donnees as d  # Chargement de la base et recherche (les mêmes fonctions que le jeu)

# --- Paramètres ---------------------------------------------------------------------

# Joueurs à vérifier (un nom partiel suffit : le script prend le joueur le plus célèbre qui correspond)
NOMS_A_VERIFIER = ["Zlatan Ibrahimovic", "Dani Alves", "Rodri", "Mika Godts", "Enzo Fernandez",
                   "Lionel Messi", "Kylian Mbappe", "Paul Pogba"]

# Nombre maximum de joueurs affichés pour un même nom (au cas où plusieurs portent le même nom)
NB_HOMONYMES = 2


def afficher_joueur(qid):
    """Affiche la carrière enregistrée et les clubs reconnus par le jeu pour un joueur."""
    fiche = d.JOUEURS[qid]
    # Ligne de titre : nom, naissance, identifiant
    print(f"\n>>> {fiche['nom']} (né le {fiche['naissance'] or '?'}, identifiant {qid})")
    # Carrière telle qu'affichée dans le jeu (jeunes regroupés avec le club principal)
    affichee = d.carriere_affichee(qid)
    print(f"    Carrière affichée dans le jeu ({len(affichee)} lignes, {len(fiche['carriere'])} passages enregistrés) :")
    for debut, fin, nom in affichee:
        print(f"      {debut or '?'} - {fin or '?'} : {nom}")
    # Clubs reconnus par le jeu (après fusions et rattachements des équipes de jeunes)
    clubs_jeu = sorted(d.NOMS_CLUBS[cle] for cle in d.CLUBS_PAR_JOUEUR.get(qid, ()))
    print(f"    Clubs reconnus par le jeu ({len(clubs_jeu)}) : {', '.join(clubs_jeu)}")


def bilan():
    """Affiche combien de joueurs ont 1, 2, 3... clubs reconnus par le jeu."""
    # Compteur : nombre de clubs -> nombre de joueurs
    repartition = {}
    for qid in d.JOUEURS:
        nombre = len(d.CLUBS_PAR_JOUEUR.get(qid, ()))
        # Les joueurs à 6 clubs ou plus sont regroupés
        repartition[min(nombre, 6)] = repartition.get(min(nombre, 6), 0) + 1
    total = len(d.JOUEURS)
    print("\n=== BILAN DE LA BASE ===")
    print(f"{total} joueurs, {len(d.NOMS_CLUBS)} clubs reconnus par le jeu")
    for nombre in sorted(repartition):
        etiquette = f"{nombre} club{'s' if nombre > 1 else ''}" if nombre < 6 else "6 clubs ou plus"
        pourcentage = 100 * repartition[nombre] / total
        print(f"  {etiquette:16} : {repartition[nombre]:6} joueurs ({pourcentage:4.1f} %)")
    # Joueurs célèbres (valeur marchande élevée) avec un seul club : les plus suspects
    suspects = [qid for qid in sorted(d.JOUEURS, key=lambda q: -d.JOUEURS[q]["liens"])[:500]
                if len(d.CLUBS_PAR_JOUEUR.get(qid, ())) <= 1]
    print(f"\nParmi les 500 joueurs les plus cotés, {len(suspects)} n'ont qu'un club. Les 10 premiers :")
    for qid in suspects[:10]:
        print(f"  - {d.JOUEURS[qid]['nom']}")


def bilan_recent():
    """Affiche combien de passages commencent en 2026 et le bilan de transferts_recents.json."""
    # Passages dont l'année d'arrivée est 2026
    concernes = [(qid, p) for qid, fiche in d.JOUEURS.items() for p in fiche["carriere"] if p[1] == "2026"]
    joueurs_2026 = {qid for qid, _ in concernes}
    annees = [int(p[1]) for fiche in d.JOUEURS.values() for p in fiche["carriere"] if p[1] and p[1].isdigit()]
    print("\n=== TRANSFERTS RÉCENTS ===")
    print(f"Année d'arrivée la plus récente dans la base : {max(annees) if annees else '?'}")
    print(f"Passages commençant en 2026 : {len(concernes)} (joueurs concernés : {len(joueurs_2026)})")
    print("Les 10 joueurs les plus cotés arrivés en 2026 :")
    for qid in sorted(joueurs_2026, key=lambda q: -d.JOUEURS[q]["liens"])[:10]:
        dernier = d.carriere_affichee(qid)[-1]
        print(f"  - {d.JOUEURS[qid]['nom']} -> {dernier[2]}")
    r = d.RESUME_TRANSFERTS
    print(f"transferts_importes.json (Wikipédia) : {r['importes_appliques']} appliqués, {r['importes_deja']} déjà à jour")
    print(f"transferts_recents.json : {r['appliques']} appliqués, {r['deja_a_jour']} déjà à jour, "
          f"{len(r['introuvables'])} joueurs introuvables {r['introuvables'][:5] if r['introuvables'] else ''}")


def main():
    """Charge la base puis vérifie chaque joueur de la liste, puis affiche le bilan."""
    if not d.charger_fichier():
        print(f"Fichier introuvable : {d.FICHIER_DONNEES}\nLance d'abord telecharger_transfermarkt.py.")
        return
    print(f"Base chargée : {len(d.JOUEURS)} joueurs.")
    for nom in NOMS_A_VERIFIER:
        # Même recherche que dans le jeu (début de mot, sans accents)
        trouves = d.chercher(nom)[:NB_HOMONYMES]
        if not trouves:
            print(f"\n>>> {nom} : introuvable dans la base")
            continue
        for qid in trouves:
            afficher_joueur(qid)
    bilan()
    bilan_recent()


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
