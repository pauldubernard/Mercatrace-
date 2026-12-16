# -*- coding: utf-8 -*-
"""
Diagnostic : pourquoi la carrière d'un joueur est-elle en retard ?

Pour un joueur donné (par défaut Enzo Fernández), ce script affiche :
  1. la date de dernière mise à jour des fichiers du jeu de données Transfermarkt ;
  2. les transferts BRUTS de ce joueur dans ce jeu de données (sans passer par notre
     reconstitution de carrière) : on voit ainsi si la source contient le transfert ;
  3. la carrière du joueur sur Wikidata, pour comparer.

Ce fichier doit être dans le même dossier que telecharger_transfermarkt.py (on réutilise
ses fonctions de téléchargement). Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import json  # Lecture de la réponse de Wikidata
import unicodedata  # Suppression des accents pour comparer les noms
import urllib.error  # Erreurs réseau
import urllib.parse  # Encodage de la requête SPARQL
import urllib.request  # Requêtes HTTP

import telecharger_transfermarkt as tm  # Notre script de téléchargement (fonctions réutilisées)

# --- Paramètres ---------------------------------------------------------------------

# Joueur proposé par défaut si on appuie simplement sur Entrée
NOM_PAR_DEFAUT = "Enzo Fernández"

# Adresse du service SPARQL de Wikidata
URL_SPARQL = "https://query.wikidata.org/sparql"


def normaliser(texte):
    """Minuscules et sans accents, pour comparer des noms."""
    # Décompose les lettres accentuées (é -> e + accent)
    decompose = unicodedata.normalize("NFD", texte)
    # Retire les accents puis passe en minuscules
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").lower().strip()


# --- Partie 1 : fraîcheur des fichiers Transfermarkt --------------------------------

def date_modification(nom_fichier):
    """Renvoie la date de dernière modification d'un fichier distant (en-tête Last-Modified)."""
    # Requête de type HEAD : demande seulement les en-têtes, sans télécharger le fichier
    requete = urllib.request.Request(tm.URL_BASE + nom_fichier, method="HEAD",
                                     headers={"User-Agent": tm.USER_AGENT})
    try:
        # Envoi de la requête
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            # Lit l'en-tête "Last-Modified" (absent chez certains serveurs)
            return reponse.headers.get("Last-Modified", "non indiquée par le serveur")
    except (urllib.error.URLError, TimeoutError) as erreur:
        # Problème réseau : on le signale sans arrêter le script
        return f"impossible à lire ({erreur})"


# --- Partie 2 : transferts bruts dans le jeu de données Transfermarkt ----------------

def trouver_joueurs(lignes_joueurs, nom):
    """Renvoie jusqu'à 3 joueurs dont le nom contient tous les mots tapés (les plus chers d'abord)."""
    # Mots recherchés, normalisés
    mots = normaliser(nom).split()
    # Joueurs dont le nom contient tous les mots
    trouves = [l for l in lignes_joueurs if all(m in normaliser(l["name"]) for m in mots)]
    # Tri par valeur marchande maximale décroissante (le joueur le plus célèbre en premier)
    trouves.sort(key=lambda l: -tm.nombre(l.get("highest_market_value_in_eur")))
    # Garde les 3 premiers
    return trouves[:3]


def afficher_transferts_bruts(joueur, lignes_transferts):
    """Affiche les lignes brutes de transferts d'un joueur, triées par date."""
    # Informations de la fiche joueur
    print(f"\n>>> {joueur['name']} (identifiant {joueur['player_id']}, né le {(joueur.get('date_of_birth') or '?')[:10]})")
    # Club actuel d'après le fichier des joueurs
    print(f"    Club actuel selon players.csv : {joueur.get('current_club_name') or '?'}")
    # Transferts de ce joueur uniquement
    siens = [t for t in lignes_transferts if t["player_id"] == joueur["player_id"]]
    # Tri chronologique
    siens.sort(key=lambda t: t["transfer_date"] or "")
    # Aucun transfert enregistré
    if not siens:
        print("    Aucun transfert dans transfers.csv pour ce joueur.")
        return
    # Affichage des transferts, le plus récent en dernier
    for t in siens:
        print(f"    {t['transfer_date'] or '?'} : {t['from_club_name']} -> {t['to_club_name']}")
    # Dernier transfert enregistré dans la source
    dernier = siens[-1]
    print(f"    => Dernier transfert de la source : {dernier['transfer_date']} vers {dernier['to_club_name']}")


# --- Partie 3 : carrière sur Wikidata -----------------------------------------------

def carriere_wikidata(nom):
    """Interroge Wikidata (nom exact en anglais) et renvoie la liste (début, fin, club)."""
    # Retire les guillemets et antislashs pour ne pas casser la requête
    propre = nom.replace("\\", "").replace('"', "")
    # Requête SPARQL : footballeur portant ce nom, avec ses équipes et dates
    requete = f"""
    SELECT ?clubLabel ?debut ?fin WHERE {{
      ?joueur wdt:P106 wd:Q937857 ; rdfs:label "{propre}"@en .
      ?joueur p:P54 ?statement .
      ?statement ps:P54 ?club .
      OPTIONAL {{ ?statement pq:P580 ?debut . }}
      OPTIONAL {{ ?statement pq:P582 ?fin . }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
    }}
    """
    # Encodage dans l'URL
    url = URL_SPARQL + "?" + urllib.parse.urlencode({"query": requete, "format": "json"})
    # Envoi de la requête
    requete_http = urllib.request.Request(url, headers={"User-Agent": tm.USER_AGENT})
    with urllib.request.urlopen(requete_http, timeout=60) as reponse:
        # Conversion JSON -> dictionnaire
        lignes = json.loads(reponse.read().decode("utf-8"))["results"]["bindings"]
    # Simplification : (début, fin, club), avec "" si la date est absente
    passages = [((l.get("debut", {}).get("value") or "")[:10],
                 (l.get("fin", {}).get("value") or "")[:10],
                 l["clubLabel"]["value"]) for l in lignes]
    # Tri par date de début
    return sorted(set(passages))


def afficher_wikidata(nom):
    """Affiche la carrière Wikidata, ou un message si la requête échoue."""
    # Titre de la section
    print("\n=== Wikidata (données en direct) ===")
    try:
        # Récupère la carrière
        passages = carriere_wikidata(nom)
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as erreur:
        # Échec réseau ou réponse inattendue
        print(f"Wikidata n'a pas répondu ({erreur}).")
        return
    # Aucun résultat : nom exact en anglais introuvable
    if not passages:
        print("Aucun résultat (le nom doit être écrit comme sur Wikidata, en anglais).")
        return
    # Affiche chaque passage ; "?" remplace une date absente
    for debut, fin, club in passages:
        print(f"    {debut or '?'} -> {fin or '?'} : {club}")
    # Dernier passage selon la date de début
    print(f"    => Dernier club selon Wikidata : {passages[-1][2]}")


# --- Programme principal ------------------------------------------------------------

def main():
    """Demande un nom de joueur puis compare les deux sources."""
    # Saisie du nom (Entrée = joueur par défaut)
    nom = input(f"Nom du joueur [{NOM_PAR_DEFAUT}] : ").strip() or NOM_PAR_DEFAUT
    # Fraîcheur des fichiers
    print("\n=== Fraîcheur du jeu de données Transfermarkt ===")
    for fichier in ("players.csv.gz", "transfers.csv.gz"):
        print(f"    {fichier} : dernière modification {date_modification(fichier)}")
    # Téléchargement et lecture des fichiers
    lignes_joueurs = tm.lire_csv(tm.telecharger("players.csv.gz"))
    lignes_transferts = tm.lire_csv(tm.telecharger("transfers.csv.gz"))
    # Recherche du joueur
    print("\n=== Transfermarkt (jeu de données ouvert, données brutes) ===")
    trouves = trouver_joueurs(lignes_joueurs, nom)
    # Aucun joueur trouvé
    if not trouves:
        print("Joueur introuvable dans players.csv.")
    # Affichage des transferts bruts de chaque joueur trouvé
    for joueur in trouves:
        afficher_transferts_bruts(joueur, lignes_transferts)
    # Comparaison avec Wikidata
    afficher_wikidata(nom)


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
