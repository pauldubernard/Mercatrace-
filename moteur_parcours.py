# -*- coding: utf-8 -*-
"""
Règles du jeu « Parcours mystère » (sans aucun dessin).

Un joueur célèbre est caché. On dévoile sa carrière club par club, en commençant par le premier : à chaque mauvaise
réponse (ou chaque fois qu'on demande un indice), un indice de plus apparaît. Après tous les clubs, un dernier indice
donne l'année de naissance. Le score d'un participant est le nombre d'indices dont il a eu besoin : moins il y en a,
mieux c'est. En concours, tous les participants cherchent le même joueur, chacun à son tour, et le meilleur score gagne.
"""

# --- Importations -------------------------------------------------------------------

import random  # Tirage au hasard du joueur mystère

import donnees as d  # Base de données partagée par tous les jeux
import moteur_liaison as liaison  # On y reprend la liste des joueurs les plus célèbres

# --- Réglages -----------------------------------------------------------------------

# Niveaux : nombre de joueurs célèbres parmi lesquels le joueur mystère est tiré (les plus cotés)
NIVEAUX = {"Facile": 300, "Moyen": 1000, "Difficile": 3000}

# Niveau Facile : seuls les clubs de 1re division des 5 grands championnats et du Portugal sont montrés en indices
# (les autres clubs sont trop difficiles à reconnaître) ; il en faut au moins MIN_LIGNES pour que l'énigme ait un sens
NIVEAU_CLUBS_FACILES = "Facile"

# Un joueur mystère doit avoir au moins ce nombre de lignes de carrière (sinon il n'y aurait presque pas d'indices)
MIN_LIGNES = 3


def texte_ligne(ligne):
    """Texte d'un indice de carrière : « 2008 - 2016 : SL Benfica » (« … » si l'année de fin est inconnue)."""
    debut, fin, nom = ligne
    return f"{debut or '?'} - {fin or '…'} : {nom}"


def lignes_du_niveau(qid, niveau="Moyen"):
    """Lignes de carrière montrées comme indices : toutes, sauf au niveau Facile où seuls les clubs « faciles » restent.

    Si la base ne connaît aucun club facile (ancien fichier de données), rien n'est filtré."""
    lignes = d.carriere_affichee(qid, avec_cle=True)
    if niveau == NIVEAU_CLUBS_FACILES and d.CLES_FACILES:
        lignes = [ligne for ligne in lignes if ligne[3] in d.CLES_FACILES]
    # On enlève la clé : texte_ligne attend (début, fin, nom)
    return [ligne[:3] for ligne in lignes]


def construire_indices(qid, niveau="Moyen"):
    """Liste des indices d'un joueur, dans l'ordre où ils seront dévoilés : ses clubs, puis son année de naissance."""
    indices = [texte_ligne(ligne) for ligne in lignes_du_niveau(qid, niveau)]
    naissance = d.JOUEURS[qid].get("naissance") or ""
    # Dernier indice : l'année de naissance, si la base la connaît
    if naissance[:4].isdigit():
        indices.append(f"Né en {naissance[:4]}")
    return indices


def tirer_joueur(niveau="Moyen", hasard=random):
    """Tire le joueur mystère parmi les joueurs célèbres du niveau ; lève ValueError si aucun ne convient."""
    celebres = liaison.joueurs_celebres(NIVEAUX[niveau])
    # Seuls ceux dont la carrière a assez de lignes donnent une énigme intéressante
    candidats = [qid for qid in celebres if len(lignes_du_niveau(qid, niveau)) >= MIN_LIGNES]
    if not candidats:
        raise ValueError("Aucun joueur célèbre n'a assez de clubs dans la base pour ce niveau.")
    return hasard.choice(candidats)


class Manche:
    """Une manche : le même joueur mystère pour tous les participants, chacun cherche à son tour."""

    def __init__(self, participants, mystere, niveau="Moyen"):
        """participants : liste de dictionnaires {"nom": ..., "couleur": ...} ; mystere : identifiant du joueur caché ;
        niveau : "Facile", "Moyen" ou "Difficile" (au niveau Facile, seuls les clubs de 1re division sont montrés)."""
        self.participants = participants  # Participants dans l'ordre de passage
        self.mystere = mystere  # Identifiant du joueur caché
        self.indices = construire_indices(mystere, niveau)  # Tous les indices, dans l'ordre
        n = len(participants)
        self.reveles = [1] * n  # Nombre d'indices dévoilés pour chaque participant (le premier l'est d'office)
        self.reussis = [False] * n  # Vrai quand le participant a trouvé le joueur
        self.termines = [False] * n  # Vrai quand le tour du participant est fini (trouvé, perdu ou abandonné)
        self.tour = 0  # Indice du participant qui joue

    def indices_visibles(self):
        """Indices actuellement dévoilés pour le participant dont c'est le tour."""
        return self.indices[:self.reveles[self.tour]]

    def indice_suivant(self):
        """Dévoile un indice de plus au participant dont c'est le tour ; renvoie False s'il n'y en a plus."""
        if self.reveles[self.tour] >= len(self.indices):
            return False
        self.reveles[self.tour] += 1
        return True

    def proposer(self, qid):
        """Le participant propose un joueur ; renvoie {"gagne": bool, "perdu": bool}.

        Un joueur faux dévoile l'indice suivant ; s'il n'y en a plus, le participant a perdu."""
        if qid == self.mystere:
            self.reussis[self.tour] = True
            self.termines[self.tour] = True
            return {"gagne": True, "perdu": False}
        # Mauvaise réponse : indice suivant, ou fin du tour s'ils sont tous visibles
        if not self.indice_suivant():
            self.termines[self.tour] = True
            return {"gagne": False, "perdu": True}
        return {"gagne": False, "perdu": False}

    def abandonner(self):
        """Le participant dont c'est le tour abandonne : il n'a pas de score."""
        self.termines[self.tour] = True

    def a_fini_son_tour(self):
        """Vrai quand le participant a trouvé le joueur, perdu ou abandonné."""
        return self.termines[self.tour]

    def passer_au_suivant(self):
        """Passe au participant suivant ; renvoie False quand tout le monde est passé."""
        if self.tour + 1 >= len(self.participants):
            return False
        self.tour += 1
        return True

    def score(self, i):
        """Score du participant i : nombre d'indices utilisés (None s'il n'a pas trouvé)."""
        return self.reveles[i] if self.reussis[i] else None

    def classement(self):
        """Classement : liste de (indice du participant, score ou None, rang), les meilleurs scores d'abord.

        Les ex æquo ont le même rang ; ceux qui n'ont pas trouvé sont derniers."""
        ordre = sorted(range(len(self.participants)), key=lambda i: (self.score(i) is None, self.score(i) or 0, i))
        resultat = []
        rang = 0
        precedent = "aucun"
        for position, i in enumerate(ordre, start=1):
            score = self.score(i)
            # Le rang ne change pas tant que le score reste le même
            if score != precedent:
                rang = position
                precedent = score
            resultat.append((i, score, rang))
        return resultat

    def vainqueurs(self):
        """Indices des participants qui ont trouvé avec le moins d'indices (liste vide si personne n'a trouvé)."""
        return [i for i, score, rang in self.classement() if rang == 1 and score is not None]
