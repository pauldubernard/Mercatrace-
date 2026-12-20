# -*- coding: utf-8 -*-
"""
Mise à jour ciblée : ajoute les transferts RÉCENTS (récupérés sur Wikidata) aux carrières
issues du jeu de données Transfermarkt, qui a du retard.

Principe :
  1. On demande à Wikidata uniquement les passages en club qui ont COMMENCÉ récemment
     (par défaut : depuis 150 jours), par tranches de 30 jours : requêtes légères.
  2. Chaque joueur de Wikidata est relié à notre base grâce à son identifiant
     Transfermarkt (propriété Wikidata P2446) ; chaque club grâce à P7223.
  3. Pour chaque nouveau passage : si on le connaît déjà, on l'ignore ; sinon on termine le
     passage précédent encore ouvert et on ajoute le nouveau club.
  4. Les équipes nationales et olympiques sont ignorées (elles fausseraient les fins de passage).

Le script peut être relancé sans risque : un transfert déjà présent n'est jamais ajouté deux fois.
Il est aussi appelé automatiquement à la fin de telecharger_transfermarkt.py.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import json  # Lecture / écriture de joueurs_brut.json
import os  # Chemins de fichiers
import re  # Expressions régulières : reconnaître le nom d'une sélection nationale
import time  # Pauses entre requêtes
from datetime import date, timedelta  # Calculs de dates

import collecte_wikidata as cw  # On réutilise sa fonction d'interrogation de Wikidata

# --- Paramètres ---------------------------------------------------------------------

# Nombre de jours en arrière pour lesquels on cherche des transferts récents
JOURS_EN_ARRIERE = 150

# Taille d'une tranche de dates (en jours) : plus petite = requêtes plus légères
JOURS_PAR_TRANCHE = 30

# Pause entre deux requêtes (secondes)
PAUSE = 1.5

# Mots qui, dans le nom d'une équipe, indiquent une sélection (ignorée).
# ANCIENNE règle, gardée pour mémoire : un simple « le mot apparaît dans le nom » écartait aussi de VRAIS clubs
# comme « Olympique de Marseille », « Olympique Lyonnais » ou « Sydney Olympic FC ». On utilise maintenant est_selection().
MOTS_SELECTIONS = ("national", "olympic", "nationale", "olympique")

# Motif d'un nom de sélection (insensible aux majuscules). Chaque ligne est une façon d'écrire une sélection :
MOTIF_SELECTION = re.compile(
    r"\bnationale?\b"  # « France national football team », « Équipe nationale du Maroc » (mot entier : pas « International »)
    r"|\bolympic\b.*\bteam\b"  # « Great Britain Olympic football team » (« Olympic » suivi de « team »)
    r"|\bolympique\b.*\bfootball\b"  # « Équipe de France olympique de football »
    r"|^équipe\b"  # Libellés français : « équipe de France de football », « équipe d'Algérie espoirs »
    r"|\bs[ée]lection\b",  # « Sélection du Sénégal », « Selección de Argentina »
    re.IGNORECASE)  # Majuscules et minuscules traitées pareil


def est_selection(nom_equipe):
    """Vrai si le nom désigne une sélection nationale ou olympique (et pas un club comme l'Olympique de Marseille)."""
    # search : le motif peut se trouver n'importe où dans le nom ; « or "" » protège d'un nom absent (None)
    return bool(MOTIF_SELECTION.search(nom_equipe or ""))

# Fichier de données (le même dossier que ce script)
FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "joueurs_brut.json")


# --- Récupération des transferts récents --------------------------------------------

def tranches_de_dates():
    """Renvoie la liste des tranches (debut, fin exclu) couvrant les derniers jours."""
    # Date de fin : demain (exclue), pour inclure aujourd'hui mais pas les futurs contrats
    fin_totale = date.today() + timedelta(days=1)
    # Date de début de la période
    debut = date.today() - timedelta(days=JOURS_EN_ARRIERE)
    # Liste des tranches
    tranches = []
    # Tant qu'on n'a pas atteint la fin
    while debut < fin_totale:
        # Fin de la tranche : 30 jours plus tard, sans dépasser la fin totale
        fin = min(debut + timedelta(days=JOURS_PAR_TRANCHE), fin_totale)
        tranches.append((debut, fin))
        # La tranche suivante commence où celle-ci s'arrête
        debut = fin
    return tranches


def construire_requete(debut, fin):
    """Requête SPARQL : passages en club commencés entre debut (inclus) et fin (exclu)."""
    return f"""
    SELECT DISTINCT ?tm ?joueurLabel ?club ?clubLabel ?clubTm ?debut ?fin WHERE {{
      # Footballeur (P106 = Q937857) avec un identifiant Transfermarkt (P2446)
      ?joueur wdt:P106 wd:Q937857 ;
              wdt:P2446 ?tm ;
              p:P54 ?statement .
      # Passage en équipe (P54) avec une date de début (P580) dans la tranche
      ?statement ps:P54 ?club ;
                 pq:P580 ?debut .
      FILTER(?debut >= "{debut.isoformat()}T00:00:00Z"^^xsd:dateTime
             && ?debut < "{fin.isoformat()}T00:00:00Z"^^xsd:dateTime)
      # Date de fin (P582) facultative
      OPTIONAL {{ ?statement pq:P582 ?fin . }}
      # Identifiant Transfermarkt du club (P7223) facultatif
      OPTIONAL {{ ?club wdt:P7223 ?clubTm . }}
      # Noms lisibles
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
    }}
    """


def simplifier(lignes):
    """Transforme les lignes Wikidata en {identifiant Transfermarkt: [passages]}."""
    # Dictionnaire résultat
    par_joueur = {}
    for l in lignes:
        # Fonction interne : valeur d'une variable ou None
        def val(cle):
            return l.get(cle, {}).get("value")
        # Nom du club ; les sélections nationales sont ignorées
        nom_club = val("clubLabel") or ""
        # (est_selection, plus haut : elle garde les vrais clubs comme l'Olympique de Marseille)
        if est_selection(nom_club):
            continue
        # Identifiant du club : celui de Transfermarkt si connu, sinon "wd:" + identifiant Wikidata
        club_cle = val("clubTm") or "wd:" + val("club").rsplit("/", 1)[-1]
        # Années de début et de fin (4 premiers caractères d'une date ISO)
        debut = val("debut")[:4]
        fin = (val("fin") or "")[:4] or None
        # Ajout au joueur (identifiant Transfermarkt sous forme de texte)
        par_joueur.setdefault(val("tm"), {"nom": val("joueurLabel"), "passages": []})
        par_joueur[val("tm")]["passages"].append((debut, fin, club_cle, nom_club))
    return par_joueur


def recuperer_transferts_recents():
    """Interroge Wikidata tranche par tranche et renvoie les transferts récents par joueur."""
    # Résultat global
    resultat = {}
    # Compteur de tranches échouées
    echecs = 0
    # Parcours des tranches
    for debut, fin in tranches_de_dates():
        try:
            # Requête puis simplification
            lignes = cw.interroger(construire_requete(debut, fin))
            partiel = simplifier(lignes)
            print(f"  Wikidata {debut} -> {fin} : {len(lignes)} lignes")
            # Fusion dans le résultat global
            for tm_id, infos in partiel.items():
                resultat.setdefault(tm_id, {"nom": infos["nom"], "passages": []})["passages"] += infos["passages"]
        except Exception as erreur:  # On continue même si une tranche échoue
            echecs += 1
            print(f"  Tranche {debut} -> {fin} ignorée ({erreur})")
        # Pause avant la requête suivante
        time.sleep(PAUSE)
    return resultat, echecs


# --- Application à la base ----------------------------------------------------------

def appliquer_transferts(base, transferts):
    """Ajoute les transferts récents à la base ; renvoie des statistiques."""
    # Statistiques
    stats = {"ajoutes": 0, "joueurs_modifies": 0, "absents": []}
    for tm_id, infos in transferts.items():
        # Joueur de notre base ayant cet identifiant Transfermarkt
        fiche = base["joueurs"].get(tm_id)
        # Joueur absent de la base : on le note et on passe
        if fiche is None:
            stats["absents"].append(infos["nom"])
            continue
        # Indique si ce joueur a été modifié
        modifie = False
        # Passages triés par date de début seulement (la fin peut être absente : None ne se compare pas à un texte)
        for debut, fin, club_cle, nom_club in sorted(infos["passages"], key=lambda passage: passage[0]):
            # Carrière actuelle du joueur
            carriere = fiche["carriere"]
            # Passage déjà connu : même club et début à un an près -> on ignore
            if any(p[0] == club_cle and p[1] and abs(int(p[1]) - int(debut)) <= 1 for p in carriere):
                continue
            # On enregistre le club s'il est nouveau (le nom Transfermarkt est conservé s'il existe)
            base["clubs"].setdefault(club_cle, nom_club)
            # Le dernier passage encore ouvert se termine l'année de l'arrivée dans le nouveau club
            if carriere and carriere[-1][2] is None:
                carriere[-1][2] = debut
            # Ajout du nouveau passage
            carriere.append([club_cle, debut, fin])
            stats["ajoutes"] += 1
            modifie = True
        if modifie:
            stats["joueurs_modifies"] += 1
    return stats


def appliquer_mises_a_jour(base):
    """Récupère les transferts récents et les applique à la base (modifiée sur place)."""
    print(f"Mise à jour ciblée Wikidata ({JOURS_EN_ARRIERE} derniers jours)...")
    # Étape 1 : transferts récents
    transferts, echecs = recuperer_transferts_recents()
    # Étape 2 : application
    stats = appliquer_transferts(base, transferts)
    # Résumé
    print(f"  {len(transferts)} joueurs avec transferts récents sur Wikidata")
    print(f"  {stats['joueurs_modifies']} joueurs mis à jour, {stats['ajoutes']} passages ajoutés")
    print(f"  {len(stats['absents'])} joueurs absents de la base (non ajoutés)")
    if stats["absents"]:
        print(f"    exemples : {', '.join(stats['absents'][:5])}")
    if echecs:
        print(f"  Attention : {echecs} tranche(s) en échec, relance le script plus tard.")
    return stats


# --- Programme principal ------------------------------------------------------------

def main():
    """Charge joueurs_brut.json, applique la mise à jour et le réécrit."""
    # Le fichier doit exister (créé par telecharger_transfermarkt.py)
    if not os.path.exists(FICHIER):
        print(f"Fichier introuvable : {FICHIER}\nLance d'abord telecharger_transfermarkt.py.")
        return
    # Lecture de la base
    with open(FICHIER, encoding="utf-8") as f:
        base = json.load(f)
    # Mise à jour
    appliquer_mises_a_jour(base)
    # Réécriture
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    print("joueurs_brut.json mis à jour.")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
