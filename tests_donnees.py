# -*- coding: utf-8 -*-
"""
Tests automatiques de donnees.py : on vérifie que les règles sur les clubs marchent, sur des bases FICTIVES.

Lance ce fichier dans Thonny (bouton vert) après chaque changement de donnees.py ou de alias_clubs.json : il affiche une
ligne OK ou ECHEC par vérification, puis le bilan. Il n'utilise ni ta base, ni tes fichiers fusions_clubs.json et
transferts_recents.json, et n'écrase pas ton cache : tout se passe dans un dossier temporaire.
"""

# --- Importations -------------------------------------------------------------------

import json  # Écriture des bases de test
import os  # Chemins de fichiers
import tempfile  # Dossier temporaire

import donnees as d  # Module testé

# --- Isolation : le module n'utilise plus que des fichiers temporaires ----------------

DOSSIER = tempfile.mkdtemp(prefix="mercatrace_tests_")  # Dossier temporaire
d.FICHIER_CACHE = os.path.join(DOSSIER, "cache_index.pickle")  # Cache de test
d.FICHIER_FUSIONS = os.path.join(DOSSIER, "absent_fusions.json")  # Pas de fusions manuelles
d.FICHIER_FUSIONS_AUTO = os.path.join(DOSSIER, "absent_fusions_auto.json")  # Pas de fusions automatiques
d.FICHIER_TRANSFERTS = os.path.join(DOSSIER, "absent_transferts.json")  # Pas de transferts saisis
d.FICHIER_TRANSFERTS_IMPORTES = os.path.join(DOSSIER, "absent_importes.json")  # Pas de transferts importés
d.FICHIER_TRANSFERTS_FOURNIS = os.path.join(DOSSIER, "absent_transferts_fournis.json")  # Pas de liste fournie avec le jeu
d.FICHIER_FUSIONS_JOUEURS = os.path.join(DOSSIER, "absent_fusions_joueurs.json")  # Pas de décisions sur les joueurs

RESULTATS = []  # (nom du test, réussi ou non)


def verifier(nom, condition, detail=""):
    """Enregistre et affiche le résultat d'une vérification."""
    RESULTATS.append((nom, bool(condition)))
    print(("OK    " if condition else "ECHEC ") + nom + ("" if condition else f"  -> {detail}"))


def charger(clubs, joueurs, premiere_division=()):
    """Écrit une base de test dans le dossier temporaire et la charge (cache effacé avant).

    premiere_division : identifiants des clubs de 1re division (clubs « faciles »), comme dans joueurs_brut.json."""
    chemin = os.path.join(DOSSIER, "joueurs_test.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"clubs": clubs, "joueurs": joueurs, "premiere_division": list(premiere_division)}, f)
    if os.path.exists(d.FICHIER_CACHE):
        os.remove(d.FICHIER_CACHE)
    return d.charger_fichier(chemin)


def joueur(nom, passages, liens=1):
    """Joueur de test : passages = liste de (identifiant du club, début, fin)."""
    return {"nom": nom, "naissance": "1990-01-01", "liens": liens, "carriere": [list(p) for p in passages]}


# --- 1. Variantes d'écriture d'un même club (dictionnaire openfootball + règles de noms) -----------

def test_variantes():
    groupes = {
        "Manchester United": ["Man Utd", "Man. United", "Manchester U.", "Manchester Utd.", "Manchester United FC", "Manchester United Football Club"],
        "Newcastle": ["Newcastle", "Newcastle Utd.", "Newcastle United", "Newcastle United FC", "Newcastle United F.C."],
        "Wolves": ["Wolves", "Wolverhampton", "Wolverhampton Wanderers FC", "Wolverhampton Wanderers"],
        "Tottenham": ["Tottenham", "Spurs", "Tottenham Hotspur", "Tottenham Hotspur Football Club", "Tottenham Hotspur F.C."],
        "Leeds": ["Leeds", "Leeds United", "Leeds Utd", "Leeds United FC"],
        "Brighton": ["Brighton", "Brighton & Hove Albion", "Brighton and Hove Albion", "Brighton & Hove Albion FC"],
        "West Ham": ["West Ham", "West Ham United", "West Ham Utd"],
        "Chelsea": ["Chelsea", "Chelsea FC", "FC Chelsea", "Chelsea F.C.", "Chelsea Football Club", "CHELSEA FC"],
        "Arsenal": ["Arsenal", "Arsenal FC", "FC Arsenal", "Arsenal F.C.", "Arsenal Football Club"],
        "Bayern": ["Bayern München", "FC Bayern Munich", "Bayern Munich", "FC Bayern München", "Fußball-Club Bayern München e.V."],
        "Dortmund": ["Borussia Dortmund", "BVB", "Borussia Dortmund GmbH & Co. KGaA"],
        "Atlético": ["Atlético Madrid", "Atletico de Madrid", "Club Atlético de Madrid", "Atlético de Madrid"],
        "PSG": ["PSG", "Paris SG", "Paris Saint-Germain", "Paris Saint-Germain Football Club"],
        "Milan": ["AC Milan", "Associazione Calcio Milan", "A.C. Milan"],
        "Inter Milan": ["Inter Milan", "Football Club Internazionale Milano", "Internazionale"],
        "Cologne": ["1.FC Köln", "FC Cologne", "Köln"],
        "Marseille": ["Olympique Marseille", "Olympique de Marseille"],
    }
    for club, noms in groupes.items():
        cles = {n: d.cle_club(n) for n in noms}
        verifier(f"variantes de {club} = une seule clé", len(set(cles.values())) == 1, cles)
    # Clubs différents : ne jamais fusionner
    for a, b in [("Wimbledon", "AFC Wimbledon"), ("FC Barcelona", "Barcelona SC"), ("Union Berlin", "Union Saint-Gilloise"),
                 ("Arsenal", "Arsenal Tula"), ("Sporting CP", "Sporting Gijón"), ("Real Madrid", "Real Sociedad"),
                 ("Newcastle United", "Newcastle Jets"), ("Inter Milan", "Inter Miami CF"), ("Manchester United", "Manchester City"),
                 ("Bayern Munich", "Bayer Leverkusen"), ("FC United of Manchester", "Manchester United"), ("Dynamo Dresden", "Dynamo Kyiv")]:
        verifier(f"clubs différents : {a} / {b}", d.cle_club(a) != d.cle_club(b), d.cle_club(a))


# --- 2. Équipes de jeunes et réserves ---------------------------------------------------------

PAIRES = [
    ("Borussia Dortmund U19", "Borussia Dortmund"), ("DORTM 2", "Borussia Dortmund"), ("Dortmund II", "Borussia Dortmund"),
    ("B. Dortmund II", "Borussia Dortmund"), ("Dortmund A-Jugend", "Borussia Dortmund"), ("Bayern Munich II", "FC Bayern Munich"),
    ("FC Bayern Munich Amateure", "FC Bayern Munich"), ("Real Madrid Castilla", "Real Madrid"), ("Real Madrid C", "Real Madrid"),
    ("R. Madrid C", "Real Madrid"), ("FC Barcelona B", "FC Barcelona"), ("Barcelona Atlètic", "FC Barcelona"), ("Barça Infantil", "FC Barcelona"),
    ("Atl. Madrid B", "Atlético de Madrid"), ("Man Utd U21", "Manchester United"), ("Manchester City EDS", "Manchester City"),
    ("PSG U19", "Paris Saint-Germain"), ("PSG Youngs", "Paris Saint-Germain"), ("PSG Young Team", "Paris Saint-Germain"),
    ("Paris SG II", "Paris Saint-Germain"), ("Juventus Next Gen", "Juventus FC"), ("Milan Futuro", "AC Milan"),
    ("Jong Ajax", "AFC Ajax"), ("Ajax Onder 21", "AFC Ajax"), ("Feyenoord O19", "Feyenoord"), ("Spurs U18", "Tottenham Hotspur"),
    ("Bilbao Athletic", "Athletic Bilbao"), ("Valencia Mestalla", "Valencia CF"), ("VfL Wolfsb. II", "VfL Wolfsburg"),
    ("Eint. Frankfurt U19", "Eintracht Frankfurt"), ("Bor. M'gladbach II", "Borussia Mönchengladbach"),
    ("1.FC Nürn. II", "1.FC Nürnberg"), ("Sporting CP B", "Sporting CP"), ("Benfica Sub-23", "SL Benfica"),
    ("Chelsea U21", "Chelsea FC"), ("Arsenal U23", "Arsenal FC"), ("Liverpool U18", "Liverpool FC"),
    # Abréviations écrites par Transfermarkt : "Yth." (youth), "Jgd." (Jugend), "Res." (reserves), "You", "Y", "Y17", "S15", "Jeugd", "Gio.", "For."
    ("Lorient Yth.", "FC Lorient"), ("Tijuana Jgd.", "Club Tijuana"), ("Kitchee Res.", "Kitchee"), ("Real Oviedo You", "Real Oviedo"),
    ("Marítimo Y", "CS Marítimo"), ("Vizela Y17", "FC Vizela"), ("Famalicão S15", "FC Famalicão"), ("Excelsior Jeugd", "Excelsior"),
    ("Renate Gio.", "Renate"), ("Toulouse For.", "FC Toulouse"), ("Barcelona Atl.", "FC Barcelona"),
]


def test_jeunes():
    clubs, joueurs, ids = {}, {}, {}

    def cid(nom):
        if nom not in ids:
            ids[nom] = str(len(ids) + 1)
            clubs[ids[nom]] = nom
        return ids[nom]

    for k, (jeune, parent) in enumerate(PAIRES):
        # Un joueur passé par l'équipe liée puis par le club principal (preuve), un autre seulement au club principal
        joueurs[f"p{k}"] = joueur(f"Jeune {k}", [(cid(jeune), "2010", "2013"), (cid(parent), "2013", "2018")])
        joueurs[f"q{k}"] = joueur(f"Autre {k}", [(cid(parent), "2015", "2019")])
    charger(clubs, joueurs)
    for k, (jeune, parent) in enumerate(PAIRES):
        reconnu = d.est_equipe_jeunes_cle(d.cle_club(jeune))
        une_ligne = len(d.carriere_affichee(f"p{k}")) == 1
        verifier(f"jeune/réserve : {jeune} -> {parent}", reconnu and une_ligne, f"reconnue={reconnu}, carrière={d.carriere_affichee(f'p{k}')}")
    # Aucun vrai club pris pour une équipe de jeunes
    for nom in ["Young Boys", "Boca Juniors", "Argentinos Juniors", "Schalke 04", "Mainz 05", "Hamburger SV", "Sporting CP", "Club Brugge KV", "Real Madrid"]:
        verifier(f"vrai club non confondu : {nom}", not d.est_equipe_jeunes_cle(d.cle_club(nom)))


# --- 2 ter. Rattachement par les joueurs en commun quand le nom ne suffit pas ---------------------------------

def test_rattachement_par_joueurs():
    clubs = {"dz": "GNK Dinamo Zagreb", "lz": "NK Lokomotiva Zagreb", "dy": "Din. Zagreb U19",
             "bj": "Club Atlético Boca Juniors", "by": "CABJ U20",
             "hm": "Heart of Midlothian FC", "hp": "Hearts of Pine", "hy": "Hearts U18",
             "aj": "Ajax Amsterdam", "zb": "Zeeburgia Yth"}
    joueurs = {}
    # 10 jeunes du Din. Zagreb U19 : 6 passent ensuite au Dinamo, 4 à la Lokomotiva (le Dinamo doit gagner)
    for i in range(10):
        joueurs[f"dy{i}"] = joueur(f"Zagreb {i}", [("dy", "2010", "2012"), ("dz" if i < 6 else "lz", "2012", "2016")])
    # 5 jeunes du CABJ U20, tous passés ensuite à Boca : le sigle CABJ = Club Atlético Boca Juniors
    for i in range(5):
        joueurs[f"by{i}"] = joueur(f"Boca {i}", [("by", "2010", "2012"), ("bj", "2012", "2016")])
    # 5 jeunes de Hearts U18, passés ensuite à Heart of Midlothian (et aucun à Hearts of Pine, au nom pourtant plus proche)
    for i in range(5):
        joueurs[f"hy{i}"] = joueur(f"Hearts {i}", [("hy", "2010", "2012"), ("hm", "2012", "2016")])
    joueurs["pine"] = joueur("Joueur de Pine", [("hp", "2020", "2022")])
    # 5 jeunes de Zeeburgia (club formateur d'Amsterdam), tous partis à l'Ajax : noms sans rapport, pas de rattachement
    for i in range(5):
        joueurs[f"zb{i}"] = joueur(f"Zeeburgia {i}", [("zb", "2010", "2012"), ("aj", "2012", "2016")])
    charger(clubs, joueurs)
    # Premier club affiché de chaque joueur (son équipe de jeunes, une fois rattachée)
    premier = lambda qid: d.carriere_affichee(qid)[0][2]
    verifier("Din. Zagreb U19 -> GNK Dinamo Zagreb (joueurs + début de nom)", premier("dy9") == "GNK Dinamo Zagreb", d.carriere_affichee("dy9"))
    verifier("CABJ U20 -> Boca Juniors (joueurs + sigle)", premier("by0") == "Club Atlético Boca Juniors", d.carriere_affichee("by0"))
    verifier("Hearts U18 -> Heart of Midlothian et pas Hearts of Pine", premier("hy0") == "Heart of Midlothian FC", d.carriere_affichee("hy0"))
    verifier("Zeeburgia n'est pas rattaché à l'Ajax (noms sans rapport)", premier("zb0") == "Zeeburgia", d.carriere_affichee("zb0"))
    # Tests directs du lien de nom
    verifier("nom compatible : din zagreb / gnk dinamo zagreb", d._nom_compatible("din zagreb", "gnk dinamo zagreb", ()))
    verifier("nom NON compatible : bristol city / bath city (mot trop courant)", not d._nom_compatible("bristol city", "bath city", ()))


# --- 3 bis. Un vrai club n'est pas un « nom court » (FC Barcelona / Barcelona SC de Guayaquil) ----------------

def test_vrai_club_pas_nom_court():
    # Identifiants Transfermarkt (chiffres) : FC Barcelona (clé "barcelona"), Barcelona SC de Guayaquil, et deux petits
    # clubs de Wikidata ("Barcelona EC", "Barcelona BA") qui faisaient croire que "barcelona" était un nom court ambigu
    clubs = {"131": "FC Barcelona", "3523": "Barcelona SC", "wd:Q1": "Barcelona EC", "wd:Q2": "Barcelona BA",
             "221": "Santos Futebol Clube", "1403": "Santos Laguna", "wd:Q3": "Santos Tartu"}
    joueurs = {}
    # 12 joueurs du FC Barcelona (au moins NOMS_COURTS_VRAI_CLUB passages), dont « Messi »
    for i in range(12):
        joueurs[f"b{i}"] = joueur(f"Barcelone {i}", [("131", "2005", "2010")])
    # 150 joueurs de Guayaquil : sans la correction, ce club « nettement plus peuplé » récupérait les passages du Barça
    for i in range(150):
        joueurs[f"g{i}"] = joueur(f"Guayaquil {i}", [("3523", "2005", "2010")])
    joueurs["w1"] = joueur("Wikidata 1", [("wd:Q1", "1970", "1972")])
    joueurs["w2"] = joueur("Wikidata 2", [("wd:Q2", "1970", "1972")])
    # Même chose pour Santos : 12 joueurs de Santos FC, 150 de Santos Laguna
    for i in range(12):
        joueurs[f"s{i}"] = joueur(f"Santos {i}", [("221", "2009", "2013")])
    for i in range(150):
        joueurs[f"l{i}"] = joueur(f"Laguna {i}", [("1403", "2009", "2013")])
    joueurs["w3"] = joueur("Wikidata 3", [("wd:Q3", "1970", "1972")])
    charger(clubs, joueurs)
    verifier("FC Barcelona reste FC Barcelona (pas Barcelona SC)", d.carriere_affichee("b0")[0][2] == "FC Barcelona", d.carriere_affichee("b0"))
    verifier("Santos FC reste Santos (pas Santos Laguna)", d.carriere_affichee("s0")[0][2] == "Santos Futebol Clube", d.carriere_affichee("s0"))


# --- 3. Inter : Milan ou Miami, joueur par joueur ----------------------------------------------

def test_inter():
    clubs = {"46": "Inter", "wd:1": "Inter Milan", "69261": "Inter Miami CF"}
    # Inter Milan : 450 joueurs ; Inter Miami : 40 joueurs, tous arrivés depuis 2020 (les dates ne sont fiables qu'à partir de 30 joueurs)
    joueurs = {f"m{i}": joueur(f"Milaniste {i}", [("wd:1", str(1990 + i % 25), str(1992 + i % 25))]) for i in range(450)}
    joueurs.update({f"f{i}": joueur(f"Floridien {i}", [("69261", str(2020 + i % 4), str(2022 + i % 4))]) for i in range(40)})
    joueurs["c1"] = joueur("Ancien sans preuve", [("46", "2005", "2010")])
    joueurs["c2"] = joueur("Messi test", [("46", "2023", None), ("69261", "2023", None)])
    joueurs["c3"] = joueur("Récent sans preuve", [("46", "2022", "2024")])
    joueurs["c4"] = joueur("Les deux", [("46", "2010", "2012"), ("wd:1", "2011", "2012"), ("69261", "2023", None)])
    charger(clubs, joueurs)
    verifier("Inter : un passage de 2005 est Inter Milan", d.carriere_affichee("c1")[0][2] == "Inter Milan", d.carriere_affichee("c1"))
    verifier("Inter : un joueur passé par Miami reste à Inter Miami", d.carriere_affichee("c2")[0][2] == "Inter Miami CF", d.carriere_affichee("c2"))
    verifier("Inter : club nettement plus peuplé = Inter Milan", d.carriere_affichee("c3")[0][2] == "Inter Milan", d.carriere_affichee("c3"))
    verifier("Inter : joueur des deux clubs départagé par la date", [n for _, _, n in d.carriere_affichee("c4")] == ["Inter Milan", "Inter Miami CF"], d.carriere_affichee("c4"))


# --- 3 bis. Rattachement forcé : sigle (RM Castilla) et équipe sans club mère (Jeju United U18) ------

def test_rattachement_force():
    clubs = {"r1": "Real Madrid", "r2": "Racing Mulhouse", "c1": "RM Castilla", "j1": "Jeju United U18", "j2": "JEF United", "e1": "Excelsior Jeugd"}
    joueurs = {}
    # 6 joueurs passés par RM Castilla puis Real Madrid : la preuve désigne Real Madrid et pas Racing Mulhouse (initiales aussi compatibles)
    for i in range(6):
        joueurs[f"c{i}"] = joueur(f"Castilla {i}", [("c1", "2010", "2012"), ("r1", "2012", "2016")])
    joueurs["m"] = joueur("Mulhousien", [("r2", "2000", "2002")])
    # Une équipe de jeunes sans club mère (Jeju) ne doit PAS être rattachée à un club à l'orthographe seulement proche (JEF United)
    joueurs["j"] = joueur("Jeune de Jeju", [("j1", "2015", "2017")])
    joueurs["f"] = joueur("Joueur JEF", [("j2", "2015", "2017")])
    joueurs["e"] = joueur("Jeune Excelsior", [("e1", "2015", "2017")])
    charger(clubs, joueurs)
    verifier("RM Castilla -> Real Madrid (initiales + joueurs)", d.carriere_affichee("c0")[0][2] == "Real Madrid", d.carriere_affichee("c0"))
    verifier("Jeju United U18 n'est pas rattaché à JEF United", d.carriere_affichee("j")[0][2] != "JEF United", d.carriere_affichee("j"))
    verifier("Jeju United U18 devient « Jeju United » (sans marqueur)", d.carriere_affichee("j")[0][2] == "Jeju United", d.carriere_affichee("j"))
    verifier("Excelsior Jeugd devient « Excelsior »", d.carriere_affichee("e")[0][2] == "Excelsior", d.carriere_affichee("e"))
    verifier("aucun club jeune/réserve ne reste jouable", not [c for c in d.JOUEURS_PAR_CLUB if d.est_equipe_jeunes_cle(c)], list(d.JOUEURS_PAR_CLUB))


# --- 3 ter. Niveau Facile de Parcours mystère : seuls les clubs de 1re division sont montrés -----------

def test_niveau_facile():
    import moteur_parcours as mp
    import telecharger_transfermarkt as tm
    # Détection des clubs de 1re division : 12 joueurs actifs minimum, saison la plus récente, championnat « facile »
    lignes = [{"player_id": f"a{i}", "current_club_id": "c1", "current_club_domestic_competition_id": "GB1", "last_season": "2025"} for i in range(13)]
    lignes += [{"player_id": f"b{i}", "current_club_id": "c2", "current_club_domestic_competition_id": "GB1", "last_season": "2025"} for i in range(3)]   # trop peu
    lignes += [{"player_id": f"c{i}", "current_club_id": "c3", "current_club_domestic_competition_id": "GB1", "last_season": "2018"} for i in range(20)]  # ancienne saison
    lignes += [{"player_id": f"d{i}", "current_club_id": "c4", "current_club_domestic_competition_id": "TR1", "last_season": "2025"} for i in range(20)]  # championnat non facile
    verifier("clubs de 1re division : seul c1 est retenu", tm.clubs_premiere_division(lignes) == ["c1"], tm.clubs_premiere_division(lignes))
    # Le niveau Facile ne montre que les clubs faciles ; les autres niveaux montrent tout
    clubs = {"c1": "Real Madrid", "c2": "FC Barcelona", "c3": "Chelsea FC", "c4": "Club Obscur", "c5": "Autre Inconnu"}
    joueurs = {"p": joueur("Joueur test", [("c4", "2000", "2002"), ("c1", "2002", "2005"), ("c5", "2005", "2007"), ("c2", "2007", "2010"), ("c3", "2010", "2014")])}
    charger(clubs, joueurs, premiere_division=["c1", "c2", "c3"])
    facile = [ligne[2] for ligne in mp.lignes_du_niveau("p", "Facile")]
    verifier("niveau Facile : seuls les clubs de 1re division", facile == ["Real Madrid", "FC Barcelona", "Chelsea FC"], facile)
    verifier("niveau Moyen : tous les clubs", len(mp.lignes_du_niveau("p", "Moyen")) == 5, mp.lignes_du_niveau("p", "Moyen"))
    verifier("niveau Facile : le premier indice est un club de 1re division", mp.construire_indices("p", "Facile")[0].endswith("Real Madrid"), mp.construire_indices("p", "Facile"))
    # Sans liste de clubs faciles (ancien fichier), rien n'est filtré
    charger(clubs, joueurs)
    verifier("sans liste de clubs faciles : rien n'est filtré", len(mp.lignes_du_niveau("p", "Facile")) == 5, mp.lignes_du_niveau("p", "Facile"))


# --- 4. Équipe de jeunes ambiguë (Manchester U19) et noms courts rapprochés par les joueurs ----------

def test_ambigus_et_noms_courts():
    clubs = {"281": "Manchester City", "985": "Manchester United", "j1": "Manchester U19", "62": "Manchester 62", "f1": "FC United of Manchester"}
    joueurs = {"a": joueur("Jeune City", [("j1", "2005", "2007"), ("281", "2007", "2012")]), "b": joueur("Jeune uniquement U19", [("j1", "2005", "2007")]),
               "c": joueur("Jeune United", [("j1", "2005", "2007"), ("985", "2007", "2012")]), "x": joueur("Joueur 62", [("62", "2000", "2003")])}
    # City et United sont plus peuplés que « Manchester 62 » : en l'absence de preuve, le plus peuplé est le plus probable
    for i in range(4):
        joueurs[f"city{i}"] = joueur(f"Citizen {i}", [("281", "2000", "2003")])
        joueurs[f"utd{i}"] = joueur(f"Red {i}", [("985", "2000", "2003")])
    charger(clubs, joueurs)
    suggestions = [d.NOMS_CLUBS[c] for c in d.suggestions_clubs("manch")]
    verifier("Manchester U19 n'est plus proposé comme club", not any("U19" in n for n in suggestions), suggestions)
    verifier("Manchester U19 n'est plus masqué : il est rattaché à un club mère", not d.JEUNES_MASQUES, d.JEUNES_MASQUES)
    verifier("aucun club jeune/réserve ne reste jouable", not [c for c in d.JOUEURS_PAR_CLUB if d.est_equipe_jeunes_cle(c)], list(d.JOUEURS_PAR_CLUB))
    verifier("joueur uniquement U19 : rattaché à un club Manchester", [n for _, _, n in d.carriere_affichee("b")][0] in ("Manchester City", "Manchester United"), d.carriere_affichee("b"))
    verifier("joueur de U19 puis United garde Manchester United", d.carriere_affichee("c")[0][2] == "Manchester United", d.carriere_affichee("c"))
    verifier("joueur de U19 puis City garde Manchester City", d.carriere_affichee("a")[0][2] == "Manchester City", d.carriere_affichee("a"))
    # Noms courts : deux sources, sans numéro Transfermarkt ; vrais clubs différents séparés
    clubs = {"n1": "Newcastle", "n2": "Newcastle United F.C.", "t1": "Tottenham", "t2": "Tottenham Hotspur F.C.", "a1": "Arsenal", "a2": "AFC Arsenal",
             "w1": "Wimbledon", "w2": "AFC Wimbledon"}
    joueurs, n = {}, 0
    for court, long in (("n1", "n2"), ("t1", "t2"), ("a1", "a2")):
        for i in range(120):
            n += 1; joueurs[f"s{n}"] = joueur(f"Seul {n}", [(court, str(2000 + i % 15), str(2003 + i % 15))])
        for i in range(40):
            n += 1; joueurs[f"d{n}"] = joueur(f"Double {n}", [(court, str(2001 + i % 15), str(2004 + i % 15)), (long, str(2001 + i % 15), str(2004 + i % 15))])
    for i in range(40):
        n += 1; joueurs[f"w{n}"] = joueur(f"Wim {n}", [("w1", "1995", "1998")]); n += 1; joueurs[f"v{n}"] = joueur(f"AFC {n}", [("w2", "2005", "2010")])
    for i in range(6):
        n += 1; joueurs[f"m{n}"] = joueur(f"Passé {n}", [("w1", "1996", "1999"), ("w2", "2005", "2008")])
    charger(clubs, joueurs)
    noms = {d.NOMS_CLUBS[c] for c in d.JOUEURS_PAR_CLUB}
    verifier("Newcastle et Newcastle United F.C. = un seul club", sum("Newcastle" in x for x in noms) == 1, noms)
    verifier("Tottenham et Tottenham Hotspur F.C. = un seul club", sum("Tottenham" in x for x in noms) == 1, noms)
    verifier("Arsenal et AFC Arsenal = un seul club", sum("Arsenal" in x for x in noms) == 1, noms)
    verifier("Wimbledon et AFC Wimbledon restent deux clubs", sum("Wimbledon" in x for x in noms) == 2, noms)
    verifier("le club fusionné s'affiche avec le nom complet et sans points", "Newcastle United FC" in noms, noms)


# --- 5. Orthographe proche (dernier recours) : seulement avec preuve par les joueurs ------------------

def test_orthographe():
    clubs = {
        # Vrai doublon : deux translittérations qu'aucun synonyme connu ne relie ("peterburg" / "petersburg" n'est
        # pas dans SYNONYMES_MOTS) ; 6 joueurs ont le même séjour dans les deux -> preuve suffisante
        "o1": "Zenit Sankt-Peterburg", "o2": "Zenit St Petersburg",
        # Faux ami : deux clubs INVENTÉS à l'orthographe très proche (ressemblance >= 0,88) mais SANS AUCUN joueur
        # en commun -> doit rester deux clubs séparés (l'orthographe seule ne suffit jamais)
        "f1": "Clairefontaine Wanderers", "f2": "Clairefontaine Wandereurs",
    }
    joueurs = {}
    for i in range(6):
        joueurs[f"dup{i}"] = joueur(f"Doublon {i}", [("o1", str(2000 + i), str(2003 + i)), ("o2", str(2000 + i), str(2003 + i))])
    for i in range(30):
        joueurs[f"a{i}"] = joueur(f"Alpha {i}", [("f1", str(2000 + i % 10), str(2003 + i % 10))])
    for i in range(30):
        joueurs[f"b{i}"] = joueur(f"Beta {i}", [("f2", str(2010 + i % 10), str(2013 + i % 10))])
    charger(clubs, joueurs)
    noms = {d.NOMS_CLUBS[c] for c in d.JOUEURS_PAR_CLUB}
    verifier("orthographe proche + preuve : Zenit Sankt-Peterburg et Zenit St Petersburg ne font qu'un club",
             sum("Peterburg" in n or "Petersburg" in n for n in noms) == 1, noms)
    verifier("orthographe proche SANS preuve : deux clubs inventés restent séparés",
             sum("Clairefontaine" in n for n in noms) == 2, noms)


# --- 6. Carrières : passages en double regroupés --------------------------------------------------

def test_carrieres():
    clubs = {"1": "FC Barcelona", "2": "Barcelona", "3": "Barcelona U19", "4": "Getafe CF", "5": "Chelsea FC", "6": "Chelsea"}
    cas = {
        "doublon exact": ([("1", "2010", "2014"), ("2", "2010", "2014")], 1),
        "doublon décalé d'un an": ([("1", "2010", "2014"), ("2", "2011", "2014")], 1),
        "jeunes puis équipe première": ([("3", "2008", "2010"), ("1", "2010", "2016")], 1),
        "vrai retour après un prêt": ([("1", "2005", "2008"), ("4", "2008", "2009"), ("2", "2009", "2012")], 3),
        "fin connue contre en cours": ([("5", "2023", None), ("6", "2023", "2026")], 1),
    }
    joueurs = {nom: joueur(nom, passages) for nom, (passages, _) in cas.items()}
    charger(clubs, joueurs)
    for nom, (_, attendu) in cas.items():
        lignes = d.carriere_affichee(nom)
        verifier(f"carrière : {nom} -> {attendu} ligne(s)", len(lignes) == attendu, lignes)


# --- 6 bis. Noms de clubs des légendes (Wikidata) et réserves écrites au milieu du nom -----------------

def test_noms_legendes():
    import mise_a_jour_wikidata as mw  # Fonction est_selection() (filtre des sélections nationales)
    # Équipes liées écrites comme sur Wikidata ou à la russe : chacune doit être rattachée à son club mère
    paires = [("Manchester City F.C. Elite Development Squad", "Manchester City"), ("R.S.C. Anderlecht Futures", "RSC Anderlecht"),
              ("Galatasaray A2", "Galatasaray"), ("Hellas Verona Youth Sector", "Hellas Verona"),
              ("FC Spartak-2 Moscow", "Spartak Moscow"), ("FC Karpaty-3 Lviv", "Karpaty Lviv"), ("FC Flora II Tallinn", "FC Flora"),
              ("Castilla CF", "Real Madrid"), ("Arsenal F.C. Reserves", "Arsenal FC")]
    clubs, joueurs = {}, {}
    for k, (jeune, mere) in enumerate(paires):
        # Deux identifiants par paire : l'équipe liée (j...) et le club mère (m...)
        clubs[f"j{k}"], clubs[f"m{k}"] = jeune, mere
        # Une légende passée SEULEMENT par l'équipe liée (aucun joueur en commun : seul le nom peut la rattacher)
        joueurs[f"l{k}"] = joueur(f"Légende {k}", [(f"j{k}", "1970", "1972")])
        # Un joueur du club mère, pour qu'il existe dans la base
        joueurs[f"a{k}"] = joueur(f"Adulte {k}", [(f"m{k}", "1975", "1980")])
    charger(clubs, joueurs)
    for k, (jeune, mere) in enumerate(paires):
        affiche = d.carriere_affichee(f"l{k}")[0][2]
        verifier(f"légende : {jeune} -> {mere}", affiche == mere, affiche)
    # Noms affichés : le « C » de « F.C. » n'est pas un marqueur d'équipe C, et le « II » de Willem II reste
    verifier("nom : Arsenal F.C. reste Arsenal F.C.", d.nom_sans_jeunes("Arsenal F.C.") == "Arsenal F.C.", d.nom_sans_jeunes("Arsenal F.C."))
    verifier("nom : Liverpool F.C. Reserves and Academy -> Liverpool F.C.",
             d.nom_sans_jeunes("Liverpool F.C. Reserves and Academy") == "Liverpool F.C.", d.nom_sans_jeunes("Liverpool F.C. Reserves and Academy"))
    verifier("nom : Willem II U19 -> Willem II", d.nom_sans_jeunes("Willem II U19") == "Willem II", d.nom_sans_jeunes("Willem II U19"))
    # Vrais clubs qui ne doivent PAS être pris pour des réserves
    for nom in ["Willem II Tilburg", "Sportivo 2 de Mayo", "Club Atlético 3 de Febrero", "Ajax Cape Town", "Paris 13 Atl."]:
        verifier(f"vrai club non confondu : {nom}", not d.est_equipe_jeunes_cle(d.cle_club(nom)))
    # Filtre des sélections : l'OM et l'OL sont des clubs, « France national football team » une sélection
    for nom in ["Olympique de Marseille", "Olympique Lyonnais", "Sydney Olympic FC", "FC Internazionale Milano"]:
        verifier(f"club gardé (pas une sélection) : {nom}", not mw.est_selection(nom))
    for nom in ["France national football team", "France national under-21 football team", "Great Britain Olympic football team",
                "équipe de France de football"]:
        verifier(f"sélection écartée : {nom}", mw.est_selection(nom))


# --- 7. Cache de démarrage --------------------------------------------------------------------

def test_cache():
    clubs = {"1": "FC Barcelona", "2": "Paris Saint-Germain"}
    joueurs = {"a": joueur("Messi", [("1", "2004", "2021"), ("2", "2021", "2023")])}
    charger(clubs, joueurs)
    avant = (sorted(d.NOMS_CLUBS.items()), sorted(d.CLE_PAR_ID.items()))
    # Deuxième chargement SANS effacer le cache : doit donner exactement le même résultat
    d.JOUEURS.clear(); d.CLUBS.clear(); d.NOMS_CLUBS.clear(); d.CLE_PAR_ID.clear()
    d.charger_fichier(os.path.join(DOSSIER, "joueurs_test.json"))
    apres = (sorted(d.NOMS_CLUBS.items()), sorted(d.CLE_PAR_ID.items()))
    verifier("cache : même résultat qu'un chargement complet", avant == apres)


# --- 8. Joueurs en double (fusion_joueurs.py) ----------------------------------------------------

def test_doublons_joueurs():
    clubs = {"1": "Right to Dream", "2": "FC Nordsjælland", "3": "AFC Ajax", "4": "West Ham United", "5": "Beşiktaş",
             "6": "Feyenoord", "7": "Arsenal FC"}

    def fiche(nom, naissance, passages, liens=1):
        # Joueur de test avec sa propre date de naissance
        return {"nom": nom, "naissance": naissance, "liens": liens, "carriere": [list(p) for p in passages]}

    joueurs = {
        # Kudus : fiche Transfermarkt + fiche Wikidata écrite autrement, avec Right to Dream en plus
        "543499": fiche("Mohammed Kudus", "2000-08-02", [("2", "2018", "2020"), ("3", "2020", "2023"), ("4", "2023", None)], 50),
        "wd:Q1": fiche("Mohamed Kudus", "2000-08-02", [("1", "2015", "2018"), ("2", "2018", "2020")], 10),
        # Jumeaux : même nom de famille, même date, prénoms différents -> jamais fusionnés
        "1791": fiche("Halil Altintop", "1982-12-08", [("5", "2000", "2003")]),
        "1792": fiche("Hamit Altintop", "1982-12-08", [("5", "2000", "2003")]),
        # Deuxième nom en plus d'un côté -> même joueur
        "10": fiche("Ricardo Quaresma", "1983-09-26", [("5", "2010", "2012")]),
        "wd:Q2": fiche("Ricardo Andrade Quaresma", "1983-09-26", [("3", "2005", "2006")]),
        # Même nom mais dates différentes -> deux joueurs différents
        "20": fiche("Jan Jansen", "1990-01-01", [("6", "2010", "2012")]),
        "21": fiche("Jan Jansen", "1995-05-05", [("3", "2015", "2017")]),
        # Même nom, même date, mais refusé dans tes décisions
        "30": fiche("Paul Martin", "1999-09-09", [("7", "2018", "2020")]),
        "31": fiche("Paul Martin", "1999-09-09", [("6", "2019", "2021")]),
    }
    # Tes décisions : refuser la fusion des deux Paul Martin
    with open(d.FICHIER_FUSIONS_JOUEURS, "w", encoding="utf-8") as f:
        json.dump({"30": "30"}, f)
    try:
        charger(clubs, joueurs)
    finally:
        os.remove(d.FICHIER_FUSIONS_JOUEURS)
    verifier("doublons : Mohamed Kudus fusionné dans Mohammed Kudus", "wd:Q1" not in d.JOUEURS and "543499" in d.JOUEURS)
    verifier("doublons : nom Transfermarkt gardé", d.JOUEURS["543499"]["nom"] == "Mohammed Kudus")
    clubs_kudus = [nom for _, _, nom in d.carriere_affichee("543499")]
    verifier("doublons : Kudus récupère Right to Dream", "Right to Dream" in clubs_kudus, clubs_kudus)
    verifier("doublons : Nordsjælland pas en double", len(clubs_kudus) == 4, clubs_kudus)
    verifier("doublons : jumeaux Altintop jamais fusionnés", "1791" in d.JOUEURS and "1792" in d.JOUEURS)
    verifier("doublons : jumeaux listés à vérifier", any(p[0] == "jumeaux" for p in d.RESUME_DOUBLONS_JOUEURS["douteux"]))
    verifier("doublons : deuxième nom en plus fusionné", "wd:Q2" not in d.JOUEURS and "10" in d.JOUEURS)
    verifier("doublons : homonymes nés à des dates différentes gardés", "20" in d.JOUEURS and "21" in d.JOUEURS)
    verifier("doublons : refus de fusion respecté", "30" in d.JOUEURS and "31" in d.JOUEURS)
    verifier("doublons : recherche ne propose qu'un Kudus", len([q for q in d.chercher("kudus")]) == 1, d.chercher("kudus"))


# --- 9. Transferts saisis à la main : nom court du club et liste fournie avec le .exe -----------------------

def test_transferts_manuels():
    # Base fictive : le vrai Inter Miami porte son nom officiel Transfermarkt, l'Inter Milan est bien plus peuplé
    clubs = {"985": "Manchester United", "69261": "Club Internacional de Fútbol Miami", "46": "Inter Milan",
             "583": "Paris Saint-Germain", "1": "Manchester City"}
    joueurs = {"16306": joueur("Casemiro", [("985", "2022", None)], liens=5),
               "28003": joueur("Lionel Messi", [("583", "2021", "2023"), ("69261", "2023", None)], liens=9),
               "9": joueur("Rodri", [("1", "2019", None)], liens=4)}
    # 20 joueurs de l'Inter Milan et 6 de l'Inter Miami (pour le comptage des clubs les plus peuplés)
    joueurs.update({f"im{i}": joueur(f"Milan {i}", [("46", "2015", "2018")]) for i in range(20)})
    joueurs.update({f"mi{i}": joueur(f"Miami {i}", [("69261", "2021", None)]) for i in range(6)})
    # Liste fournie avec le jeu (le dépôt) : Casemiro à l'Inter Miami ; ta copie locale : Rodri au Barça
    fournis = os.path.join(DOSSIER, "transferts_fournis_test.json")
    locale = os.path.join(DOSSIER, "transferts_locaux_test.json")
    with open(fournis, "w", encoding="utf-8") as f:
        json.dump([{"joueur": "Casemiro", "club": "Inter Miami CF", "annee": 2026}], f)
    with open(locale, "w", encoding="utf-8") as f:
        json.dump([{"joueur": "Rodri", "club": "FC Barcelona", "annee": 2026}], f)
    # Le module lit ces deux fichiers le temps du test (comme un .exe : deux fichiers différents)
    anciens = d.FICHIER_TRANSFERTS, d.FICHIER_TRANSFERTS_FOURNIS
    d.FICHIER_TRANSFERTS, d.FICHIER_TRANSFERTS_FOURNIS = locale, fournis
    try:
        charger(clubs, joueurs)
    finally:
        d.FICHIER_TRANSFERTS, d.FICHIER_TRANSFERTS_FOURNIS = anciens
        os.remove(fournis)
        os.remove(locale)
    dernier = d.JOUEURS["16306"]["carriere"][-1]
    verifier("transferts : Casemiro rejoint le VRAI Inter Miami (celui de Messi)", dernier[0] == "69261", dernier)
    verifier("transferts : passage à United fermé en 2026", d.JOUEURS["16306"]["carriere"][0][2] == "2026", d.JOUEURS["16306"]["carriere"])
    verifier("transferts : aucun club « Inter Miami CF » en double", not any(c.startswith("manuel:inter") for c in d.CLUBS), sorted(d.CLUBS))
    cles = d.chercher_clubs("Inter Miami")
    verifier("transferts : « Inter Miami » ne propose qu'un club", len(cles) == 1, cles)
    verifier("transferts : Casemiro et Messi dans le même club", cles and {"16306", "28003"} <= set(d.JOUEURS_PAR_CLUB[cles[0]]), cles)
    verifier("transferts : la copie locale s'applique aussi (Rodri au Barça)", d.carriere_affichee("9")[-1][2] == "FC Barcelona", d.carriere_affichee("9"))


# --- Nettoyage final de la base (telecharger_transfermarkt.py) ---------------------------------

def test_nettoyage():
    """Noms avec caractères invisibles et années impossibles, corrigés avant l'écriture de joueurs_brut.json."""
    # Imports ici : ces modules ne sont utiles qu'à ce test
    import telecharger_transfermarkt as t  # Module testé (fonction nettoyer_base)
    from datetime import date  # Pour connaître l'année en cours
    # Année en cours, pour fabriquer des années « futures »
    an = date.today().year
    # Base fictive : un nom avec U+200E (invisible), une année "http", un passage futur, une fin future
    base = {"clubs": {"1": "Club\u200e  Un", "2": "Club Deux"},
            "joueurs": {"j1": {"nom": "Nemanja Vidic\u200e", "naissance": "1981-10-21", "liens": 1,
                               "carriere": [["1", "http", "2006"], ["2", "2006", str(an + 1)], ["1", str(an + 1), None]]}}}
    # Nettoyage (le résumé est ignoré ici grâce à une fonction qui n'affiche rien)
    t.nettoyer_base(base, rapporter=lambda texte: None)
    # Fiche nettoyée
    fiche = base["joueurs"]["j1"]
    verifier("nettoyage : caractère invisible retiré du nom", fiche["nom"] == "Nemanja Vidic", repr(fiche["nom"]))
    verifier("nettoyage : nom de club nettoyé (invisible + double espace)", base["clubs"]["1"] == "Club Un", repr(base["clubs"]["1"]))
    verifier("nettoyage : année « http » effacée", fiche["carriere"][0] == ["1", None, "2006"], fiche["carriere"])
    verifier("nettoyage : fin future effacée (passage en cours)", fiche["carriere"][1] == ["2", "2006", None], fiche["carriere"])
    verifier("nettoyage : passage qui commence dans le futur retiré", len(fiche["carriere"]) == 2, fiche["carriere"])


# --- Lancement ----------------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Version de donnees.py : {d.VERSION_DONNEES} ({len(d.ALIAS_CLE)} variantes de clubs connues)\n")
    for test in (test_variantes, test_jeunes, test_inter, test_rattachement_force, test_rattachement_par_joueurs, test_vrai_club_pas_nom_court, test_niveau_facile, test_ambigus_et_noms_courts, test_orthographe, test_carrieres, test_noms_legendes, test_cache, test_doublons_joueurs, test_transferts_manuels, test_nettoyage):
        print(f"--- {test.__name__}")
        test()
    echecs = [nom for nom, ok in RESULTATS if not ok]
    print(f"\n{len(RESULTATS) - len(echecs)} vérifications réussies sur {len(RESULTATS)}.")
    if echecs:
        print("À REVOIR :", *echecs, sep="\n  - ")
