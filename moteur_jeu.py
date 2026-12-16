# -*- coding: utf-8 -*-
"""
Moteur du jeu Mercatrace : les RÈGLES, sans aucun affichage.

Séparer les règles de l'interface permet de les tester seules et de les expliquer
indépendamment du dessin des fenêtres.

Règles :
  - Au tour 1, le jeu tire au sort "un joueur" ou "un club" et le Joueur 1 saisit le nom de son
    choix : c'est le premier maillon de la chaîne ("chenille"), sans vérification.
  - Après un joueur, le participant doit citer un club où ce joueur a joué.
  - Après un club, le participant doit citer un joueur qui a joué dans ce club.
  - Un joueur déjà présent dans la chaîne ne peut pas être cité de nouveau.
  - Un joueur doit mener à un club DIFFÉRENT de celui d'où on vient (PSG, puis Messi, puis pas PSG) ; on peut
    en revanche retrouver ce club plus tard dans la chaîne.
  - Impasse : si le joueur cité n'a joué que dans le club d'où on vient, un message l'annonce et la chaîne
    revient à ce club : le participant suivant cite un autre joueur de ce club (personne n'est sauté).
  - Une mauvaise réponse élimine uniquement son auteur ; la chaîne reste sur le dernier
    maillon valide et c'est au participant suivant de jouer.
  - Le dernier participant encore en jeu gagne.
  - Mode solo (1 participant) : une erreur met fin à la partie par un "Game Over" (pas de vainqueur).
  - "Réessayer" : juste après une mauvaise réponse, on peut annuler l'erreur (sans limite) :
    le participant n'est plus éliminé et rejoue sur la même question.
"""

import random  # Tirage du type de départ (joueur ou club)

import donnees as d  # Données : joueurs, clubs et index de recherche


class Partie:
    """Représente une partie en cours."""

    def __init__(self, participants):
        """Crée une partie ; participants = liste de dictionnaires {"nom": ..., "couleur": ...}."""
        self.participants = participants  # Liste des participants (ordre de jeu)
        self.elimines = set()  # Indices des participants éliminés
        self.chaine = []  # Maillons de la chaîne, dans l'ordre (vide au tout début)
        self.type_depart = "joueur"  # Type demandé au Joueur 1 au tour 1 : "joueur" ou "club"
        self.tour = 0  # Indice du participant dont c'est le tour
        self.vainqueur = None  # Indice du vainqueur (None tant que la partie continue)
        self.terminee = False  # Vrai quand il ne reste qu'un participant
        self.derniere_erreur = None  # Indice du participant éliminé par la dernière erreur (pour "Réessayer")
        self.retour = None  # Après une impasse : maillon du club auquel on revient (sinon None)

    def demarrer(self):
        """Prépare le tour 1 : le jeu tire au hasard le type demandé au Joueur 1."""
        # La chaîne est vide : c'est le Joueur 1 qui posera le premier maillon
        self.chaine = []
        # Le jeu demande au hasard "un joueur" ou "un club"
        self.type_depart = random.choice(["joueur", "club"])
        # Le premier participant commence
        self.tour = 0

    def _maillon(self, genre, cle, auteur, origine=None):
        """Construit un maillon de la chaîne ; origine = clé du club d'où vient un joueur (None sinon)."""
        # Nom affiché : nom du joueur ou nom du club
        nom = d.JOUEURS[cle]["nom"] if genre == "joueur" else d.NOMS_CLUBS[cle]
        # Un maillon est un dictionnaire
        return {"genre": genre, "cle": cle, "nom": nom, "auteur": auteur, "origine": origine}

    def reference(self):
        """Maillon auquel la prochaine réponse doit se rattacher : le club de retour après une impasse,
        sinon le dernier maillon de la chaîne."""
        return self.retour if self.retour is not None else self.chaine[-1]

    def solo(self):
        """Vrai si la partie n'a qu'un seul participant (mode solo)."""
        return len(self.participants) == 1

    def attendu(self):
        """Type de réponse attendu : au tour 1 le type tiré, ensuite "club" après un joueur, "joueur" après un club."""
        # Tour 1 : chaîne vide, on demande le type tiré au sort
        if not self.chaine:
            return self.type_depart
        return "club" if self.reference()["genre"] == "joueur" else "joueur"

    def question(self):
        """Texte de la question posée au participant."""
        # Tour 1 : question d'ouverture selon le type tiré au sort
        if not self.chaine:
            if self.type_depart == "joueur":
                return "Pour lancer la chaîne, cite un joueur de ton choix"
            return "Pour lancer la chaîne, cite un club de ton choix"
        # Maillon de référence (le dernier, ou le club de retour après une impasse)
        dernier = self.reference()
        # Question qui rappelle le nom de référence
        if dernier["genre"] == "joueur":
            return f"Dans quel club {dernier['nom']} a-t-il joué ?"
        return f"Quel joueur est passé par {dernier['nom']} ?"

    def consigne(self):
        """Consigne sous forme de morceaux (texte, en gras ?), pour que l'interface mette certains mots en gras."""
        # Nom du participant dont c'est le tour
        nom = self.participants[self.tour]["nom"]
        # Tour 1 : le participant choisit librement le type tiré au sort
        if not self.chaine:
            return [(nom, True), (", cite un ", False), (self.type_depart, True), (" de ton choix.", False)]
        dernier = self.reference()
        # Après un joueur : on demande un club (autre que celui d'où il vient) ; après un club : un joueur
        if dernier["genre"] == "joueur":
            morceaux = [(nom, True), (", cite un ", False), ("club", True), (" où ", False), (dernier["nom"], True),
                        (" a joué", False)]
            if dernier.get("origine"):
                morceaux += [(" (pas ", False), (d.NOMS_CLUBS[dernier["origine"]], True), (")", False)]
            return morceaux + [(".", False)]
        return [(nom, True), (", cite un ", False), ("joueur", True), (" ayant joué à ", False),
                (dernier["nom"], True), (".", False)]

    def cible(self):
        """Renvoie (étiquette, nom) du carton « à relier » affiché au-dessus de la consigne."""
        # Tour 1 : rien à relier, on indique seulement ce qui est demandé
        if not self.chaine:
            return ("POUR COMMENCER", "Un joueur" if self.type_depart == "joueur" else "Un club")
        dernier = self.reference()
        etiquette = "JOUEUR À RELIER" if dernier["genre"] == "joueur" else "CLUB À RELIER"
        return (etiquette, dernier["nom"])

    def numero_tour(self):
        """Numéro du tour affiché : 1 + nombre de maillons déjà dans la chaîne."""
        return len(self.chaine) + 1

    def score(self):
        """Nombre de bonnes réponses à la suite (le premier maillon, libre, ne compte pas)."""
        return max(0, len(self.chaine) - 1)

    def vivants(self):
        """Indices des participants encore en jeu."""
        return [i for i in range(len(self.participants)) if i not in self.elimines]

    def _suivant(self, depuis):
        """Indice du prochain participant encore en jeu après 'depuis'."""
        # On part de 'depuis' et on avance en boucle jusqu'à trouver un participant en jeu
        i = depuis
        while True:
            i = (i + 1) % len(self.participants)
            if i not in self.elimines:
                return i

    def _joueurs_cites(self):
        """Ensemble des identifiants de joueurs déjà présents dans la chaîne."""
        return {m["cle"] for m in self.chaine if m["genre"] == "joueur"}

    def verifier(self, genre, cle):
        """Vérifie une réponse ; renvoie (vrai/faux, message d'explication)."""
        # Tour 1 : le choix du Joueur 1 est libre, il n'y a rien à vérifier
        if not self.chaine:
            return True, ""
        # Maillon de référence : le dernier, ou le club de retour après une impasse
        ref = self.reference()
        if genre == "club":
            # Un club est valide si le joueur de référence y a joué
            nom_club = d.NOMS_CLUBS[cle]
            if cle not in d.CLUBS_PAR_JOUEUR.get(ref["cle"], set()):
                return False, f"{ref['nom']} n'a pas joué à {nom_club}"
            # Mais pas le club d'où l'on vient : PSG, puis Messi, puis pas PSG
            if cle == ref.get("origine"):
                return False, f"{nom_club} est le club d'où vient {ref['nom']} : on ne peut pas y revenir directement"
            return True, ""
        # Réponse de type joueur : nom de la personne proposée
        nom_joueur = d.JOUEURS[cle]["nom"]
        # Un joueur déjà présent dans la chaîne est interdit
        if cle in self._joueurs_cites():
            return False, f"{nom_joueur} est déjà dans la chaîne"
        # Le joueur doit avoir joué dans le club de référence
        if cle in d.JOUEURS_PAR_CLUB.get(ref["cle"], set()):
            return True, ""
        return False, f"{nom_joueur} n'a pas joué à {ref['nom']}"

    def proposer(self, genre, cle):
        """Enregistre la réponse du participant dont c'est le tour ; renvoie un résumé."""
        # Participant qui répond
        auteur = self.tour
        # Vérification de la réponse
        # Maillon de référence avant la réponse (None au tour 1)
        ref = self.reference() if self.chaine else None
        ok, raison = self.verifier(genre, cle)
        if ok:
            # Bonne réponse : plus rien à annuler, puis le maillon est ajouté à la chaîne
            self.derniere_erreur = None
            # Un joueur cité à partir d'un club garde en mémoire ce club d'origine
            origine = ref["cle"] if (genre == "joueur" and ref is not None and ref["genre"] == "club") else None
            self.chaine.append(self._maillon(genre, cle, auteur, origine))
            # La réponse règle l'éventuel retour en arrière précédent
            self.retour = None
            impasse = ""
            # Impasse : le joueur cité n'a joué que dans le club d'où l'on vient -> retour à ce club
            if genre == "joueur" and origine is not None and not (d.CLUBS_PAR_JOUEUR.get(cle, set()) - {origine}):
                self.retour = ref
                impasse = (f"{d.JOUEURS[cle]['nom']} n'a joué que dans {ref['nom']} : "
                           f"on revient à {ref['nom']}, cite un autre joueur de ce club.")
            # C'est au participant suivant de jouer
            self.tour = self._suivant(auteur)
            return {"ok": True, "raison": "", "elimine": None, "impasse": impasse}
        # Mauvaise réponse : seul l'auteur est éliminé (on mémorise lequel, pour pouvoir réessayer)
        self.elimines.add(auteur)
        self.derniere_erreur = auteur
        vivants = self.vivants()
        # Mode solo : la partie se termine par un Game Over (pas de vainqueur)
        if self.solo():
            self.vainqueur = None
            self.terminee = True
        # S'il ne reste qu'un participant, il gagne
        elif len(vivants) == 1:
            self.vainqueur = vivants[0]
            self.terminee = True
        else:
            # Sinon le jeu continue avec le participant suivant, sur le même maillon
            self.tour = self._suivant(auteur)
        return {"ok": False, "raison": raison, "elimine": auteur, "impasse": ""}

    def annuler_erreur(self):
        """Annule la dernière mauvaise réponse : le participant n'est plus éliminé et rejoue."""
        # Aucune erreur à annuler
        if self.derniere_erreur is None:
            return False
        auteur = self.derniere_erreur
        # Le participant revient dans la partie
        self.elimines.discard(auteur)
        # Si l'erreur avait mis fin à la partie, la partie reprend
        self.vainqueur = None
        self.terminee = False
        # C'est de nouveau à lui de jouer, sur la même question (la chaîne n'a pas changé)
        self.tour = auteur
        self.derniere_erreur = None
        return True
