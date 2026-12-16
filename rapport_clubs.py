# -*- coding: utf-8 -*-
"""
Rapport des clubs en doublon.

Lit joueurs_brut.json et écrit rapport_clubs.txt, pour décider ENSEMBLE des fusions de clubs.
Rien n'est modifié dans la base : le rapport sert seulement à repérer les doublons.
Le script affiche son avancement dans le Shell ; sur une grosse base, compte quelques dizaines de secondes.

Le rapport comporte quatre parties :
  A. Fusions automatiques et sûres : les noms qui ne diffèrent que par FC / CF, la ponctuation, les
     accents ou les tirets (déjà appliquées dans le jeu). À vérifier d'un coup d'œil.
  B. Doublons PROUVÉS : noms presque identiques (mention AFC/AC/AS/SC... ou orthographe proche) dont plusieurs
     joueurs ont les mêmes années d'arrivée dans les deux. Écrits dans fusions_auto.json, appliqués par le jeu.
  B2. À examiner : paires similaires SANS cette preuve.
     Attention aux FAUX MÊMES CLUBS : FC Barcelona / Barcelona SC (Équateur), Wimbledon / AFC Wimbledon...
     Pour chaque nom, le rapport donne le nombre de joueurs et quelques joueurs connus pour aider à trancher.
  C. Équipes féminines : elles restent des clubs séparés (les équipes réserves B, II, 2, Castilla, Jong... sont, comme
     les équipes de jeunes, rattachées au club principal : voir E).
  D. Comment valider ou refuser une fusion.
  E. Équipes de jeunes (U15 à U23, Youth, Juvenil, Primavera...) ET équipes réserves (II, B, C, 2, Castilla, Jong...)
     rattachées à leur club principal quand il est TRÈS SÛR (nom identique, nom abrégé comme DORTM 2, ou preuve par
     les joueurs en commun) ; cas ambigus et équipes sans club principal listés pour décision à la main.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import difflib  # Mesure de ressemblance entre deux noms
import json  # Lecture de joueurs_brut.json
import os  # Chemins de fichiers
import re  # Détection des mentions "équipe de jeunes / réserve"
import time  # Chronomètre et affichage de l'avancement

import donnees as d  # Fonctions de normalisation des noms de clubs

# --- Paramètres ---------------------------------------------------------------------

# Dossier du script : le fichier de données et le rapport s'y trouvent
DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_DONNEES = os.path.join(DOSSIER, "joueurs_brut.json")
FICHIER_RAPPORT = os.path.join(DOSSIER, "rapport_clubs.txt")
FICHIER_AUTO = os.path.join(DOSSIER, "fusions_auto.json")

# Mentions officielles (AFC, AC, AS, SC, SL...) : la liste est celle de donnees.py, partagée avec le jeu
MENTIONS = d.MENTIONS

# Mots qui indiquent une équipe de jeunes, de réserve ou féminine : on ne fusionne jamais deux noms
# qui n'ont pas exactement les mêmes marqueurs (partie C)
MARQUEURS = re.compile(r"^(u\d{2}|ii|iii|b|c|castilla|reserves?|reserva|youth|juvenil|jong|women|womens|feminin|"
                       r"femenino|ladies|academy|primavera|amateur|sub\d{2})$")

# Seuil de ressemblance (0 à 1) pour signaler des orthographes proches
SEUIL_RESSEMBLANCE = 0.88

# Une paire n'apparaît en partie B que si au moins un des deux clubs a ce nombre de joueurs (évite le bruit des
# paires de très petits clubs)
MIN_JOUEURS_B = 2

# Preuve d'un doublon : nombre de joueurs qui ont les deux noms avec la même année d'arrivée (à 1 an près), et
# part minimale de ces joueurs parmi le plus petit des deux clubs. Un joueur ne peut pas arriver la même année
# dans deux clubs vraiment différents : FC Barcelona / Barcelona SC n'atteindront jamais ce seuil.
MIN_SIMULTANES = 3
PART_MIN_SIMULTANES = 0.3

# Nombre de joueurs connus cités en exemple pour chaque nom
NB_EXEMPLES = 3

# Pour rester rapide, on compare les orthographes seulement entre clubs qui commencent par le même mot, et au plus
# ce nombre de clubs (les plus fréquents) par groupe
TAILLE_MAX_GROUPE = 400


# Équivalences de clés (mêmes mots dans un autre ordre) : remplies au démarrage, partagées par toutes les parties
EQUIV = {}


def cle_finale(nom):
    """Clé d'un nom de club, après fusion des mots dans un autre ordre (UNAM Pumas / Pumas UNAM)."""
    cle = d.cle_club(nom)
    return EQUIV.get(cle, cle)


def simultanes_total(paire, stats):
    """Clé de tri d'une paire prouvée : nombre de joueurs concernés (les plus importantes d'abord)."""
    return len(stats[paire[0]]["joueurs"]) + len(stats[paire[1]]["joueurs"])


def suivi(message, debut):
    """Affiche un message d'avancement précédé du temps écoulé."""
    print(f"[{time.time() - debut:5.1f} s] {message}", flush=True)


# --- Collecte -----------------------------------------------------------------------

def collecter():
    """Lit la base et renvoie (base, stats) avec stats = {nom de club: {"joueurs": ensemble, "exemples", "ids"}}."""
    with open(FICHIER_DONNEES, encoding="utf-8") as f:
        base = json.load(f)
    clubs = base["clubs"]
    # Tes fusions manuelles déjà décidées sont appliquées : les paires réglées ne sont plus reproposées
    manuelles = d.lire_fusions(d.FICHIER_FUSIONS)
    for club_id, nom in list(clubs.items()):
        retenu = manuelles.get(d.cle_club(nom))
        if retenu:
            clubs[club_id] = retenu
    # Joueurs triés du plus célèbre au moins célèbre (pour choisir les exemples)
    joueurs = sorted(base["joueurs"].values(), key=lambda fiche: -fiche["liens"])
    stats = {}
    for indice, fiche in enumerate(joueurs):
        # Noms de clubs distincts de ce joueur
        noms = {clubs.get(p[0], p[0]) for p in fiche["carriere"]}
        for nom in noms:
            infos = stats.setdefault(nom, {"joueurs": set(), "exemples": [], "ids": set()})
            # On mémorise QUELS joueurs ont ce club : cela permet de compter les joueurs en commun instantanément
            infos["joueurs"].add(indice)
            if len(infos["exemples"]) < NB_EXEMPLES:
                infos["exemples"].append(fiche["nom"])
    # Identifiants de club associés à chaque nom utilisé
    for club_id, nom in clubs.items():
        if nom in stats:
            stats[nom]["ids"].add(club_id)
    return base, stats, joueurs


def preuves(joueurs, clubs, stats, nom_a, nom_b):
    """Renvoie (joueurs en commun, joueurs arrivés la même année dans les deux clubs) pour deux noms de clubs."""
    communs = stats[nom_a]["joueurs"] & stats[nom_b]["joueurs"]
    simultanes = 0
    for indice in communs:
        passages = joueurs[indice]["carriere"]
        # Années d'arrivée de ce joueur dans chacun des deux clubs
        debuts_a = [int(p[1]) for p in passages if p[1] and clubs.get(p[0], p[0]) == nom_a]
        debuts_b = [int(p[1]) for p in passages if p[1] and clubs.get(p[0], p[0]) == nom_b]
        if any(abs(x - y) <= 1 for x in debuts_a for y in debuts_b):
            simultanes += 1
    return len(communs), simultanes


def est_prouve(stats, nom_a, nom_b, simultanes):
    """Vrai si les années d'arrivée communes prouvent que les deux noms désignent le même club."""
    plus_petit = min(len(stats[nom_a]["joueurs"]), len(stats[nom_b]["joueurs"]))
    return simultanes >= MIN_SIMULTANES and simultanes >= PART_MIN_SIMULTANES * plus_petit


def ecrire_fusions_auto(stats, prouvees):
    """Écrit fusions_auto.json : pour chaque groupe de noms prouvés identiques, les variantes pointent vers le nom
    qui a le plus de joueurs. Renvoie le nombre de lignes écrites."""
    # Regroupement des noms reliés entre eux (une paire A-B et une paire B-C donnent le groupe A-B-C)
    parent = {}

    def racine(nom):
        parent.setdefault(nom, nom)
        while parent[nom] != nom:
            parent[nom] = parent[parent[nom]]
            nom = parent[nom]
        return nom

    for nom_a, nom_b in prouvees:
        parent[racine(nom_a)] = racine(nom_b)
    groupes = {}
    for nom in list(parent):
        groupes.setdefault(racine(nom), []).append(nom)
    fusions = {}
    for noms in groupes.values():
        # Nom retenu : celui qui a le plus de joueurs (à égalité, le plus court)
        retenu = max(noms, key=lambda n: (len(stats[n]["joueurs"]), -len(n)))
        for nom in noms:
            if nom != retenu:
                fusions[nom] = retenu
    with open(FICHIER_AUTO, "w", encoding="utf-8") as f:
        json.dump(fusions, f, ensure_ascii=False, indent=1)
    return len(fusions)


def marqueurs(nom):
    """Ensemble des marqueurs "jeunes / réserve / féminin" présents dans un nom de club."""
    return {jeton for jeton in d.cle_club(nom).split() if MARQUEURS.match(jeton)}


def jetons_sans_mentions(nom):
    """Clé d'un nom sans les mentions FC/CF (déjà ignorées) ni AFC/AC/AS/SC..., pour repérer des variantes."""
    return " ".join(j for j in d.cle_club(nom).split() if j not in MENTIONS)


def decrire(nom, infos):
    """Ligne de description d'un club : nom, nombre de joueurs, identifiants, exemples."""
    ids = ", ".join(sorted(infos["ids"])[:3])
    exemples = ", ".join(infos["exemples"]) or "aucun joueur"
    return f"{nom}  [{len(infos['joueurs'])} joueurs ; id : {ids}]  ex. : {exemples}"


# --- Construction des parties du rapport --------------------------------------------

def partie_a(stats):
    """Groupes de noms qui ont la même clé (fusion automatique déjà appliquée dans le jeu)."""
    groupes = {}
    for nom in stats:
        groupes.setdefault(cle_finale(nom), []).append(nom)
    # On ne garde que les clés qui regroupent au moins deux noms différents
    doubles = [noms for noms in groupes.values() if len(noms) >= 2]
    # Les plus importants d'abord
    doubles.sort(key=lambda noms: -sum(len(stats[n]["joueurs"]) for n in noms))
    return doubles


def partie_b(stats, debut):
    """Paires à examiner : mention officielle différente, ou orthographe très proche."""
    paires = []
    deja = set()
    # Un seul nom par clé (les variantes déjà fusionnées automatiquement ne sont pas comparées entre elles),
    # en commençant par les plus fréquents
    cles = {}
    for nom in sorted(stats, key=lambda n: -len(stats[n]["joueurs"])):
        cles.setdefault(cle_finale(nom), nom)
    noms = list(cles.values())
    marq = {nom: marqueurs(nom) for nom in noms}

    # Fonction interne : la paire est-elle assez importante pour figurer dans le rapport ?
    def assez_importante(a, b):
        return max(len(stats[a]["joueurs"]), len(stats[b]["joueurs"])) >= MIN_JOUEURS_B

    # B1 : même nom une fois les mentions AFC/AC/AS/SC... retirées
    par_base = {}
    for nom in noms:
        par_base.setdefault(jetons_sans_mentions(nom), []).append(nom)
    for base_nom, groupe in par_base.items():
        if len(groupe) >= 2 and len(base_nom) >= 3:
            for i in range(len(groupe)):
                for j in range(i + 1, len(groupe)):
                    a, b = groupe[i], groupe[j]
                    if marq[a] == marq[b] and assez_importante(a, b):
                        deja.add((a, b))
                        paires.append((a, b, "mention officielle différente (AFC, AC, AS, SC...)"))
    suivi(f"B1 terminé : {len(paires)} paires (mentions)", debut)

    # B2 : orthographes très proches, entre clubs dont la clé commence par le même mot
    # (deux blocs par club : selon son premier mot et selon son dernier mot, pour trouver Dynamo / Dinamo Moscow)
    blocs = {}
    for nom in noms:
        jetons = d.cle_club(nom).split() or [""]
        blocs.setdefault(("debut", jetons[0]), []).append(nom)
        if len(jetons) > 1:
            blocs.setdefault(("fin", jetons[-1]), []).append(nom)
    total, fait = len(blocs), 0
    for groupe in blocs.values():
        fait += 1
        if fait % 1000 == 0:
            suivi(f"B2 : {fait}/{total} groupes", debut)
        if len(groupe) < 2:
            continue
        # Les plus fréquents d'abord ; on limite la taille du groupe pour rester rapide
        groupe = groupe[:TAILLE_MAX_GROUPE]
        cles_groupe = [d.cle_club(n) for n in groupe]
        for i in range(len(groupe)):
            a, cle_a = groupe[i], cles_groupe[i]
            # Le "matcher" garde en mémoire le nom a : comparer à beaucoup d'autres noms devient rapide
            matcher = difflib.SequenceMatcher(None, "", cle_a)
            for j in range(i + 1, len(groupe)):
                b, cle_b = groupe[j], cles_groupe[j]
                # Filtres rapides avant la vraie mesure : longueurs proches, mêmes marqueurs, paire importante
                if abs(len(cle_a) - len(cle_b)) > 5 or marq[a] != marq[b] or (a, b) in deja:
                    continue
                if not assez_importante(a, b):
                    continue
                matcher.set_seq1(cle_b)
                if matcher.real_quick_ratio() < SEUIL_RESSEMBLANCE or matcher.quick_ratio() < SEUIL_RESSEMBLANCE:
                    continue
                if matcher.ratio() >= SEUIL_RESSEMBLANCE:
                    deja.add((a, b))
                    paires.append((a, b, "orthographes très proches"))
    suivi(f"B2 terminé : {len(paires)} paires au total", debut)
    paires.sort(key=lambda p: -(len(stats[p[0]]["joueurs"]) + len(stats[p[1]]["joueurs"])))
    return paires


def partie_c(stats):
    """Clubs de jeunes / réserve / féminins qui ont un club "principal" de même nom (à ne pas fusionner)."""
    principaux = {d.cle_club(nom): nom for nom in stats if not marqueurs(nom)}
    lignes = []
    for nom in stats:
        # Les équipes de jeunes sont traitées en partie E ; ici, seulement les réserves et équipes féminines
        if not marqueurs(nom) or d.est_equipe_jeunes_cle(d.cle_club(nom)):
            continue
        # Nom du club principal : on retire les marqueurs du nom
        jetons = [j for j in d.cle_club(nom).split() if not MARQUEURS.match(j)]
        principal = principaux.get(" ".join(jetons))
        if principal:
            lignes.append((principal, nom))
    lignes.sort(key=lambda l: -len(stats[l[0]]["joueurs"]))
    return lignes


def partie_e(stats):
    """Rattachements des équipes de jeunes : renvoie (groupes, ambigus, orphelins, nom_de, nb_joueurs)."""
    noms_par_cle = {}
    for nom in stats:
        noms_par_cle.setdefault(cle_finale(nom), []).append(nom)

    # Fonctions internes : nom le plus utilisé d'une clé, et nombre de joueurs de cette clé
    def nom_de(cle):
        # Clé sans nom connu (équipes de jeunes regroupées faute de club principal) : la clé elle-même
        if cle not in noms_par_cle:
            return cle
        return max(noms_par_cle[cle], key=lambda n: len(stats[n]["joueurs"]))

    def nb_joueurs(cle):
        if cle not in noms_par_cle:
            return 0
        return len(set().union(*(stats[n]["joueurs"] for n in noms_par_cle[cle])))

    # Joueurs de chaque clé (preuve : Inter U19 -> Inter Milan et pas Inter Miami)
    joueurs_par_cle = {cle: set().union(*(stats[n]["joueurs"] for n in noms)) for cle, noms in noms_par_cle.items()}
    rattaches, ambigus, orphelins = d.calculer_rattachements(set(noms_par_cle), d.cles_protegees(), joueurs_par_cle)
    # Clubs principaux regroupés par nom sans mentions (pour signaler un autre club possible)
    par_sans_mentions = {}
    for cle in noms_par_cle:
        if not d.est_equipe_jeunes_cle(cle):
            par_sans_mentions.setdefault(d.cle_sans_mentions(cle), []).append(cle)
    # Regroupement par club principal
    regroupes = []  # (nom, équipes de jeunes) regroupées entre elles faute de club principal
    groupes = {}
    for jeune, parent in rattaches.items():
        groupes.setdefault(parent, []).append(jeune)
    resultat = []
    for parent, jeunes in list(groupes.items()):
        # Regroupement d'équipes de jeunes sans club principal : traité à part
        if parent not in noms_par_cle:
            regroupes.append((parent, sorted(jeunes)))
            continue
        base = d.retirer_jeunes(jeunes[0])
        autres = [c for c in par_sans_mentions.get(d.cle_sans_mentions(base), []) if c != parent]
        resultat.append((parent, sorted(jeunes, key=lambda j: -nb_joueurs(j)), autres))
    resultat.sort(key=lambda r: -sum(nb_joueurs(j) for j in r[1]))
    adultes = {cle for cle in noms_par_cle if not d.est_equipe_jeunes_cle(cle)}
    return resultat, ambigus, orphelins, nom_de, nb_joueurs, regroupes, joueurs_par_cle, adultes


# --- Écriture du rapport ------------------------------------------------------------

def main():
    """Génère rapport_clubs.txt."""
    debut = time.time()
    if not os.path.exists(FICHIER_DONNEES):
        print(f"Fichier introuvable : {FICHIER_DONNEES}\nLance d'abord telecharger_transfermarkt.py.")
        return
    suivi("Lecture de joueurs_brut.json...", debut)
    base, stats, joueurs = collecter()
    suivi(f"{len(base['joueurs'])} joueurs, {len(stats)} noms de clubs utilisés.", debut)
    # Mots dans un autre ordre : mêmes équivalences que dans le jeu
    EQUIV.update(d.calculer_equivalences({d.cle_club(nom) for nom in stats}))
    a = partie_a(stats)
    suivi(f"Partie A terminée : {len(a)} groupes de fusions sûres.", debut)
    b_toutes = partie_b(stats, debut)
    # Paires refusées par toi (les deux noms écrits en face d'eux-mêmes dans fusions_clubs.json) : ignorées
    refus = {cle for cle, retenu in d.lire_fusions(d.FICHIER_FUSIONS).items() if d.cle_club(retenu) == cle}
    prouvees, b = [], []
    for nom_a, nom_b, raison in b_toutes:
        if d.cle_club(nom_a) in refus and d.cle_club(nom_b) in refus:
            continue
        communs, simultanes = preuves(joueurs, base["clubs"], stats, nom_a, nom_b)
        # Doublon prouvé (années d'arrivée communes) ou paire à examiner
        (prouvees if est_prouve(stats, nom_a, nom_b, simultanes) else b).append((nom_a, nom_b, raison, communs, simultanes))
    nb_auto = ecrire_fusions_auto(stats, [(p[0], p[1]) for p in prouvees])
    suivi(f"Preuves calculées : {len(prouvees)} doublons prouvés ({nb_auto} noms fusionnés), {len(b)} paires à examiner.", debut)
    c = partie_c(stats)
    suivi(f"Partie C terminée : {len(c)} couples réserve/féminin à ne pas fusionner.", debut)
    e_groupes, e_ambigus, e_orphelins, nom_de, nb_joueurs, e_regroupes, joueurs_par_cle, adultes = partie_e(stats)
    tiroirs = d._preparer_adultes(adultes)  # Classement des clubs principaux, pour proposer des parents possibles
    suivi(f"Partie E terminée : {len(e_groupes)} clubs avec équipes de jeunes rattachées. Écriture du rapport...", debut)
    lignes = [f"RAPPORT DES CLUBS - {len(stats)} noms de clubs, {len(base['joueurs'])} joueurs", "=" * 78, ""]
    # --- Partie A
    lignes += ["A. FUSIONS AUTOMATIQUES ET SÛRES (déjà appliquées dans le jeu)",
               "   Règle : mêmes mots, à FC / CF, formule officielle (Club de Fútbol, Football Club), sigle connu (PSG),",
               "   ponctuation, accents et tirets près, ou mêmes mots dans un autre ordre (UNAM Pumas / Pumas UNAM).",
               f"   {len(a)} groupes. Si l'un d'eux est un FAUX MÊME CLUB, dis-le moi.", ""]
    for noms in a:
        lignes.append("  - " + " = ".join(f"{n} ({len(stats[n]['joueurs'])})"
                                          for n in sorted(noms, key=lambda n: -len(stats[n]["joueurs"]))))
    # --- Partie B : doublons prouvés (appliqués automatiquement)
    lignes += ["", "B. DOUBLONS PROUVÉS (appliqués automatiquement dans le jeu via fusions_auto.json)",
               "   Preuve : au moins 3 joueurs (et 30 % du plus petit des deux clubs) ont les deux noms avec la même",
               "   année d'arrivée (à 1 an près). Deux clubs vraiment différents ne peuvent pas satisfaire cela.",
               f"   {len(prouvees)} paires. Pour REFUSER une fusion : écris les deux noms en face d'eux-mêmes dans",
               '   fusions_clubs.json, par exemple {"Nom A": "Nom A", "Nom B": "Nom B"}.', ""]
    for nom_a, nom_b, raison, communs, simultanes in sorted(prouvees, key=lambda p: -simultanes_total(p, stats)):
        lignes.append(f"  - {nom_a} ({len(stats[nom_a]['joueurs'])})  =  {nom_b} ({len(stats[nom_b]['joueurs'])})"
                      f"   [{simultanes} joueurs arrivés la même année dans les deux ; {raison}]")
    # --- Partie B2 : à examiner
    lignes += ["", "B2. À EXAMINER ENSEMBLE (non fusionnés : preuve insuffisante)",
               "   Attention : un même mot peut désigner des clubs de pays différents (FC Barcelona / Barcelona SC),",
               "   ou un club refondé (Wimbledon / AFC Wimbledon). 'Même année' élevé = probablement le même club",
               "   enregistré deux fois ; 0 = souvent deux clubs différents.", f"   {len(b)} paires.", ""]
    for numero, (nom_a, nom_b, raison, communs, simultanes) in enumerate(b, start=1):
        lignes.append(f"  B{numero}. {raison}")
        lignes.append(f"       {decrire(nom_a, stats[nom_a])}")
        lignes.append(f"       {decrire(nom_b, stats[nom_b])}")
        lignes.append(f"       joueurs en commun : {communs} ; arrivés la même année dans les deux : {simultanes}")
        lignes.append("")
    # --- Partie C
    lignes += ["C. À NE PAS FUSIONNER (équipes féminines)",
               f"   {len(c)} couples (club principal / équipe liée). Ils restent séparés.", ""]
    for principal, lie in c[:60]:
        lignes.append(f"  - {principal}  /  {lie}")
    if len(c) > 60:
        lignes.append(f"  ... et {len(c) - 60} autres")
    # --- Partie D
    lignes += ["", "D. VALIDER OU REFUSER UNE FUSION",
               "   Crée (ou complète) le fichier fusions_clubs.json à côté de donnees.py, au format :",
               '       {"Paris Saint Germain FC": "Paris Saint-Germain", "Bayern München": "Bayern Munich"}',
               "   Chaque ligne = un nom à remplacer, puis le nom à garder. Les deux deviennent le même club dans le jeu.",
               "   Pour REFUSER un rattachement d'équipe de jeunes de la partie E, mets le nom en face de lui-même :",
               '       {"Benfica U19": "Benfica U19"}',
               "   La base joueurs_brut.json n'est jamais modifiée : supprimer une ligne annule la fusion.", ""]
    # --- Partie E
    lignes += ["E. ÉQUIPES DE JEUNES ET RÉSERVES RATTACHÉES AU CLUB PRINCIPAL (déjà appliqué dans le jeu)",
               "   Règle : on retire U15 à U23, Youth, Juvenil, Primavera, II, B, C, 2, Castilla, Jong... du nom ; l'équipe liée",
               "   est rattachée au club principal de même nom (SL, AC, AS, SC... ignorés), de nom complet pour un nom abrégé",
               "   (DORTM 2 -> Borussia Dortmund) ou, pour un nom ambigu (Inter U19), au club principal que ses joueurs ont",
               "   rejoint ensuite. Sans preuve suffisante, RIEN n'est fusionné : le cas est listé plus bas pour qu'on tranche.",
               f"   {len(e_groupes)} clubs principaux. ⚠ = un autre club principal porte presque le même nom : vérifie.", ""]
    for parent, jeunes, autres in e_groupes:
        detail = ", ".join(f"{nom_de(j)} ({nb_joueurs(j)})" for j in jeunes)
        lignes.append(f"  - {nom_de(parent)} <- {detail}")
        if autres:
            lignes.append("        ⚠ autre club possible : " + ", ".join(nom_de(a) for a in autres))
    lignes += ["", f"   REGROUPÉES ENTRE ELLES faute de club principal SÛR ({len(e_regroupes)} clubs) : ex. Rapid U17 + Rapid II = Rapid",
               "   (parents possibles, sans preuve, entre crochets : à valider à la main)"]
    for base_nom, jeunes in sorted(e_regroupes, key=lambda r: -len(r[1]))[:200]:
        # Parents possibles (nom identique, abrégé ou orthographe proche), même sans joueur en commun
        possibles = [c for c in d.candidats_parents(jeunes[0], adultes, tiroirs)][:3]
        pistes = ("  [parents possibles : " + " / ".join(nom_de(c) for c in possibles) + "]") if possibles else ""
        lignes.append(f"  - {d.nom_sans_jeunes(base_nom).title() if base_nom.islower() else base_nom} <- " +
                      ", ".join(nom_de(j) for j in jeunes) + pistes)
    lignes += ["", f"   NON FUSIONNÉES - plusieurs clubs principaux possibles ({len(e_ambigus)}) :"]
    propositions = {}
    for jeune, possibles in sorted(e_ambigus.items(), key=lambda kv: -nb_joueurs(kv[0])):
        # Pour chaque possibilité, nombre de joueurs de l'équipe de jeunes qui ont aussi joué dans ce club
        details = []
        communs = []
        for possible in possibles[:5]:
            commun = len(joueurs_par_cle.get(jeune, set()) & joueurs_par_cle.get(possible, set()))
            communs.append((commun, possible))
            details.append(f"{nom_de(possible)} ({commun} en commun)")
        # Proposition à valider : le meilleur candidat, seulement s'il a au moins un joueur en commun
        # ET s'il est strictement devant le suivant (pas d'égalité)
        communs.sort(key=lambda couple: -couple[0])
        if communs and communs[0][0] >= 1 and (len(communs) == 1 or communs[0][0] > communs[1][0]):
            propositions[jeune] = nom_de(communs[0][1])
        lignes.append(f"  - {nom_de(jeune)} ({nb_joueurs(jeune)}) : " + " / ".join(details))
    # Fichier de propositions : à relire puis à copier (les lignes voulues) dans fusions_clubs.json
    if propositions:
        with open(os.path.join(DOSSIER, "fusions_jeunes_proposees.json"), "w", encoding="utf-8") as f:
            json.dump({nom_de(j): retenu for j, retenu in propositions.items()}, f, ensure_ascii=False, indent=1)
        lignes.append(f"   -> {len(propositions)} propositions écrites dans fusions_jeunes_proposees.json : relis-les, puis copie")
        lignes.append("      dans fusions_clubs.json les lignes que tu valides.")
    # Les équipes sans club principal sont déjà regroupées entre elles (voir plus haut) : pas de liste en double
    lignes += ["", '   Pour en rattacher une à la main : {"Inter U19": "Inter Milan"} dans fusions_clubs.json.',
               '   Pour regrouper ou rattacher un club "Rapid" à un club principal : {"Rapid": "SK Rapid Wien"}.']
    with open(FICHIER_RAPPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    suivi("TERMINÉ.", debut)
    print(f"Rapport écrit : {FICHIER_RAPPORT}")
    print(f"  A (fusions sûres déjà appliquées) : {len(a)} groupes")
    print(f"  B (doublons prouvés, fusionnés)   : {len(prouvees)} paires -> fusions_auto.json")
    print(f"  B2 (à examiner ensemble)          : {len(b)} paires")
    print(f"  C (réserves/féminines séparées)   : {len(c)} couples")
    print(f"  E (équipes de jeunes rattachées)  : {len(e_groupes)} clubs ; {len(e_regroupes)} regroupés entre eux ; "
          f"{len(e_ambigus)} ambigus")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
