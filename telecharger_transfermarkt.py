# -*- coding: utf-8 -*-
"""
Téléchargement rapide des joueurs et de leurs transferts (jeu de données ouvert
"transfermarkt-datasets", licence CC0, mis à jour chaque semaine).

Ce script :
  1. télécharge deux petits fichiers compressés (joueurs + transferts) : quelques secondes ;
  2. reconstitue la carrière de chaque joueur à partir de ses transferts ;
  3. écrit joueurs_brut.json, dans le MÊME format que collecte_wikidata.py,
     donc interface_joueurs.py fonctionne sans changement.

Relancer ce script = mettre à jour la base (les données sources sont rafraîchies chaque semaine).

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import csv  # Lecture des fichiers CSV (tableaux)
import gzip  # Décompression des fichiers .gz
import json  # Écriture du fichier joueurs_brut.json
import os  # Chemins de fichiers
import sys  # Pour quitter proprement quand ce fichier est lancé seul dans Thonny
import time  # Chronomètre
import urllib.error  # Erreurs de téléchargement
import urllib.request  # Téléchargement HTTP
from datetime import date, timedelta  # Calcul de la période à compléter avec Wikidata

import donnees as d  # Pour afficher l'avancement (d.PROGRES) quand ce script est appelé par accueil.py


class ErreurTelechargement(Exception):
    """Levée quand un fichier n'a pas pu être téléchargé (pas de sys.exit : accueil.py peut l'appeler sans se fermer)."""

# --- Paramètres ---------------------------------------------------------------------

# Dossier où sont publiés les fichiers du jeu de données (adresse indiquée dans son README)
URL_BASE = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/"

# Dossier où tout est écrit (fourni par donnees.py)
DOSSIER = d.DOSSIER  # Même dossier de données que le jeu (à côté du script, ou Mercatrace_donnees à côté du .exe)

# Fichier de sortie : la base lue par le jeu
FICHIER_SORTIE = d.FICHIER_DONNEES  # Le fichier que le jeu lit

# Identification du programme (certains serveurs refusent les requêtes sans User-Agent)
USER_AGENT = "MercatraceTelechargement/0.1 (projet etudiant BUT GEII; usage personnel)"

# True : après la reconstitution, on complète les carrières courtes (peu de clubs) avec leur historique
# sur Wikidata. Cela prend plusieurs minutes (le robot GitHub s'en charge) : mets False pour un essai rapide.
COMPLETER_CARRIERES = True

# True : après la reconstitution, on complète les transferts récents avec Wikidata
# (le jeu de données Transfermarkt a du retard). Mets False pour désactiver.
AJOUTER_MISE_A_JOUR_WIKIDATA = True

# "Clubs" qui ne sont pas de vrais clubs : ils servent seulement à dater un départ
CLUBS_IGNORES = {"without club", "retired", "career break", "unknown", "own youth"}


# --- Téléchargement et lecture ------------------------------------------------------

def telecharger(nom_fichier, rapporter=print):
    """Télécharge un fichier du jeu de données et renvoie son chemin local (lève ErreurTelechargement si ça échoue)."""
    # Adresse complète du fichier
    url = URL_BASE + nom_fichier
    # Chemin où on l'enregistre
    chemin = os.path.join(DOSSIER, nom_fichier)
    # Affichage de l'étape
    rapporter(f"Téléchargement : {nom_fichier}")
    d.PROGRES["texte"] = f"Téléchargement de {nom_fichier}"
    # Prépare la requête avec l'en-tête User-Agent
    requete = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        # Ouvre la connexion (délai maximum de 120 secondes)
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            # Lit tout le contenu du fichier
            contenu = reponse.read()
    except urllib.error.HTTPError as erreur:
        # Le serveur a répondu par une erreur (ex. 404 : fichier absent, 403 : refusé)
        raise ErreurTelechargement(f"Erreur HTTP {erreur.code} pour {nom_fichier}.") from erreur
    except urllib.error.URLError as erreur:
        # Problème de connexion (pas d'internet...)
        raise ErreurTelechargement(f"Erreur réseau pour {nom_fichier} : {erreur.reason}") from erreur
    # Enregistre le fichier sur le disque
    with open(chemin, "wb") as f:
        f.write(contenu)
    # Affiche la taille téléchargée
    rapporter(f"  -> {len(contenu) / 1_000_000:.1f} Mo")
    # Renvoie le chemin local
    return chemin


def lire_csv(chemin):
    """Lit un CSV compressé (.csv.gz) et renvoie la liste de ses lignes (dictionnaires)."""
    # Ouvre le fichier compressé en mode texte (UTF-8)
    with gzip.open(chemin, "rt", encoding="utf-8", newline="") as f:
        # DictReader : chaque ligne devient un dictionnaire {nom de colonne: valeur}
        return list(csv.DictReader(f))


def verifier_colonnes(lignes, colonnes_requises, nom):
    """Vérifie que les colonnes nécessaires existent (lève ErreurTelechargement sinon, avec le détail)."""
    # Colonnes réellement présentes dans le fichier (vide si le fichier est vide)
    presentes = list(lignes[0].keys()) if lignes else []
    # Colonnes manquantes
    manquantes = [c for c in colonnes_requises if c not in presentes]
    # Si tout est là, c'est bon
    if not manquantes:
        return
    # Sinon on explique clairement le problème
    raise ErreurTelechargement(f"Le fichier {nom} n'a pas la structure attendue.\n"
                               f"  Colonnes manquantes : {manquantes}\n  Colonnes présentes  : {presentes}\n"
                               "  Envoie ce message pour que le script soit adapté.")


# --- Reconstitution des carrières ---------------------------------------------------

def annee(date_texte):
    """Renvoie l'année (4 premiers caractères) d'une date 'AAAA-MM-JJ', ou None si vide."""
    # Garde les 4 premiers caractères si le texte est assez long, sinon None
    return date_texte[:4] if date_texte and len(date_texte) >= 4 else None


def club_valide(club_id, club_nom):
    """Vrai si c'est un vrai club (identifiant présent et nom non ignoré)."""
    # Pas d'identifiant : pas un club
    if not club_id:
        return False
    # Les faux clubs ("Without Club", "Retired"...) sont écartés
    return (club_nom or "").strip().lower() not in CLUBS_IGNORES


def nombre(texte):
    """Convertit un texte en entier ; renvoie 0 si vide ou invalide."""
    try:
        # Les valeurs peuvent être de la forme "180000000.0"
        return int(float(texte))
    except (TypeError, ValueError):
        # Texte vide ou non numérique
        return 0


# Championnats dont les clubs sont « faciles » (niveau Facile de Parcours mystère) : 1re division des 5 grands
# championnats (Angleterre, Espagne, Italie, Allemagne, France) et du Portugal, d'après les codes de Transfermarkt
COMPETITIONS_FACILES = {"GB1", "ES1", "IT1", "L1", "FR1", "PO1"}


# Un club n'est « de 1re division » que s'il a au moins ce nombre de joueurs ACTIFS dans le fichier : les clubs descendus ou
# montés récemment gardent quelques joueurs avec une ancienne fiche (1 à 10 joueurs), les vrais clubs de 1re division en ont 25 à 40
MIN_JOUEURS_ACTIFS = 12


def clubs_premiere_division(lignes_joueurs):
    """Identifiants des clubs actuellement en 1re division des 5 grands championnats ou du Portugal.

    Chaque joueur du fichier indique son club actuel (current_club_id) et le championnat de ce club
    (current_club_domestic_competition_id). Pour ne pas compter les clubs d'anciennes saisons (Carpi, Ajaccio...),
    seuls les joueurs de la saison la plus récente (last_season) sont pris, et un club doit en avoir au moins
    MIN_JOUEURS_ACTIFS : on obtient exactement 20 clubs en Angleterre, Espagne et Italie, 18 en Allemagne, France, Portugal."""
    # Saison la plus récente du fichier (comparaison de textes "2025" : suffisante pour des années à 4 chiffres)
    recente = max((l.get("last_season") or "" for l in lignes_joueurs), default="")
    # Nombre de joueurs actifs de chaque club d'un championnat « facile »
    actifs = {}
    for l in lignes_joueurs:
        club = l.get("current_club_id")
        if club and (l.get("last_season") or "") == recente and (l.get("current_club_domestic_competition_id") or "") in COMPETITIONS_FACILES:
            actifs[club] = actifs.get(club, 0) + 1
    # Liste triée : le fichier produit est toujours identique pour les mêmes données
    return sorted((club for club, n in actifs.items() if n >= MIN_JOUEURS_ACTIFS), key=lambda x: (len(x), x))


def construire_base(lignes_joueurs, lignes_transferts):
    """Construit {"clubs": {...}, "joueurs": {...}} à partir des deux tableaux."""
    # Dictionnaire des clubs : identifiant -> nom
    clubs = {}
    # Dictionnaire des joueurs : identifiant -> fiche
    joueurs = {}

    # Étape 1 : une fiche par joueur à partir du fichier des joueurs
    for l in lignes_joueurs:
        # Identifiant du joueur
        pid = l["player_id"]
        # Valeur marchande maximale : sert de mesure de notoriété (pour trier les suggestions)
        notoriete = nombre(l.get("highest_market_value_in_eur")) or nombre(l.get("market_value_in_eur"))
        # Création de la fiche (carrière vide pour l'instant)
        joueurs[pid] = {
            "nom": l["name"],  # Nom du joueur
            "naissance": (l.get("date_of_birth") or "")[:10],  # Date AAAA-MM-JJ ou vide
            "liens": notoriete,  # Mesure de notoriété (nom gardé pour compatibilité avec l'interface)
            "carriere": [],  # Rempli à l'étape 3
        }
        # Club actuel, mémorisé pour les joueurs sans transfert
        joueurs[pid]["_club_actuel"] = (l.get("current_club_id"), l.get("current_club_name"))

    # Étape 2 : regroupe les transferts par joueur
    transferts_par_joueur = {}
    for t in lignes_transferts:
        # Ajoute le transfert à la liste de son joueur
        transferts_par_joueur.setdefault(t["player_id"], []).append(t)

    # Étape 3 : reconstitue la carrière de chaque joueur
    for pid, liste in transferts_par_joueur.items():
        # Joueur présent dans les transferts mais absent du fichier des joueurs : on crée sa fiche
        if pid not in joueurs:
            joueurs[pid] = {"nom": liste[0].get("player_name") or pid, "naissance": "",
                            "liens": 0, "carriere": [], "_club_actuel": (None, None)}
        # Tri des transferts par date
        liste.sort(key=lambda t: t["transfer_date"] or "")
        # Passages en club : listes [club_id, début, fin]
        passages = []
        for t in liste:
            # Année du transfert
            an = annee(t["transfer_date"])
            # Le passage encore ouvert (dernier de la liste, sans date de fin) se termine ici
            if passages and passages[-1][2] is None:
                passages[-1][2] = an
            # Premier transfert : on ajoute le club de départ (début inconnu)
            elif not passages and club_valide(t["from_club_id"], t["from_club_name"]):
                clubs[t["from_club_id"]] = t["from_club_name"]
                passages.append([t["from_club_id"], None, an])
            # Club d'arrivée : nouveau passage commençant cette année-là
            if club_valide(t["to_club_id"], t["to_club_name"]):
                clubs[t["to_club_id"]] = t["to_club_name"]
                passages.append([t["to_club_id"], an, None])
        # Enregistre la carrière dans la fiche
        joueurs[pid]["carriere"] = passages

    # Étape 4 : joueurs sans aucun transfert -> seulement leur club actuel
    for fiche in joueurs.values():
        # Club actuel enregistré à l'étape 1 (puis retiré de la fiche)
        club_id, club_nom = fiche.pop("_club_actuel")
        # Si la carrière est vide et que le club actuel est valide, on le met
        if not fiche["carriere"] and club_valide(club_id, club_nom):
            clubs[club_id] = club_nom
            fiche["carriere"] = [[club_id, None, None]]

    # Les joueurs sans aucun club sont conservés pour l'instant : le complément Wikidata peut encore leur en
    # donner (ceux qui restent vides sont retirés juste avant l'écriture du fichier, dans main)
    # Renvoie la base complète ("premiere_division" : clubs faciles, lus par donnees.py)
    return {"clubs": clubs, "joueurs": joueurs, "premiere_division": clubs_premiere_division(lignes_joueurs)}


# --- Programme principal ------------------------------------------------------------

def construire_et_ecrire(rapporter=print):
    """Télécharge, convertit et écrit joueurs_brut.json ; renvoie le nombre de joueurs écrits.

    rapporter : fonction appelée avec chaque ligne d'avancement (print par défaut ; accueil.py peut y passer
    autre chose). d.PROGRES["texte"] est aussi mis à jour à chaque étape, pour la page d'accueil.
    Lève ErreurTelechargement si les fichiers sources n'ont pas pu être téléchargés ou lus : à la différence de
    l'ancienne version, cette fonction ne ferme JAMAIS le programme (pas de sys.exit), pour pouvoir être appelée
    depuis accueil.py sans fermer la fenêtre du jeu."""
    # Chronomètre
    debut = time.time()
    # Téléchargement des deux fichiers
    chemin_joueurs = telecharger("players.csv.gz", rapporter)
    chemin_transferts = telecharger("transfers.csv.gz", rapporter)
    # Lecture des tableaux
    d.PROGRES["texte"] = "Lecture des joueurs et des transferts téléchargés"
    lignes_joueurs = lire_csv(chemin_joueurs)
    lignes_transferts = lire_csv(chemin_transferts)
    rapporter(f"{len(lignes_joueurs)} joueurs, {len(lignes_transferts)} transferts lus.")
    # Vérification de la structure des fichiers
    verifier_colonnes(lignes_joueurs, ["player_id", "name"], "players.csv.gz")
    verifier_colonnes(lignes_transferts, ["player_id", "transfer_date", "from_club_id", "to_club_id",
                                          "from_club_name", "to_club_name"], "transfers.csv.gz")
    # Reconstitution des carrières
    d.PROGRES["texte"] = "Reconstitution des carrières"
    base = construire_base(lignes_joueurs, lignes_transferts)
    # Complément des carrières courtes avec l'historique de Wikidata (si activé et si le module est présent)
    if COMPLETER_CARRIERES:
        try:
            d.PROGRES["texte"] = "Complément des carrières courtes (Wikidata, peut prendre plusieurs minutes)"
            # Import ici pour que ce script reste utilisable seul
            import completer_carrieres
            # Modifie la base sur place
            completer_carrieres.completer_carrieres(base)
        except ImportError:
            # Fichier completer_carrieres.py absent du dossier
            rapporter("completer_carrieres.py introuvable : complément des carrières ignoré.")
        except Exception as erreur:
            # Toute autre erreur : on garde la base Transfermarkt déjà construite
            rapporter(f"Complément des carrières ignoré à cause d'une erreur ({type(erreur).__name__} : {erreur}).")
    # Complément : transferts récents depuis Wikidata (si activé et si le module est présent)
    if AJOUTER_MISE_A_JOUR_WIKIDATA:
        try:
            d.PROGRES["texte"] = "Transferts récents (Wikidata)"
            # Import ici pour que ce script reste utilisable seul
            import mise_a_jour_wikidata
            # La période interrogée sur Wikidata commence 45 jours avant le DERNIER transfert connu de Transfermarkt
            # (au moins 150 jours) : tout ce que sa copie n'a pas encore est ainsi couvert
            try:
                aujourdhui = date.today()
                dates = [date.fromisoformat(t["transfer_date"][:10]) for t in lignes_transferts if t.get("transfer_date")]
                derniere = max(x for x in dates if x <= aujourdhui)
                jours = (aujourdhui - (derniere - timedelta(days=45))).days
                mise_a_jour_wikidata.JOURS_EN_ARRIERE = min(max(jours, 150), 900)
                rapporter(f"Dernier transfert Transfermarkt : {derniere} -> Wikidata interrogé sur "
                         f"{mise_a_jour_wikidata.JOURS_EN_ARRIERE} jours.")
            except (ValueError, TypeError):
                # Dates illisibles : on garde la période par défaut
                pass
            # Modifie la base sur place
            mise_a_jour_wikidata.appliquer_mises_a_jour(base)
        except ImportError:
            # Fichier mise_a_jour_wikidata.py absent du dossier
            rapporter("mise_a_jour_wikidata.py introuvable : étape Wikidata ignorée.")
        except Exception as erreur:
            # Toute autre erreur de l'étape Wikidata : on garde la base Transfermarkt déjà construite
            rapporter(f"Étape Wikidata ignorée à cause d'une erreur ({type(erreur).__name__} : {erreur}).")
    # On retire les joueurs qui n'ont aucun club (inutilisables dans le jeu)
    base["joueurs"] = {pid: fiche for pid, fiche in base["joueurs"].items() if fiche["carriere"]}
    # Écriture du fichier final (fichier temporaire puis remplacement, pour ne jamais laisser un fichier à moitié écrit)
    d.PROGRES["texte"] = "Écriture de joueurs_brut.json"
    with open(FICHIER_SORTIE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    os.replace(FICHIER_SORTIE + ".tmp", FICHIER_SORTIE)
    # Résumé
    taille = os.path.getsize(FICHIER_SORTIE) / 1_000_000
    rapporter("=" * 60)
    rapporter(f"{len(base['joueurs'])} joueurs, {len(base['clubs'])} clubs")
    rapporter(f"Fichier : {FICHIER_SORTIE} ({taille:.1f} Mo) - durée {time.time() - debut:.0f} s")
    return len(base["joueurs"])


def main():
    """Point d'entrée en ligne de commande (lancé seul dans Thonny) : affiche les erreurs puis s'arrête proprement."""
    try:
        construire_et_ecrire()
    except ErreurTelechargement as erreur:
        print(str(erreur))
        sys.exit(1)


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
