# -*- coding: utf-8 -*-
"""
Contrôle des doublons dans l'état FINAL du jeu (après fusions, équipes de jeunes et transferts récents).

Ce script charge les données exactement comme le jeu, puis écrit controle_doublons.txt avec :
  1. les clubs dont le nom est presque identique (mêmes mots dans un autre ordre, mention en plus ou en moins,
     orthographe proche), avec le nombre de joueurs de chacun et de joueurs en commun ;
  2. les joueurs dont la carrière affichée montre encore deux fois le même club à des dates qui se confondent ;
  8. les clubs rapprochés par ORTHOGRAPHE PROCHE (dernier recours, le moins sûr des quatre : à relire en priorité) ;
  7. les noms courts et les écritures à mention différente rapprochés AUTOMATIQUEMENT (Newcastle = Newcastle United,
     Arsenal = AFC Arsenal), avec la preuve (séjours identiques) : à relire, refus par {"Nom": "Nom"} dans fusions_clubs.json ;
  6. les noms de clubs à l'écriture irrégulière (sigles avec des points comme « F.C. », noms en majuscules, parenthèses...),
     avec ce qui est déjà corrigé à l'affichage et ce qu'il reste à vérifier ;
  5. les équipes de jeunes ou réserves NON RATTACHÉES, donc retirées du jeu : pour chacune, les clubs principaux possibles ;
     tu les rattaches à la main dans fusions_clubs.json, par exemple {"Manchester U19": "Manchester United"} ;
  4. les clubs rapprochés AUTOMATIQUEMENT par les joueurs (clubs sans identifiant Transfermarkt qui ont les mêmes
     séjours de joueurs qu'un club Transfermarkt) : à relire ; pour refuser un rapprochement, mets le nom du club
     sans identifiant en face de lui-même dans fusions_clubs.json, par exemple {"Internazionale": "Internazionale"} ;
  3. les noms courts encore ambigus (par exemple « Inter » : Inter Milan ou Inter Miami) dont des passages n'ont pas pu
     être associés au bon club, avec leurs joueurs les plus connus pour que tu puisses trancher.
Il ne modifie rien : tu valides ensuite les vrais doublons dans fusions_clubs.json, par exemple
{"Bayern Munchen": "Bayern Munich"}.
"""

# --- Importations -------------------------------------------------------------------

import difflib  # Mesure de ressemblance entre deux noms
import os  # Chemins de fichiers

import donnees as d  # Données et règles du jeu (mêmes que dans mercatrace.py)

# --- Paramètres ---------------------------------------------------------------------

# Taille maximale d'un groupe de clubs comparés entre eux (au-delà, le groupe est ignoré pour rester rapide)
TAILLE_MAX_GROUPE = 1500

# Nombre maximal de paires et de joueurs affichés dans le rapport
MAX_PAIRES = 300
MAX_JOUEURS = 40

# Mots qui désignent une équipe féminine : elle n'est jamais un doublon du club masculin
MOTS_FEMININS = {"women", "womens", "woman", "frauen", "damen", "feminin", "feminine", "femenino", "femeni", "femminile",
                 "feminino", "ladies"}

# Fichier du rapport (dans le dossier du script)
FICHIER_RAPPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "controle_doublons.txt")


def paires_de_clubs_proches():
    """Renvoie les paires de clubs finaux au nom presque identique : liste de (clé 1, clé 2, raison)."""
    # Nom d'affichage de chaque club final, sans mentions (SL, AC, AFC...) pour comparer
    noms = {cle: d.cle_sans_mentions(d.cle_club(nom)) for cle, nom in d.NOMS_CLUBS.items()}
    # Tiroirs : clubs classés par premier mot et par dernier mot (on ne compare qu'au sein d'un même tiroir)
    tiroirs = {}
    for cle, nom in noms.items():
        mots = nom.split()
        tiroirs.setdefault(("premier", mots[0]), []).append(cle)
        tiroirs.setdefault(("dernier", mots[-1]), []).append(cle)
    paires = {}
    for groupe in tiroirs.values():
        if len(groupe) < 2 or len(groupe) > TAILLE_MAX_GROUPE:
            continue
        for i, a in enumerate(groupe):
            modele = difflib.SequenceMatcher(None, "", noms[a])
            for b in groupe[i + 1:]:
                couple = (a, b) if a < b else (b, a)
                if couple in paires:
                    continue
                # Équipe féminine contre équipe masculine : deux clubs différents, jamais un doublon
                if bool(MOTS_FEMININS & set(noms[a].split())) != bool(MOTS_FEMININS & set(noms[b].split())):
                    continue
                # Raison de la ressemblance : mêmes mots dans un autre ordre, ou orthographe proche
                if d.signature(noms[a]) == d.signature(noms[b]):
                    paires[couple] = "mêmes mots (ordre ou mention différents)"
                elif d._orthographe_proche(noms[a], noms[b], modele):
                    paires[couple] = "orthographe proche"
    return [(a, b, raison) for (a, b), raison in paires.items()]


def carrieres_suspectes():
    """Joueurs dont la carrière affichée contient deux fois le même club à des dates qui se confondent."""
    suspects = []
    for qid in d.JOUEURS:
        lignes = d.carriere_affichee(qid)
        for i, (debut_a, fin_a, nom_a) in enumerate(lignes):
            for debut_b, fin_b, nom_b in lignes[i + 1:]:
                if nom_a != nom_b:
                    continue
                # Un vrai retour a au moins 3 ans d'écart ; en dessous, c'est probablement le même séjour
                fin = int(fin_a) if fin_a and fin_a.isdigit() else None
                debut = int(debut_b) if debut_b and debut_b.isdigit() else None
                if fin is None or debut is None or debut <= fin + 2:
                    suspects.append((qid, nom_a, lignes))
                    break
            else:
                continue
            break
    return suspects


def noms_courts_restants():
    """Lignes de rapport pour les noms courts dont des passages n'ont pas pu être associés à un club précis."""
    lignes = []
    for court, nombre in sorted(d.RESUME_NOMS_COURTS["restants"].items(), key=lambda element: -element[1]):
        # Clubs possibles retenus par le chargement (nom court ou équipe de jeunes ambiguë)
        possibles = [c for c in d.RESUME_NOMS_COURTS.get("candidats", {}).get(court, []) if d.JOUEURS_PAR_CLUB.get(c)]
        connus = sorted(d.JOUEURS_PAR_CLUB.get(court, ()), key=lambda qid: -d.JOUEURS[qid]["liens"])[:6]
        lignes.append(f"  - {d.NOMS_CLUBS.get(court, court)} : {nombre} passages non résolus")
        lignes.append("      clubs possibles : " + " / ".join(f"{d.NOMS_CLUBS[c]} ({len(d.JOUEURS_PAR_CLUB[c])})" for c in possibles[:6]))
        lignes.append("      joueurs connus : " + ", ".join(d.JOUEURS[qid]["nom"] for qid in connus))
    return lignes


def noms_irreguliers():
    """Noms de clubs (tels qu'écrits dans la base) à l'écriture irrégulière, par catégorie : {catégorie: [(joueurs, nom)]}."""
    lettres = lambda n: [c for c in n if c.isalpha()]  # Lettres d'un nom
    categories = {
        "Sigles écrits avec des points, ex. F.C. (corrigés à l'affichage)": lambda n: bool(d.MOTIF_SIGLE_POINTE.search(n)),
        "Noms entièrement en majuscules (corrigés à l'affichage)": lambda n: len(lettres(n)) >= 5 and all(c.isupper() for c in lettres(n)),
        "Entités HTML ou caractères étranges (corrigés à l'affichage)": lambda n: "&amp;" in n or "&#" in n or "\ufffd" in n,
        "Parenthèses ou crochets dans le nom (à vérifier)": lambda n: any(c in n for c in "()[]"),
        "Noms très longs, souvent des noms officiels (à vérifier)": lambda n: len(n) > 40,
        "Nom qui commence par une minuscule (à vérifier)": lambda n: n[:1].islower(),
    }
    resultat = {categorie: [] for categorie in categories}
    for club_id, nom in d.CLUBS.items():
        # Seuls les clubs qui ont des joueurs comptent
        nombre = len(d.JOUEURS_PAR_CLUB.get(d.CLE_PAR_ID.get(club_id), ()))
        if not nombre:
            continue
        for categorie, test in categories.items():
            if test(nom):
                resultat[categorie].append((nombre, nom))
    return resultat


def main():
    """Charge les données, cherche les doublons et écrit le rapport."""
    if not d.charger_fichier():
        print("joueurs_brut.json introuvable : lance d'abord telecharger_transfermarkt.py.")
        return
    paires = paires_de_clubs_proches()
    nb = lambda cle: len(d.JOUEURS_PAR_CLUB.get(cle, ()))  # Nombre de joueurs d'un club final
    # Les paires les plus importantes d'abord (plus petit des deux clubs le plus gros possible)
    paires.sort(key=lambda p: -min(nb(p[0]), nb(p[1])))
    lignes = ["CONTRÔLE DES DOUBLONS - état final du jeu", "=" * 60, "",
              f"1. CLUBS AU NOM PRESQUE IDENTIQUE : {len(paires)} paires (les {MAX_PAIRES} plus importantes)",
              "   Joueurs en commun élevé = souvent deux vrais clubs (ou une équipe B) ; très faible = souvent un doublon.",
              ""]
    for a, b, raison in paires[:MAX_PAIRES]:
        commun = len(d.JOUEURS_PAR_CLUB.get(a, set()) & d.JOUEURS_PAR_CLUB.get(b, set()))
        lignes.append(f"  - {d.NOMS_CLUBS[a]} ({nb(a)}) / {d.NOMS_CLUBS[b]} ({nb(b)}) : {commun} en commun, {raison}")
    suspects = carrieres_suspectes()
    lignes += ["", f"2. CARRIÈRES OÙ UN CLUB APPARAÎT DEUX FOIS À DES DATES PROCHES : {len(suspects)} joueurs", ""]
    for qid, club, carriere in suspects[:MAX_JOUEURS]:
        lignes.append(f"  - {d.JOUEURS[qid]['nom']} ({club}) : " + " | ".join(f"{a}-{b} {n}" for a, b, n in carriere))
    restants = noms_courts_restants()
    lignes += ["", f"3. NOMS COURTS ENCORE AMBIGUS : {len(restants) // 3} noms ; {d.RESUME_NOMS_COURTS['reaffectes']} passages "
                   "déjà associés automatiquement au bon club", ""] + restants
    # Clubs rapprochés automatiquement par les joueurs (à relire)
    rapproches = d.RESUME_IDENTIFICATION["details"]
    lignes += ["", f"4. CLUBS RAPPROCHÉS AUTOMATIQUEMENT PAR LES JOUEURS : {len(rapproches)}",
               "   (club sans identifiant Transfermarkt -> club Transfermarkt ; séjours identiques / joueurs du club)", ""]
    for cle_w, cle_t, sejours, joueurs in sorted(rapproches, key=lambda r: -r[2])[:MAX_PAIRES]:
        lignes.append(f"  - {d.NOMS_CLUBS.get(cle_w, cle_w)} -> {d.NOMS_CLUBS.get(cle_t, cle_t)} : {sejours} séjours identiques sur {joueurs} joueurs")
    # Équipes de jeunes et réserves rattachées de force au club mère le plus probable (les moins sûres d'abord, à relire)
    masques = sorted(d.JEUNES_MASQUES.items(), key=lambda element: -element[1])  # doit être vide : plus aucune équipe masquée
    forces = d.RESUME_JEUNES_FORCES["details"]
    # Ordre de relecture : d'abord celles sans aucun joueur en commun avec le club mère (les moins sûres), puis par nom
    forces_tries = sorted(forces, key=lambda f: (f[2] > 0, f[3].startswith("aucun"), f[0]))
    lignes += ["", f"5. ÉQUIPES DE JEUNES OU RÉSERVES RATTACHÉES AU CLUB MÈRE LE PLUS PROBABLE : {len(forces)} (masquées : {len(masques)})",
               "   (équipe -> club mère : joueurs en commun, raison ; à corriger si besoin : {\"Équipe\": \"Club principal\"} dans fusions_clubs.json)", ""]
    for jeune, mere, communs, raison in forces_tries[:MAX_PAIRES]:
        lignes.append(f"  - {jeune} -> {d.NOMS_CLUBS.get(mere, mere)} : {communs} joueurs en commun, {raison}")
    # Noms de clubs à l'écriture irrégulière
    irreguliers = noms_irreguliers()
    total = sum(len(v) for v in irreguliers.values())
    lignes += ["", f"6. NOMS DE CLUBS À L'ÉCRITURE IRRÉGULIÈRE : {total} noms", ""]
    for categorie, noms in irreguliers.items():
        lignes.append(f"  {categorie} : {len(noms)}")
        for nombre, nom in sorted(noms, reverse=True)[:15]:
            lignes.append(f"      - {nom} ({nombre}) -> affiché : {d.nettoyer_nom_club(nom)}")
    # Noms courts et mentions rapprochés automatiquement (à relire)
    raccourcis = d.RESUME_RACCOURCIS["details"]
    lignes += ["", f"7. NOMS COURTS ET MENTIONS RAPPROCHÉS AUTOMATIQUEMENT : {len(raccourcis)}",
               "   (club retiré -> club retenu : séjours identiques / joueurs passés par les deux)", ""]
    for cle_a, cle_b, identiques, communs in sorted(raccourcis, key=lambda r: -r[2])[:MAX_PAIRES]:
        lignes.append(f"  - {d.NOMS_CLUBS.get(cle_a, cle_a)} -> {d.NOMS_CLUBS.get(cle_b, cle_b)} : {identiques} séjours identiques / {communs} joueurs")
    # Rapprochements par orthographe proche (dernier recours, à relire en priorité : c'est le moins sûr des quatre)
    orthographe = d.RESUME_ORTHOGRAPHE["details"]
    lignes += ["", f"8. RAPPROCHÉS PAR ORTHOGRAPHE PROCHE (dernier recours, à relire en priorité) : {len(orthographe)}",
               "   (aucune règle de nom ne les reliait : ressemblance d'écriture + preuve par les joueurs seulement)", ""]
    for cle_a, cle_b, identiques, communs in sorted(orthographe, key=lambda r: -r[2])[:MAX_PAIRES]:
        lignes.append(f"  - {d.NOMS_CLUBS.get(cle_a, cle_a)} -> {d.NOMS_CLUBS.get(cle_b, cle_b)} : {identiques} séjours identiques / {communs} joueurs")
    with open(FICHIER_RAPPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    print(f"{len(rapproches)} clubs rapprochés par les joueurs. {len(forces)} équipes de jeunes ou réserves rattachées au club mère ({len(masques)} masquées). "
          f"{total} noms de clubs à l'écriture irrégulière. "
          f"{len(raccourcis)} noms courts ou mentions rapprochés. {len(orthographe)} rapprochés par orthographe proche.")
    print(f"{len(paires)} paires de clubs proches, {len(suspects)} carrières suspectes, "
          f"{len(restants) // 3} noms courts ambigus ({d.RESUME_NOMS_COURTS['reaffectes']} passages associés automatiquement).")
    print(f"Rapport complet : {FICHIER_RAPPORT}")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
