# -*- coding: utf-8 -*-
"""
Règles du jeu « Relie les joueurs » (sans aucun dessin).

Principe : on a deux joueurs, un de départ et un d'arrivée (tirés au hasard parmi les joueurs les plus célèbres, ou
choisis). Il faut les relier en alternant club et joueur, par exemple :
    Lionel Messi -> FC Barcelona -> Gérard Piqué -> Manchester United -> Bruno Fernandes
Chaque club doit être un club où le joueur précédent a joué, et chaque joueur doit être passé par le club précédent.
La « longueur » d'une liaison est le nombre de maillons du milieu (ici 3 : Barcelone, Piqué, Manchester United).
En concours, chaque participant construit à son tour sa propre liaison sur le même duel : la plus courte gagne.

Les noms de clubs et de joueurs viennent du module donnees (la base chargée), comme pour « La Chaîne des carrières ».
"""

# --- Importations -------------------------------------------------------------------

import random  # Tirage au hasard des joueurs
from collections import deque  # File pour le parcours en largeur de la base

import donnees as d  # Base de données partagée par tous les jeux

# --- Réglages -----------------------------------------------------------------------

# Niveaux : nombre de joueurs célèbres dans le tirage (les plus cotés), et longueurs de liaison voulues (min, max)
NIVEAUX = {"Facile": {"celebres": 300, "min": 1, "max": 3},
           "Moyen": {"celebres": 1000, "min": 3, "max": 5},
           "Difficile": {"celebres": 3000, "min": 3, "max": 7}}

# Longueur maximale acceptée pour un duel dont un joueur (ou les deux) est choisi à la main
LONGUEUR_MAX = 9

# Nombre d'essais de départ différents avant de renoncer à un tirage
ESSAIS_TIRAGE = 40


def joueurs_celebres(nombre):
    """Renvoie les identifiants des `nombre` joueurs les plus célèbres (valeur marchande la plus élevée)."""
    # Joueurs triés par valeur décroissante (à égalité, par identifiant pour un résultat stable)
    tries = sorted(d.JOUEURS, key=lambda qid: (-d.JOUEURS[qid]["liens"], str(qid)))
    # Seuls ceux qui ont au moins un club peuvent servir de départ ou d'arrivée
    return [qid for qid in tries if d.CLUBS_PAR_JOUEUR.get(qid)][:nombre]


def explorer(depart, aretes_max):
    """Parcours en largeur depuis un joueur ; renvoie (parents, distances) pour chaque maillon atteint.

    Les maillons sont des couples ("joueur", identifiant) ou ("club", clé). La distance est le nombre de passages
    joueur -> club -> joueur... (une arête par passage) ; aretes_max limite la profondeur du parcours."""
    # Maillon de départ, sans parent, à distance 0
    debut = ("joueur", depart)
    parents = {debut: None}
    distances = {debut: 0}
    file = deque([debut])
    # On traite les maillons dans l'ordre de découverte
    while file:
        maillon = file.popleft()
        # On ne va pas plus loin que la profondeur voulue
        if distances[maillon] >= aretes_max:
            continue
        genre, cle = maillon
        # Voisins d'un joueur : ses clubs ; voisins d'un club : ses joueurs
        if genre == "joueur":
            voisins = [("club", c) for c in d.CLUBS_PAR_JOUEUR.get(cle, ())]
        else:
            voisins = [("joueur", q) for q in d.JOUEURS_PAR_CLUB.get(cle, ())]
        for voisin in voisins:
            # Un maillon déjà vu garde son premier parent (le chemin le plus court)
            if voisin not in parents:
                parents[voisin] = maillon
                distances[voisin] = distances[maillon] + 1
                file.append(voisin)
    return parents, distances


def chemin_depuis(parents, arrivee):
    """Reconstitue le chemin de la racine du parcours jusqu'au maillon `arrivee` (liste de maillons dans l'ordre)."""
    chemin = []
    maillon = arrivee
    # On remonte de parent en parent jusqu'à la racine
    while maillon is not None:
        chemin.append(maillon)
        maillon = parents[maillon]
    # Le chemin a été construit à l'envers
    chemin.reverse()
    return chemin


def longueur_liaison(chemin):
    """Longueur d'une liaison : nombre de maillons du milieu (le départ et l'arrivée ne comptent pas)."""
    return len(chemin) - 2


class Duel:
    """Un duel : joueur de départ, joueur d'arrivée et une des liaisons les plus courtes possibles."""

    def __init__(self, depart, arrivee, chemin):
        """chemin : liste de maillons du départ à l'arrivée (la liaison la plus courte trouvée)."""
        self.depart = depart  # Identifiant du joueur de départ
        self.arrivee = arrivee  # Identifiant du joueur d'arrivée
        self.chemin = chemin  # Une liaison la plus courte (liste de maillons)
        self.longueur = longueur_liaison(chemin)  # Longueur de la liaison la plus courte possible


def tirer_duel(niveau="Moyen", depart=None, arrivee=None, hasard=random):
    """Prépare un duel. depart et arrivee valent None (tirés au hasard parmi les joueurs célèbres) ou un identifiant.

    Lève ValueError si aucun duel convenable n'existe (par exemple deux joueurs sans lien)."""
    reglage = NIVEAUX[niveau]
    celebres = joueurs_celebres(reglage["celebres"])
    # Les deux joueurs sont choisis : on vérifie seulement qu'ils sont reliés
    if depart is not None and arrivee is not None:
        parents, distances = explorer(depart, LONGUEUR_MAX + 1)
        cible = ("joueur", arrivee)
        if depart == arrivee or cible not in parents:
            raise ValueError("Aucune liaison trouvée entre ces deux joueurs : choisis-en d'autres.")
        return Duel(depart, arrivee, chemin_depuis(parents, cible))
    # Un joueur est choisi, l'autre est tiré : on explore depuis le joueur choisi
    fixe = depart if depart is not None else arrivee
    if fixe is not None:
        parents, distances = explorer(fixe, reglage["max"] + 1)
        candidats = _candidats(celebres, parents, distances, fixe, reglage["min"], reglage["max"])
        # Si rien dans la plage voulue, on accepte toutes les longueurs jusqu'au maximum absolu
        if not candidats:
            parents, distances = explorer(fixe, LONGUEUR_MAX + 1)
            candidats = _candidats(celebres, parents, distances, fixe, 1, LONGUEUR_MAX)
        if not candidats:
            raise ValueError("Aucun joueur célèbre n'est relié à celui-ci : choisis-en un autre.")
        autre = hasard.choice(candidats)
        chemin = chemin_depuis(parents, ("joueur", autre))
        # Le parcours part du joueur choisi : si c'est l'arrivée, on retourne le chemin
        if depart is None:
            chemin.reverse()
            return Duel(autre, fixe, chemin)
        return Duel(fixe, autre, chemin)
    # Aucun joueur choisi : on tire un départ célèbre puis une arrivée célèbre à la bonne distance
    for _ in range(ESSAIS_TIRAGE):
        premier = hasard.choice(celebres)
        parents, distances = explorer(premier, reglage["max"] + 1)
        candidats = _candidats(celebres, parents, distances, premier, reglage["min"], reglage["max"])
        if candidats:
            second = hasard.choice(candidats)
            return Duel(premier, second, chemin_depuis(parents, ("joueur", second)))
    raise ValueError("Impossible de tirer un duel dans ce niveau : base trop petite ou trop peu reliée.")


def _candidats(celebres, parents, distances, depart, longueur_min, longueur_max):
    """Joueurs célèbres atteints depuis `depart` avec une liaison de longueur comprise entre les deux bornes."""
    trouves = []
    for qid in celebres:
        maillon = ("joueur", qid)
        # Un joueur à distance 2 partage un club avec le départ (liaison de 1) ; distance 4 -> liaison de 3...
        if qid != depart and maillon in parents and longueur_min <= distances[maillon] - 1 <= longueur_max:
            trouves.append(qid)
    return trouves


class Manche:
    """Une manche : le même duel pour tous les participants, chacun construit sa liaison à son tour."""

    def __init__(self, participants, duel):
        """participants : liste de dictionnaires {"nom": ..., "couleur": ...} ; duel : le Duel à résoudre."""
        self.participants = participants  # Participants dans l'ordre de passage
        self.duel = duel  # Duel à résoudre
        # Une chaîne par participant : elle commence toujours par le joueur de départ
        self.chaines = [[("joueur", duel.depart)] for _ in participants]
        self.finies = [False] * len(participants)  # Vrai quand le participant a relié les deux joueurs
        self.abandons = [False] * len(participants)  # Vrai quand le participant a abandonné
        self.tour = 0  # Indice du participant qui joue

    def attendu(self):
        """Type de réponse attendu du participant dont c'est le tour : un club après un joueur, un joueur après un club."""
        return "club" if self.chaines[self.tour][-1][0] == "joueur" else "joueur"

    def proposer(self, genre, cle):
        """Le participant dont c'est le tour propose un maillon ; renvoie {"ok", "raison", "finie"}."""
        chaine = self.chaines[self.tour]
        dernier = chaine[-1]
        # Un maillon déjà dans la chaîne ne peut pas être réutilisé
        if (genre, cle) in chaine:
            return {"ok": False, "raison": "Ce maillon est déjà dans ta liaison.", "finie": False}
        # Club proposé : il doit faire partie des clubs du dernier joueur
        if genre == "club":
            if cle not in d.CLUBS_PAR_JOUEUR.get(dernier[1], set()):
                return {"ok": False, "raison": f"{d.JOUEURS[dernier[1]]['nom']} n'a pas joué à {d.NOMS_CLUBS[cle]}.",
                        "finie": False}
        # Joueur proposé : il doit être passé par le dernier club
        else:
            if cle not in d.JOUEURS_PAR_CLUB.get(dernier[1], set()):
                return {"ok": False, "raison": f"{d.JOUEURS[cle]['nom']} n'a pas joué à {d.NOMS_CLUBS[dernier[1]]}.",
                        "finie": False}
        # Proposition valable : on l'ajoute à la chaîne du participant
        chaine.append((genre, cle))
        arrivee = self.duel.arrivee
        # Fin de la liaison : le club ajouté contient l'arrivée (ou le joueur ajouté est l'arrivée)
        if (genre == "club" and arrivee in d.JOUEURS_PAR_CLUB.get(cle, set())) or (genre == "joueur" and cle == arrivee):
            if chaine[-1] != ("joueur", arrivee):
                chaine.append(("joueur", arrivee))
            self.finies[self.tour] = True
            return {"ok": True, "raison": "", "finie": True}
        return {"ok": True, "raison": "", "finie": False}

    def annuler(self):
        """Retire le dernier maillon de la chaîne du participant (jamais le joueur de départ, jamais si c'est fini)."""
        chaine = self.chaines[self.tour]
        if len(chaine) > 1 and not self.finies[self.tour]:
            chaine.pop()

    def abandonner(self):
        """Le participant dont c'est le tour abandonne : il n'a pas de liaison."""
        self.abandons[self.tour] = True

    def a_fini_son_tour(self):
        """Vrai quand le participant a relié les deux joueurs ou abandonné."""
        return self.finies[self.tour] or self.abandons[self.tour]

    def passer_au_suivant(self):
        """Passe au participant suivant ; renvoie False quand tout le monde est passé."""
        if self.tour + 1 >= len(self.participants):
            return False
        self.tour += 1
        return True

    def longueur(self, i):
        """Longueur de la liaison du participant i (None s'il n'a pas relié les deux joueurs)."""
        return longueur_liaison(self.chaines[i]) if self.finies[i] else None

    def classement(self):
        """Classement final : liste de (indice du participant, longueur ou None, rang), les plus courts d'abord.

        Deux participants à égalité ont le même rang ; ceux qui n'ont pas relié les deux joueurs sont derniers."""
        # Tri : longueurs croissantes, les liaisons absentes à la fin
        ordre = sorted(range(len(self.participants)),
                       key=lambda i: (self.longueur(i) is None, self.longueur(i) or 0, i))
        resultat = []
        rang = 0
        precedente = "aucune"
        for position, i in enumerate(ordre, start=1):
            longueur = self.longueur(i)
            # Le rang ne change pas tant que la longueur reste la même
            if longueur != precedente:
                rang = position
                precedente = longueur
            resultat.append((i, longueur, rang))
        return resultat

    def vainqueurs(self):
        """Indices des participants qui ont trouvé la liaison la plus courte (liste vide si personne n'a réussi)."""
        classement = self.classement()
        return [i for i, longueur, rang in classement if rang == 1 and longueur is not None]
