# -*- coding: utf-8 -*-
"""
Règles du jeu « Trait d'union » (sans aucun dessin).

Principe : à chaque manche, un participant (le « choisisseur ») fixe de 2 à 4 clubs, soit en les choisissant lui-même,
soit en les faisant tirer au hasard. Ensuite, TOUS les participants répondent à tour de rôle sur les mêmes clubs : il
faut citer un joueur qui est passé par TOUS ces clubs. Le choisisseur répond en dernier. Puis le rôle de
choisisseur passe au participant suivant.

Points :
  - bonne réponse : autant de points que de clubs (2 clubs = +2, 4 clubs = +4) ;
  - mauvaise réponse ou « Passer » : -1 point ;
  - un joueur déjà cité dans la partie est refusé SANS pénalité (on peut en proposer un autre).

Les clubs et les joueurs viennent du module donnees (la base chargée), comme pour les autres jeux de Mercatrace.
"""

# --- Importations -------------------------------------------------------------------

import random  # Tirage au hasard des clubs

import donnees as d  # Base de données partagée par tous les jeux

# --- Réglages -----------------------------------------------------------------------

NB_CLUBS_MIN = 2  # Nombre minimum de clubs dans une manche
NB_CLUBS_MAX = 4  # Nombre maximum de clubs dans une manche
POINTS_ERREUR = -1  # Points perdus pour une mauvaise réponse ou un « Passer »
ESSAIS_TIRAGE = 300  # Nombre d'essais avant de renoncer à un tirage au hasard
NB_EXEMPLES = 5  # Nombre de bonnes réponses possibles montrées à la fin d'une manche

# Mémoire des joueurs ayant assez de clubs pour un tirage : {(nombre de clubs, taille de la base): liste}
_CANDIDATS = {}


def candidats_tirage(nb):
    """Liste des joueurs qui ont au moins `nb` clubs connus (ils peuvent servir de base à un tirage au hasard)."""
    # La clé contient la taille de la base : si la base est rechargée, la liste est recalculée
    cle = (nb, len(d.CLUBS_PAR_JOUEUR))
    if cle not in _CANDIDATS:
        _CANDIDATS[cle] = [qid for qid, clubs in d.CLUBS_PAR_JOUEUR.items()
                           if qid in d.JOUEURS and sum(1 for c in clubs if c in d.NOMS_CLUBS) >= nb]
    return _CANDIDATS[cle]


def joueurs_valides(cles):
    """Ensemble des joueurs passés par TOUS les clubs de la liste (intersection des effectifs de chaque club)."""
    # Effectifs des clubs, du plus petit au plus grand : l'intersection se vide plus vite
    ensembles = sorted((d.JOUEURS_PAR_CLUB.get(cle, set()) for cle in cles), key=len)
    if not ensembles:
        return set()
    # On part du plus petit effectif et on garde seulement les joueurs présents dans chacun des autres
    resultat = set(ensembles[0])
    for ensemble in ensembles[1:]:
        resultat &= ensemble
        # Plus personne en commun : inutile de continuer
        if not resultat:
            break
    # Sécurité : on ne garde que les joueurs dont la fiche existe
    return {qid for qid in resultat if qid in d.JOUEURS}


def tirer_clubs(nb, utilises, hasard=random):
    """Tire `nb` clubs au hasard en garantissant qu'au moins un joueur NON encore cité est passé par tous.

    Méthode : on tire un joueur au hasard, puis `nb` de ses clubs. Ce joueur est donc une réponse valide.
    On préfère les tirages avec au moins 2 réponses possibles (plus intéressants) pendant la première moitié des
    essais, puis on accepte une seule réponse possible. Lève ValueError si aucun tirage n'est possible."""
    candidats = candidats_tirage(nb)
    if not candidats:
        raise ValueError("La base ne contient pas assez de clubs pour ce tirage.")
    for essai in range(ESSAIS_TIRAGE):
        qid = hasard.choice(candidats)
        # Un joueur déjà cité ne peut plus être la réponse garantie
        if qid in utilises:
            continue
        # Clubs connus de ce joueur (triés pour que le tirage soit reproductible avec une graine)
        clubs = sorted(c for c in d.CLUBS_PAR_JOUEUR[qid] if c in d.NOMS_CLUBS)
        choisis = hasard.sample(clubs, nb)
        # Réponses encore possibles pour ces clubs
        possibles = joueurs_valides(choisis) - utilises
        minimum = 2 if essai < ESSAIS_TIRAGE // 2 else 1
        if len(possibles) >= minimum:
            return choisis
    raise ValueError("Aucun tirage possible : il reste trop peu de joueurs disponibles.")


class Manche:
    """Une manche : les clubs sont fixés, tous les participants répondent à tour de rôle."""

    def __init__(self, participants, index_choisisseur, cles, utilises):
        """participants : liste de {"nom", "couleur"} ; index_choisisseur : celui qui a fixé les clubs ;
        cles : clés des clubs de la manche ; utilises : ensemble des joueurs déjà cités dans la partie (partagé)."""
        self.participants = participants  # Participants de la partie
        self.choisisseur = index_choisisseur  # Indice du participant qui a fixé les clubs
        self.cles = list(cles)  # Clubs de la manche
        self.utilises = utilises  # Joueurs déjà cités (on y ajoute les bonnes réponses)
        self.valides = joueurs_valides(self.cles)  # Tous les joueurs passés par tous les clubs
        n = len(participants)
        # Ordre de passage : ceux qui suivent le choisisseur, puis le choisisseur en dernier
        self.ordre = [(index_choisisseur + 1 + k) % n for k in range(n - 1)] + [index_choisisseur]
        self.position = 0  # Position dans l'ordre de passage
        self.resultats = {}  # Indice du participant -> {"statut", "joueur", "points"}

    def noms_clubs(self):
        """Noms des clubs de la manche, dans l'ordre."""
        return [d.NOMS_CLUBS[cle] for cle in self.cles]

    def points_si_juste(self):
        """Points gagnés pour une bonne réponse : un par club."""
        return len(self.cles)

    def courant(self):
        """Indice du participant qui répond en ce moment."""
        return self.ordre[self.position]

    def proposer(self, qid):
        """Le participant courant propose un joueur ; renvoie un dictionnaire :
        {"ok": False, "raison": ...} si la proposition est refusée sans pénalité (joueur déjà cité) ;
        {"ok": True, "juste": bool, "points": int, "manquants": [clubs où le joueur n'a pas joué]} sinon."""
        # Joueur déjà cité plus tôt dans la partie : refusé, le participant peut en proposer un autre
        if qid in self.utilises:
            return {"ok": False, "raison": f"{d.JOUEURS[qid]['nom']} a déjà été cité dans cette partie : propose-en un autre."}
        if qid in self.valides:
            # Bonne réponse : le joueur ne pourra plus être cité
            self.utilises.add(qid)
            points = self.points_si_juste()
            self.resultats[self.courant()] = {"statut": "juste", "joueur": qid, "points": points}
            return {"ok": True, "juste": True, "points": points, "manquants": []}
        # Mauvaise réponse : on indique les clubs où le joueur n'a pas joué
        manquants = [d.NOMS_CLUBS[cle] for cle in self.cles if qid not in d.JOUEURS_PAR_CLUB.get(cle, set())]
        self.resultats[self.courant()] = {"statut": "faux", "joueur": qid, "points": POINTS_ERREUR}
        return {"ok": True, "juste": False, "points": POINTS_ERREUR, "manquants": manquants}

    def passer(self):
        """Le participant courant passe son tour : il perd des points, comme pour une erreur."""
        self.resultats[self.courant()] = {"statut": "passe", "joueur": None, "points": POINTS_ERREUR}
        return {"ok": True, "juste": False, "points": POINTS_ERREUR, "manquants": []}

    def a_repondu(self):
        """Vrai quand le participant courant a déjà terminé son tour (bonne réponse, erreur ou passe)."""
        return self.courant() in self.resultats

    def avancer(self):
        """Passe au participant suivant ; renvoie False quand tout le monde a répondu."""
        if self.position + 1 >= len(self.ordre):
            return False
        self.position += 1
        return True

    def exemples(self):
        """Quelques bonnes réponses restantes (les plus célèbres d'abord) et leur nombre total."""
        restants = [qid for qid in self.valides if qid not in self.utilises]
        # Les plus célèbres d'abord (même critère que les autres jeux), identifiant en cas d'égalité
        restants.sort(key=lambda qid: (-d.JOUEURS[qid]["liens"], str(qid)))
        return restants[:NB_EXEMPLES], len(restants)
