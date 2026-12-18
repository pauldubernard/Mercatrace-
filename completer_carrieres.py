# -*- coding: utf-8 -*-
"""
Complément des carrières incomplètes.

Le jeu de données ouvert Transfermarkt contient trop peu de transferts : beaucoup de joueurs
(surtout les carrières longues ou anciennes) n'y ont qu'un ou deux clubs. Ce script complète
ces joueurs avec leur historique de clubs sur Wikidata :

  1. on repère les joueurs qui ont peu de clubs (MAX_CLUBS ou moins), les plus célèbres d'abord ;
  2. on les interroge par lots sur Wikidata, grâce à leur identifiant Transfermarkt (propriété P2446) ;
  3. on ajoute à leur carrière les clubs qui manquent (sans doublon, sans équipes nationales) ;
  4. on s'arrête si la durée maximale est dépassée : les joueurs les plus célèbres sont déjà faits.

Transfermarkt reste la base : Wikidata ne fait que combler les trous.
Ce script est appelé automatiquement par telecharger_transfermarkt.py.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import time  # Pauses entre requêtes et durée maximale

import collecte_wikidata as cw  # Fonction d'interrogation de Wikidata (gère les erreurs et les délais)
import donnees as d  # Fonction de normalisation des noms de clubs
import mise_a_jour_wikidata as mw  # Fonction est_selection() : reconnaît une sélection nationale

# --- Paramètres ---------------------------------------------------------------------

# Un joueur est complété s'il a au plus ce nombre de clubs (mets 99 pour compléter tout le monde)
MAX_CLUBS = 3

# Nombre de joueurs interrogés dans une seule requête Wikidata
TAILLE_LOT = 150

# Pause entre deux requêtes (secondes)
PAUSE = 1.2

# Durée maximale de l'étape (secondes) : au-delà, on s'arrête avec ce qui est déjà fait
DUREE_MAX = 1500


# --- Requête et lecture des résultats -----------------------------------------------

def construire_requete(identifiants):
    """Requête SPARQL : tous les passages en équipe des joueurs dont l'identifiant Transfermarkt est donné."""
    # Liste des identifiants entre guillemets, séparés par des espaces (syntaxe VALUES)
    valeurs = " ".join(f'"{i}"' for i in identifiants)
    return f"""
    SELECT DISTINCT ?tm ?club ?clubLabel ?clubTm ?debut ?fin WHERE {{
      # Identifiants Transfermarkt demandés
      VALUES ?tm {{ {valeurs} }}
      # Joueur correspondant (propriété P2446 : identifiant Transfermarkt)
      ?joueur wdt:P2446 ?tm ;
              p:P54 ?statement .
      # Passage en équipe (P54), avec dates de début (P580) et de fin (P582) facultatives
      ?statement ps:P54 ?club .
      OPTIONAL {{ ?statement pq:P580 ?debut . }}
      OPTIONAL {{ ?statement pq:P582 ?fin . }}
      # Identifiant Transfermarkt du club (P7223), facultatif
      OPTIONAL {{ ?club wdt:P7223 ?clubTm . }}
      # Noms lisibles des clubs
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }}
    }}
    """


def simplifier(lignes):
    """Transforme les lignes Wikidata en {identifiant Transfermarkt: [(début, fin, clé du club, nom du club)]}."""
    resultat = {}
    for ligne in lignes:
        # Fonction interne : valeur d'une variable, ou None si elle est absente
        def val(cle):
            return ligne.get(cle, {}).get("value")
        # Nom du club ; les sélections nationales et olympiques sont ignorées
        nom_club = val("clubLabel") or ""
        # (est_selection est définie dans mise_a_jour_wikidata.py : elle garde l'Olympique de Marseille, l'Olympique Lyonnais...)
        if mw.est_selection(nom_club):
            continue
        # Clé du club : identifiant Transfermarkt s'il existe, sinon "wd:" + identifiant Wikidata
        club_cle = val("clubTm") or "wd:" + val("club").rsplit("/", 1)[-1]
        # Années de début et de fin (4 premiers caractères d'une date ISO), ou None
        debut = (val("debut") or "")[:4] or None
        fin = (val("fin") or "")[:4] or None
        resultat.setdefault(val("tm"), []).append((debut, fin, club_cle, nom_club))
    return resultat


# --- Fusion dans la base ------------------------------------------------------------

def completer_joueur(base, fiche, passages):
    """Ajoute à la fiche les passages de Wikidata qui lui manquent ; renvoie le nombre de passages ajoutés."""
    ajoutes = 0
    for debut, fin, club_cle, nom_club in passages:
        cle_nom = d.cle_club(nom_club)
        # Passages déjà présents pour ce même club (reconnu par son identifiant ou par sa clé : "FC" ignoré)
        memes = [p for p in fiche["carriere"]
                 if p[0] == club_cle or d.cle_club(base["clubs"].get(p[0], "")) == cle_nom]
        if memes:
            # Même club déjà connu : on n'ajoute un passage que si ses dates sont clairement différentes
            # (cas d'un retour dans le club). Une date inconnue ou proche (1 an) = même passage.
            if not debut or any(p[1] is None or abs(int(p[1]) - int(debut)) <= 1 for p in memes):
                continue
        # Nouveau passage : on enregistre le club (le nom Transfermarkt est conservé s'il existe) et on l'ajoute
        base["clubs"].setdefault(club_cle, nom_club)
        fiche["carriere"].append([club_cle, debut, fin])
        ajoutes += 1
    # La carrière est remise dans l'ordre chronologique (les années inconnues d'abord)
    if ajoutes:
        fiche["carriere"].sort(key=lambda passage: passage[1] or "")
    return ajoutes


def candidats(base):
    """Identifiants des joueurs à compléter : peu de clubs, les plus célèbres en premier."""
    # Joueurs ayant au plus MAX_CLUBS clubs différents (les carrières vides en font partie)
    courts = [pid for pid, fiche in base["joueurs"].items() if len({p[0] for p in fiche["carriere"]}) <= MAX_CLUBS]
    # Tri par notoriété décroissante (valeur marchande maximale)
    courts.sort(key=lambda pid: -base["joueurs"][pid]["liens"])
    return courts


# --- Programme principal ------------------------------------------------------------

def completer_carrieres(base):
    """Complète les carrières courtes de la base (modifiée sur place) ; renvoie des statistiques."""
    debut_total = time.time()
    a_traiter = candidats(base)
    print(f"Complément des carrières : {len(a_traiter)} joueurs ont {MAX_CLUBS} clubs ou moins.")
    stats = {"joueurs_completes": 0, "clubs_ajoutes": 0, "lots_ok": 0, "lots_echec": 0, "arret_duree": False}
    # Parcours par lots de TAILLE_LOT joueurs
    for numero in range(0, len(a_traiter), TAILLE_LOT):
        # Durée maximale dépassée : on s'arrête, les joueurs les plus célèbres sont déjà faits
        if time.time() - debut_total > DUREE_MAX:
            stats["arret_duree"] = True
            print(f"  Durée maximale atteinte ({DUREE_MAX} s) : arrêt du complément.")
            break
        lot = a_traiter[numero:numero + TAILLE_LOT]
        try:
            # Interrogation de Wikidata pour ce lot, puis regroupement par joueur
            par_joueur = simplifier(cw.interroger(construire_requete(lot)))
            stats["lots_ok"] += 1
        except Exception as erreur:
            # Une erreur sur un lot n'arrête pas les autres
            stats["lots_echec"] += 1
            print(f"  Lot {numero // TAILLE_LOT + 1} ignoré ({type(erreur).__name__} : {erreur})")
            time.sleep(PAUSE)
            continue
        # Fusion des clubs trouvés dans les fiches du lot
        for pid in lot:
            ajoutes = completer_joueur(base, base["joueurs"][pid], par_joueur.get(pid, []))
            if ajoutes:
                stats["joueurs_completes"] += 1
                stats["clubs_ajoutes"] += ajoutes
        # Suivi de l'avancement toutes les 10 requêtes
        if stats["lots_ok"] % 10 == 0:
            print(f"  {min(numero + TAILLE_LOT, len(a_traiter))}/{len(a_traiter)} joueurs traités")
        time.sleep(PAUSE)
    print(f"  {stats['joueurs_completes']} joueurs complétés, {stats['clubs_ajoutes']} clubs ajoutés "
          f"({stats['lots_ok']} lots réussis, {stats['lots_echec']} en échec, {time.time() - debut_total:.0f} s).")
    return stats
