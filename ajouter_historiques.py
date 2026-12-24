# -*- coding: utf-8 -*-
"""
Ajout des joueurs HISTORIQUES (joueurs nés de 1850 à 1989) depuis Wikidata.

Pourquoi : le jeu de données ouvert Transfermarkt ne contient presque aucun joueur né avant 1970
(Zidane, Maldini, Figo, Cruyff, Platini... sont absents), ni les joueurs nés dans les années 1980 qui ont arrêté
leur carrière avant 2012-2015 (Ronaldinho, Landon Donovan, Owen Hargreaves... sont absents eux aussi).

Ce que fait ce script :
  1. MODE_COMPTAGE = True  : compte combien de joueurs existent pour plusieurs seuils de notoriété
                             (nombre de langues où le joueur a une page Wikipédia), pour choisir le seuil.
  2. MODE_COMPTAGE = False : récupère les joueurs nés avant ANNEE_NAISSANCE_MAX, année de naissance par année
                             (une requête par année, découpée en deux si elle est trop lourde), avec un cache :
                             si le script s'arrête, on le relance et il reprend là où il s'était arrêté.
                             Résultat : le fichier joueurs_historiques.json, lu automatiquement par donnees.py.

Le fichier joueurs_brut.json (Transfermarkt) n'est JAMAIS modifié : les légendes sont dans un fichier à part,
donc une mise à jour de Transfermarkt ne les efface pas.

Seule la bibliothèque standard de Python est utilisée (plus collecte_wikidata.py et mise_a_jour_wikidata.py du projet).
"""

# --- Importations -------------------------------------------------------------------

import json  # Écriture et lecture des fichiers JSON (cache et résultat)
import os  # Chemins de fichiers et création du dossier de cache
import time  # Pauses entre requêtes et chronomètre
import urllib.parse  # Encodage des requêtes (mode comptage)
import urllib.request  # Envoi des requêtes (mode comptage)
from datetime import date, timedelta  # Manipulation des dates de naissance

import collecte_wikidata as cw  # Fonction d'interrogation de Wikidata (gère erreurs, délais, découpage)
import mise_a_jour_wikidata as mw  # Fonction est_selection() : reconnaît une sélection nationale

# --- Paramètres modifiables ---------------------------------------------------------

# True : on affiche seulement le nombre de joueurs par seuil, sans rien collecter (à lancer en premier).
# False : on lance la vraie collecte avec SEUIL_LANGUES.
MODE_COMPTAGE = True

# Notoriété minimale = nombre de langues où le joueur a une page Wikipédia.
# Plus le seuil est bas, plus il y a de joueurs (et plus la collecte est longue).
# Vise environ 15 000 joueurs : le mode comptage te dit quel seuil choisir.
SEUIL_LANGUES = 5

# Seuils testés par le mode comptage
SEUILS_COMPTAGE = [3, 5, 8, 10, 15, 20]

# On collecte les joueurs nés AVANT le 1er janvier de cette année (les plus récents sont déjà chez Transfermarkt).
# 1990 et pas 1980 : les joueurs nés de 1980 à 1989 qui ont arrêté tôt manquent aussi chez Transfermarkt. Ceux qui y sont
# déjà sont reconnus au moment de l'ajout (même identifiant, ou même nom et même date) et gardent leur fiche Transfermarkt.
ANNEE_NAISSANCE_MAX = 1990

# Première année traitée une par une (les joueurs nés avant sont regroupés dans une seule tranche)
ANNEE_MIN = 1880

# None : on collecte toutes les années de naissance et joueurs_historiques.json est entièrement refait.
# Une année (ex. 1980) : on ne collecte QUE les joueurs nés à partir de cette année, puis on les AJOUTE au fichier
# joueurs_historiques.json déjà existant (les joueurs déjà présents sont gardés). Bien plus court : 10 années au lieu de 111.
ANNEE_NAISSANCE_DEBUT = None

# Quand Wikidata refuse même une tranche d'un seul jour, c'est qu'il est en panne ou surchargé (une journée de
# naissances ne contient que quelques joueurs). On attend alors PAUSE_PANNE secondes et on réessaie, ESSAIS_PANNE fois,
# avant d'arrêter la collecte proprement (les tranches déjà récupérées restent dans le cache pour la prochaine fois).
ESSAIS_PANNE = 3
PAUSE_PANNE = 120

# Valeur marchande fictive donnée aux légendes (les jeux classent les joueurs par valeur en euros) :
# valeur = (nombre de langues)² x COEFFICIENT_VALEUR, plafonnée. 5 langues = 0,5 M, 20 = 8 M, 60 = 72 M.
COEFFICIENT_VALEUR = 20000
VALEUR_MAX = 150_000_000

# Pause entre deux requêtes pour ne pas surcharger Wikidata (secondes)
PAUSE = 1.5

# Dossiers et fichiers, créés à côté de ce script
DOSSIER = os.path.dirname(os.path.abspath(__file__))  # Dossier contenant ce script
DOSSIER_CACHE = os.path.join(DOSSIER, "cache_historiques")  # Une sauvegarde par tranche
FICHIER_SORTIE = os.path.join(DOSSIER, "joueurs_historiques.json")  # Résultat final


# --- Mode comptage ------------------------------------------------------------------

def compter(seuil):
    """Renvoie le nombre de joueurs nés avant ANNEE_NAISSANCE_MAX ayant au moins `seuil` pages Wikipédia."""
    # Requête SPARQL : compte des footballeurs (P106 = Q937857) masculins (P21 = Q6581097)
    requete = f"""
    SELECT (COUNT(DISTINCT ?joueur) AS ?n) WHERE {{
      ?joueur wdt:P106 wd:Q937857 ;
              wdt:P21 wd:Q6581097 ;
              wdt:P569 ?naissance ;
              wikibase:sitelinks ?liens .
      FILTER(?liens >= {seuil})
      FILTER(?naissance < "{ANNEE_NAISSANCE_MAX}-01-01T00:00:00Z"^^xsd:dateTime)
    }}
    """
    # Encodage dans l'URL, réponse en JSON
    url = cw.URL_SPARQL + "?" + urllib.parse.urlencode({"query": requete, "format": "json"})
    # En-tête User-Agent obligatoire pour Wikidata
    demande = urllib.request.Request(url, headers={"User-Agent": cw.USER_AGENT})
    # Envoi puis lecture de la réponse
    with urllib.request.urlopen(demande, timeout=cw.DELAI_REQUETE) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))
    # Le résultat est dans results -> bindings -> première ligne -> n
    return int(donnees["results"]["bindings"][0]["n"]["value"])


def mode_comptage():
    """Affiche le nombre de joueurs pour chaque seuil de SEUILS_COMPTAGE."""
    print(f"Joueurs nés avant {ANNEE_NAISSANCE_MAX}, selon le seuil de notoriété :")
    for seuil in SEUILS_COMPTAGE:
        try:
            # Affiche "au moins N langues : X joueurs"
            print(f"  au moins {seuil:>2} langues : {compter(seuil)} joueurs")
        except Exception as erreur:
            # Une erreur (délai dépassé...) sur un seuil n'empêche pas les autres
            print(f"  au moins {seuil:>2} langues : échec ({type(erreur).__name__} : {erreur})")
        # Pause entre deux requêtes
        time.sleep(PAUSE)
    print("Choisis le seuil, écris-le dans SEUIL_LANGUES, puis passe MODE_COMPTAGE à False.")


# --- Collecte -----------------------------------------------------------------------

def construire_requete(debut, fin):
    """Requête SPARQL des joueurs nés entre debut (inclus) et fin (exclu), avec leurs passages en club."""
    return f"""
    SELECT DISTINCT ?joueur ?joueurLabel ?naissance ?liens ?tm ?club ?clubLabel ?clubTm ?debut ?fin WHERE {{
      # Footballeur masculin avec date de naissance et nombre de pages Wikipédia
      ?joueur wdt:P106 wd:Q937857 ;
              wdt:P21 wd:Q6581097 ;
              wdt:P569 ?naissance ;
              wikibase:sitelinks ?liens .
      # Notoriété minimale
      FILTER(?liens >= {SEUIL_LANGUES})
      # Tranche de dates de naissance
      FILTER(?naissance >= "{debut.isoformat()}T00:00:00Z"^^xsd:dateTime
             && ?naissance < "{fin.isoformat()}T00:00:00Z"^^xsd:dateTime)
      # Identifiant Transfermarkt du joueur (P2446), facultatif : sert à éviter les doublons avec la base
      OPTIONAL {{ ?joueur wdt:P2446 ?tm . }}
      # Passages en équipe (P54) avec dates de début (P580) et de fin (P582) facultatives
      ?joueur p:P54 ?statement .
      ?statement ps:P54 ?club .
      OPTIONAL {{ ?statement pq:P580 ?debut . }}
      OPTIONAL {{ ?statement pq:P582 ?fin . }}
      # Identifiant Transfermarkt du club (P7223), facultatif : rattache le club à celui de la base
      OPTIONAL {{ ?club wdt:P7223 ?clubTm . }}
      # Noms lisibles
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
    }}
    """


def simplifier(lignes):
    """Transforme les lignes Wikidata en dictionnaires simples, sans doublons ni sélections nationales."""
    # Ensemble des lignes déjà vues (pour supprimer les doublons exacts)
    vus = set()
    # Lignes simplifiées
    resultat = []
    for ligne in lignes:
        # Fonction interne : valeur d'une variable, ou None si elle est absente
        def val(cle):
            return ligne.get(cle, {}).get("value")
        # Nom du club ; les sélections nationales et olympiques sont ignorées (le jeu parle de clubs)
        nom_club = val("clubLabel") or ""
        # (est_selection est définie dans mise_a_jour_wikidata.py : elle garde l'Olympique de Marseille, l'Olympique Lyonnais...)
        if mw.est_selection(nom_club):
            continue
        # Identifiants Wikidata (fin de l'URL, ex. "Q615")
        joueur_id = val("joueur").rsplit("/", 1)[-1]
        club_wd = val("club").rsplit("/", 1)[-1]
        # Clé du club : identifiant Transfermarkt s'il existe, sinon "wd:" + identifiant Wikidata
        club_cle = val("clubTm") or "wd:" + club_wd
        # Années de début et de fin (4 premiers caractères d'une date ISO), ou None
        debut = (val("debut") or "")[:4] or None
        fin = (val("fin") or "")[:4] or None
        # Tuple qui identifie la ligne de façon unique
        identifiant = (joueur_id, club_cle, debut, fin)
        if identifiant in vus:
            continue
        vus.add(identifiant)
        resultat.append({
            "joueur": joueur_id,  # Identifiant Wikidata du joueur
            "nom": val("joueurLabel"),  # Nom du joueur
            "naissance": (val("naissance") or "")[:10],  # Date de naissance AAAA-MM-JJ
            "liens": int(val("liens")),  # Nombre de pages Wikipédia
            "tm": val("tm"),  # Identifiant Transfermarkt du joueur (ou None)
            "club": club_cle,  # Clé du club
            "club_nom": nom_club,  # Nom du club
            "debut": debut,  # Année d'arrivée
            "fin": fin,  # Année de départ
        })
    return resultat


def chemin_cache(debut, fin):
    """Chemin du fichier de sauvegarde d'une tranche (le seuil est dans le nom : changer de seuil refait tout)."""
    return os.path.join(DOSSIER_CACHE, f"seuil{SEUIL_LANGUES}_{debut.isoformat()}_{fin.isoformat()}.json")


class WikidataEnPanne(Exception):
    """Levée quand Wikidata ne répond plus, même pour une seule journée : la collecte s'arrête sans rien perdre."""


def recuperer_jour(debut, fin):
    """Interroge Wikidata pour une tranche d'un seul jour, avec plusieurs essais espacés (cas d'une panne passagère)."""
    # Plusieurs essais, numérotés à partir de 1
    for essai in range(1, ESSAIS_PANNE + 1):
        try:
            # Réponse obtenue : on renvoie les lignes simplifiées
            return simplifier(cw.interroger(construire_requete(debut, fin)))
        except cw.TrancheTropLourde as raison:
            # Refus pour une seule journée : Wikidata est sans doute surchargé, on patiente avant de réessayer
            print(f"  Wikidata ne répond pas pour le {debut} ({raison}) : attente {PAUSE_PANNE} s (essai {essai}/{ESSAIS_PANNE}).")
            time.sleep(PAUSE_PANNE)
    # Tous les essais ont échoué : on arrête la collecte au lieu de perdre les joueurs de ce jour en silence
    raise WikidataEnPanne(f"Wikidata ne répond plus (tranche du {debut}) : relance la collecte plus tard, "
                          "elle reprendra là où elle s'est arrêtée.")


def recuperer_tranche(debut, fin):
    """Renvoie les lignes d'une tranche : depuis le cache, depuis Wikidata, ou en la coupant en deux si trop lourde."""
    # Si la tranche est déjà sauvegardée, on la relit sans interroger Wikidata
    chemin = chemin_cache(debut, fin)
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    try:
        # Envoi de la requête (cw.interroger gère les erreurs réseau) puis simplification
        lignes = simplifier(cw.interroger(construire_requete(debut, fin)))
        print(f"  {debut} -> {fin} : {len(lignes)} lignes")
    except cw.TrancheTropLourde as raison:
        # Une tranche d'un seul jour ne peut plus être coupée : on réessaie plus tard (avant, elle était abandonnée
        # et ses joueurs perdus sans prévenir). recuperer_jour lève WikidataEnPanne si Wikidata ne répond toujours pas.
        if (fin - debut).days <= 1:
            lignes = recuperer_jour(debut, fin)
            print(f"  {debut} -> {fin} : {len(lignes)} lignes (après attente)")
            # Sauvegarde dans le cache, comme une tranche normale
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(lignes, f, ensure_ascii=False)
            return lignes
        # Sinon on la coupe en deux moitiés égales et on assemble les résultats
        milieu = debut + timedelta(days=(fin - debut).days // 2)
        print(f"  Tranche {debut} -> {fin} trop lourde ({raison}) : découpée en deux.")
        lignes = recuperer_tranche(debut, milieu) + recuperer_tranche(milieu, fin)
    # Sauvegarde dans le cache (aussi pour une tranche découpée : on ne la refera pas)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(lignes, f, ensure_ascii=False)
    # Pause avant la requête suivante
    time.sleep(PAUSE)
    return lignes


def construire_tranches():
    """Liste des tranches (debut, fin) : une tranche pour les très anciens, puis une par année de naissance."""
    tranches = [(date(1800, 1, 1), date(ANNEE_MIN, 1, 1))]
    tranches += [(date(a, 1, 1), date(a + 1, 1, 1)) for a in range(ANNEE_MIN, ANNEE_NAISSANCE_MAX)]
    # Collecte partielle : on ne garde que les tranches qui commencent à partir de ANNEE_NAISSANCE_DEBUT
    if ANNEE_NAISSANCE_DEBUT is not None:
        tranches = [(debut, fin) for debut, fin in tranches if debut.year >= ANNEE_NAISSANCE_DEBUT]
    return tranches


def valeur_fictive(nb_langues):
    """Valeur marchande fictive (en euros) d'une légende, calculée à partir de sa notoriété."""
    return min(VALEUR_MAX, nb_langues ** 2 * COEFFICIENT_VALEUR)


def fusionner(lignes):
    """Regroupe les lignes en {clubs: {clé: nom}, joueurs: {"wd:Q...": fiche}} au format de joueurs_brut.json."""
    clubs = {}
    joueurs = {}
    for l in lignes:
        # Mémorise le nom du club (le premier nom rencontré est conservé)
        clubs.setdefault(l["club"], l["club_nom"])
        # Crée la fiche du joueur à la première occurrence ; la clé commence par "wd:" (pas de collision avec Transfermarkt)
        fiche = joueurs.setdefault("wd:" + l["joueur"], {
            "nom": l["nom"], "naissance": l["naissance"], "liens": valeur_fictive(l["liens"]),
            "tm": l["tm"], "carriere": [],
        })
        # Ajoute le passage : [clé du club, année de début, année de fin]
        fiche["carriere"].append([l["club"], l["debut"], l["fin"]])
    # Carrières triées par année de début (années inconnues d'abord)
    for fiche in joueurs.values():
        fiche["carriere"].sort(key=lambda passage: passage[1] or "")
    return {"clubs": clubs, "joueurs": joueurs}


def mode_collecte():
    """Lance la collecte tranche par tranche puis écrit joueurs_historiques.json."""
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    tranches = construire_tranches()
    print(f"Collecte : {len(tranches)} tranches, seuil = {SEUIL_LANGUES} langues, nés avant {ANNEE_NAISSANCE_MAX}"
          + (f" et à partir de {ANNEE_NAISSANCE_DEBUT}" if ANNEE_NAISSANCE_DEBUT is not None else ""))
    debut_total = time.time()
    toutes = []
    for numero, (debut, fin) in enumerate(tranches, start=1):
        # Affichage de l'avancement
        print(f"[{numero}/{len(tranches)}]")
        toutes += recuperer_tranche(debut, fin)
    base = fusionner(toutes)
    # Collecte partielle : on ajoute les nouveaux joueurs au fichier existant au lieu de le remplacer
    if ANNEE_NAISSANCE_DEBUT is not None and os.path.exists(FICHIER_SORTIE):
        # Lecture du fichier déjà présent (joueurs des années non recollectées)
        with open(FICHIER_SORTIE, encoding="utf-8") as f:
            ancienne = json.load(f)
        # Les joueurs recollectés remplacent leur ancienne fiche (même clé "wd:Q..."), les autres sont gardés
        ancienne["joueurs"].update(base["joueurs"])
        # Clubs : on ajoute seulement ceux qui manquent (les noms déjà connus ne changent pas)
        for cle, nom in base["clubs"].items():
            ancienne["clubs"].setdefault(cle, nom)
        # Le résultat à écrire est le fichier complété
        print(f"Ajout de {len(base['joueurs'])} joueurs nés à partir de {ANNEE_NAISSANCE_DEBUT} au fichier existant.")
        base = ancienne
    with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    minutes = (time.time() - debut_total) / 60
    print("=" * 60)
    print(f"{len(base['joueurs'])} joueurs, {len(base['clubs'])} clubs -> {FICHIER_SORTIE} ({minutes:.1f} min)")
    print("Relance le jeu : donnees.py lit ce fichier tout seul (le cache de démarrage se refait une fois).")


# Point d'entrée : ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    if MODE_COMPTAGE:
        mode_comptage()
    else:
        mode_collecte()
