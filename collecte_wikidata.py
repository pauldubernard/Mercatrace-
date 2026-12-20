# -*- coding: utf-8 -*-
"""
Collecte en masse des footballeurs (hommes, toutes époques) depuis Wikidata.

Problème : une seule requête "tous les footballeurs" dépasse la limite de temps
de Wikidata (environ 60 secondes) et échoue.

Solution : on découpe en TRANCHES de dates de naissance (une tranche = une année).
  - Si une tranche est trop lourde (erreur serveur / délai dépassé), on la coupe
    automatiquement en deux moitiés, récursivement.
  - Chaque tranche réussie est sauvegardée dans un dossier "cache" : si le script
    s'arrête (coupure internet, bouton stop de Thonny...), on le relance et il
    reprend là où il s'était arrêté, sans tout refaire.
  - À la fin, toutes les tranches sont fusionnées dans un seul fichier JSON.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import http.client  # Erreur « réponse incomplète » (connexion coupée pendant la lecture)
import json  # Lecture de la réponse de Wikidata et écriture des fichiers JSON
import os  # Gestion des dossiers et des chemins de fichiers
import socket  # Pour attraper les erreurs de délai dépassé (timeout)
import time  # Pauses entre requêtes
import urllib.error  # Erreurs HTTP et réseau
import urllib.parse  # Encodage de la requête dans l'URL
import urllib.request  # Envoi de la requête HTTP
from datetime import date, timedelta  # Manipulation des dates de naissance

# --- Paramètres modifiables ---------------------------------------------------------

# MODE_TEST = True : on ne récupère que quelques années pour mesurer le temps et la
# taille des données. Passe-le à False pour lancer la collecte complète.
MODE_TEST = True

# Années récupérées en mode test (une génération ancienne et une récente)
ANNEES_TEST = [1925, 1990]

# Notoriété minimale = nombre de langues où le joueur a une page Wikipédia.
# 1 = "le plus de joueurs possible" (au moins une page). Augmente (2, 3, 5...)
# si la base est trop grosse.
SEUIL_LANGUES = 1

# Première et dernière année de naissance traitées une par une
ANNEE_MIN = 1880
ANNEE_MAX = 2012

# Adresse du service SPARQL de Wikidata
URL_SPARQL = "https://query.wikidata.org/sparql"

# Identification du programme auprès de Wikidata (obligatoire)
USER_AGENT = "MercatraceCollecte/0.1 (projet etudiant BUT GEII; usage personnel)"

# Délai maximum d'attente d'une réponse (secondes)
DELAI_REQUETE = 70

# Pause entre deux requêtes pour ne pas surcharger Wikidata (secondes)
PAUSE = 1.5

# Dossiers de travail, créés à côté de ce script
DOSSIER = os.path.dirname(os.path.abspath(__file__))  # Dossier contenant ce script
DOSSIER_CACHE = os.path.join(DOSSIER, "cache_tranches")  # Une sauvegarde par tranche
FICHIER_SORTIE = os.path.join(DOSSIER, "joueurs_brut.json")  # Résultat final fusionné


class TrancheTropLourde(Exception):
    """Levée quand Wikidata n'arrive pas à répondre à une tranche (trop volumineuse)."""


# --- Construction de la requête -----------------------------------------------------

def construire_requete(debut, fin):
    """Construit la requête SPARQL pour les joueurs nés entre debut (inclus) et fin (exclu).

    Si debut est None, on cible les joueurs dont la date de naissance est inconnue.
    """
    # Filtre sur la naissance selon le type de tranche
    if debut is None:
        # Joueurs SANS date de naissance enregistrée
        bloc_naissance = "FILTER NOT EXISTS { ?joueur wdt:P569 ?x . }"
        # Pas de variable ?naissance dans ce cas : on la déclare vide pour garder le même format
        bloc_variable = "BIND(\"\" AS ?naissance)"
    else:
        # Joueurs dont la naissance est dans l'intervalle [debut ; fin[
        bloc_naissance = (
            "?joueur wdt:P569 ?naissance . "
            f'FILTER(?naissance >= "{debut.isoformat()}T00:00:00Z"^^xsd:dateTime '
            f'&& ?naissance < "{fin.isoformat()}T00:00:00Z"^^xsd:dateTime)'
        )
        # Rien de plus à déclarer : ?naissance est déjà liée ci-dessus
        bloc_variable = ""
    # Texte complet de la requête (les accolades doublées {{ }} sont des accolades littérales)
    return f"""
    SELECT DISTINCT ?joueur ?joueurLabel ?naissance ?liens ?club ?clubLabel ?debut ?fin WHERE {{
      # Profession (P106) footballeur (Q937857) et sexe (P21) masculin (Q6581097)
      ?joueur wdt:P106 wd:Q937857 ;
              wdt:P21 wd:Q6581097 ;
              wikibase:sitelinks ?liens .
      # Notoriété minimale : nombre de pages Wikipédia
      FILTER(?liens >= {SEUIL_LANGUES})
      # Filtre sur la date de naissance (voir ci-dessus)
      {bloc_naissance}
      {bloc_variable}
      # Passages en équipe (P54), avec dates de début (P580) et de fin (P582) facultatives
      ?joueur p:P54 ?statement .
      ?statement ps:P54 ?club .
      OPTIONAL {{ ?statement pq:P580 ?debut . }}
      OPTIONAL {{ ?statement pq:P582 ?fin . }}
      # Noms lisibles du joueur et du club
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
    }}
    """


# --- Communication avec Wikidata ----------------------------------------------------

def interroger(requete):
    """Envoie la requête et renvoie les lignes de résultat ; lève TrancheTropLourde si échec."""
    # Encodage de la requête dans l'URL, réponse demandée en JSON
    parametres = urllib.parse.urlencode({"query": requete, "format": "json"})
    # URL complète
    url = f"{URL_SPARQL}?{parametres}"
    # Jusqu'à 3 essais pour les erreurs temporaires (trop de requêtes, réseau)
    for essai in range(1, 4):
        try:
            # Prépare la requête HTTP avec l'en-tête User-Agent
            requete_http = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            # Envoie et lit la réponse
            with urllib.request.urlopen(requete_http, timeout=DELAI_REQUETE) as reponse:
                # Conversion du JSON en dictionnaire Python
                donnees = json.loads(reponse.read().decode("utf-8"))
            # Les lignes de résultat sont dans results -> bindings
            return donnees["results"]["bindings"]
        except urllib.error.HTTPError as erreur:
            if erreur.code == 429:
                # Trop de requêtes : on attend plus longtemps puis on réessaie
                print(f"    429 (trop de requêtes), attente 60 s (essai {essai}/3)")
                time.sleep(60)
            elif erreur.code >= 500:
                # Erreur serveur / délai SPARQL dépassé : la tranche est trop lourde
                raise TrancheTropLourde(f"HTTP {erreur.code}")
            else:
                # Autre erreur (ex. 400 : requête mal formée) : inutile de réessayer
                raise
        except (socket.timeout, TimeoutError):
            # Délai d'attente dépassé : on considère la tranche trop lourde
            raise TrancheTropLourde("délai dépassé")
        except (json.JSONDecodeError, UnicodeDecodeError, http.client.IncompleteRead):
            # Réponse coupée en plein milieu : quand une requête dépasse son temps de calcul, Wikidata arrête
            # parfois d'envoyer le JSON sans renvoyer d'erreur HTTP. Le texte reçu est alors illisible :
            # on traite ce cas comme une tranche trop lourde, qui sera découpée en deux.
            raise TrancheTropLourde("réponse incomplète")
        except urllib.error.URLError as erreur:
            # Problème réseau (internet coupé...) : nouvel essai après une pause
            print(f"    Erreur réseau ({erreur.reason}), attente 15 s (essai {essai}/3)")
            time.sleep(15)
    # Les 3 essais ont échoué : on remonte une erreur claire
    raise RuntimeError("Wikidata injoignable après 3 essais : relance le script plus tard.")


def simplifier(lignes):
    """Transforme les lignes brutes de Wikidata en dictionnaires simples et sans doublons."""
    # Ensemble de tuples déjà vus, pour supprimer les doublons exacts
    vus = set()
    # Liste des lignes simplifiées
    resultat = []
    # Parcours de chaque ligne brute
    for ligne in lignes:
        # Fonction interne : lit la valeur d'une variable, ou None si elle est absente
        def val(cle):
            return ligne.get(cle, {}).get("value")
        # Identifiants Wikidata (fin de l'URL, ex. "Q615")
        joueur_id = val("joueur").rsplit("/", 1)[-1]
        club_id = val("club").rsplit("/", 1)[-1]
        # Date de naissance complète AAAA-MM-JJ (10 premiers caractères) ou vide
        naissance = (val("naissance") or "")[:10]
        # Dates de début/fin : seulement l'année (4 premiers caractères) ou None
        debut = (val("debut") or "")[:4] or None
        fin = (val("fin") or "")[:4] or None
        # Tuple qui identifie la ligne de façon unique
        cle = (joueur_id, club_id, debut, fin)
        # Si on l'a déjà vu, on l'ignore
        if cle in vus:
            continue
        # Sinon on le mémorise et on ajoute la ligne simplifiée
        vus.add(cle)
        resultat.append({
            "joueur": joueur_id,  # Identifiant unique du joueur
            "nom": val("joueurLabel"),  # Nom du joueur
            "naissance": naissance,  # Date de naissance
            "liens": int(val("liens")),  # Nombre de pages Wikipédia (notoriété)
            "club": club_id,  # Identifiant du club
            "club_nom": val("clubLabel"),  # Nom du club
            "debut": debut,  # Année d'arrivée
            "fin": fin,  # Année de départ
        })
    # Renvoie la liste nettoyée
    return resultat


# --- Gestion des tranches et du cache -----------------------------------------------

def chemin_cache(debut, fin):
    """Renvoie le chemin du fichier de sauvegarde d'une tranche."""
    # Nom de fichier du type "1990-01-01_1991-01-01.json" (ou "sans_naissance.json")
    nom = "sans_naissance.json" if debut is None else f"{debut.isoformat()}_{fin.isoformat()}.json"
    # Chemin complet dans le dossier de cache
    return os.path.join(DOSSIER_CACHE, nom)


def sauver_cache(debut, fin, lignes):
    """Enregistre les lignes d'une tranche dans le cache."""
    # Écriture en JSON compact (pas d'indentation pour gagner de la place)
    with open(chemin_cache(debut, fin), "w", encoding="utf-8") as f:
        json.dump(lignes, f, ensure_ascii=False)


def recuperer_tranche(debut, fin):
    """Renvoie les lignes d'une tranche (cache, requête ou découpage en deux si trop lourde)."""
    # Chemin du fichier de cache de cette tranche
    chemin = chemin_cache(debut, fin)
    # Si la tranche est déjà sauvegardée, on la relit sans interroger Wikidata
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    # Sinon on interroge Wikidata
    try:
        # Envoi de la requête puis simplification des lignes
        lignes = simplifier(interroger(construire_requete(debut, fin)))
        # Affichage de la progression
        print(f"  {debut or 'sans naissance'} -> {fin or ''} : {len(lignes)} lignes")
        # Sauvegarde dans le cache
        sauver_cache(debut, fin, lignes)
        # Pause avant la requête suivante
        time.sleep(PAUSE)
        return lignes
    except TrancheTropLourde as raison:
        # Cas "sans date de naissance" : on ne peut pas découper par date
        if debut is None:
            print(f"  Tranche sans naissance trop lourde ({raison}) : ignorée.")
            return []
        # Cas d'une tranche d'un seul jour : impossible de découper davantage
        if (fin - debut).days <= 1:
            print(f"  Tranche {debut} abandonnée ({raison}).")
            return []
        # Découpage : on coupe la tranche en deux moitiés égales
        milieu = debut + timedelta(days=(fin - debut).days // 2)
        print(f"  Tranche {debut} -> {fin} trop lourde ({raison}) : découpée en deux.")
        # On récupère chaque moitié (récursivité) et on assemble les résultats
        lignes = recuperer_tranche(debut, milieu) + recuperer_tranche(milieu, fin)
        # On sauvegarde aussi la tranche parente pour ne pas la réessayer au prochain lancement
        sauver_cache(debut, fin, lignes)
        return lignes


def construire_tranches():
    """Renvoie la liste des tranches (debut, fin) à récupérer."""
    # Mode test : seulement quelques années
    if MODE_TEST:
        return [(date(a, 1, 1), date(a + 1, 1, 1)) for a in ANNEES_TEST]
    # Une seule tranche pour les joueurs très anciens (avant ANNEE_MIN)
    tranches = [(date(1800, 1, 1), date(ANNEE_MIN, 1, 1))]
    # Une tranche par année de naissance
    tranches += [(date(a, 1, 1), date(a + 1, 1, 1)) for a in range(ANNEE_MIN, ANNEE_MAX + 1)]
    # Une tranche pour les joueurs sans date de naissance
    tranches.append((None, None))
    return tranches


# --- Fusion finale ------------------------------------------------------------------

def fusionner(lignes):
    """Regroupe toutes les lignes en : clubs {id: nom} et joueurs {id: fiche avec carrière}."""
    # Dictionnaire des clubs : un club est stocké une seule fois
    clubs = {}
    # Dictionnaire des joueurs
    joueurs = {}
    # Parcours de toutes les lignes
    for l in lignes:
        # Mémorise le nom du club
        clubs[l["club"]] = l["club_nom"]
        # Crée la fiche du joueur à la première occurrence
        fiche = joueurs.setdefault(l["joueur"], {
            "nom": l["nom"], "naissance": l["naissance"], "liens": l["liens"], "carriere": [],
        })
        # Ajoute le passage en club : [identifiant du club, début, fin]
        fiche["carriere"].append([l["club"], l["debut"], l["fin"]])
    # Tri de chaque carrière par année de début (les dates inconnues en premier)
    for fiche in joueurs.values():
        fiche["carriere"].sort(key=lambda p: p[1] or "")
    # Renvoie les deux dictionnaires
    return {"clubs": clubs, "joueurs": joueurs}


# --- Programme principal ------------------------------------------------------------

def main():
    """Lance la collecte tranche par tranche puis écrit le fichier final."""
    # Crée le dossier de cache s'il n'existe pas
    os.makedirs(DOSSIER_CACHE, exist_ok=True)
    # Liste des tranches à traiter
    tranches = construire_tranches()
    # Affichage du mode choisi
    print(f"Mode {'TEST' if MODE_TEST else 'COMPLET'} : {len(tranches)} tranche(s), seuil = {SEUIL_LANGUES} langue(s)")
    # Chronomètre pour estimer la durée totale
    debut_total = time.time()
    # Toutes les lignes récupérées
    toutes_les_lignes = []
    # Parcours des tranches
    for numero, (debut, fin) in enumerate(tranches, start=1):
        # Affichage de l'avancement
        print(f"[{numero}/{len(tranches)}]")
        # Récupération (cache, requête ou découpage)
        toutes_les_lignes += recuperer_tranche(debut, fin)
    # Fusion en une structure joueurs + clubs
    base = fusionner(toutes_les_lignes)
    # Écriture du fichier final
    with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    # Statistiques de fin
    minutes = (time.time() - debut_total) / 60
    taille_mo = os.path.getsize(FICHIER_SORTIE) / 1_000_000
    print("=" * 60)
    print(f"{len(base['joueurs'])} joueurs, {len(base['clubs'])} clubs, {len(toutes_les_lignes)} passages en club")
    print(f"Fichier : {FICHIER_SORTIE} ({taille_mo:.1f} Mo) - durée {minutes:.1f} min")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
