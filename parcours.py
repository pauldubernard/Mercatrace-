# -*- coding: utf-8 -*-
"""
Interface du jeu « Parcours mystère » (troisième jeu de Mercatrace).

Un joueur célèbre est caché. Sa carrière se dévoile club par club ; chaque mauvaise réponse (ou clic sur « Indice
suivant ») en dévoile un de plus. Moins on utilise d'indices, meilleur est le score. À plusieurs, chacun cherche le
même joueur à son tour (sans voir les réponses des autres) et le meilleur score gagne. Les règles sont dans
moteur_parcours.py ; ce fichier ne fait que l'affichage, sur la base commune base_jeu.py.
"""

# --- Importations -------------------------------------------------------------------

import tkinter as tk  # Bibliothèque graphique standard de Python
from tkinter import messagebox  # Boîte de confirmation

import donnees as d  # Base de données partagée par tous les jeux
import mercatrace as chaine  # Couleurs et boutons du premier jeu
import moteur_parcours as moteur  # Règles du jeu
from base_jeu import JeuBase  # Menu, passage et résultats communs
from moteur_parcours import Manche  # Une manche = un joueur mystère cherché par tous les participants


class Parcours(JeuBase):
    """Jeu « Parcours mystère » : trouver un joueur célèbre à partir de sa carrière dévoilée peu à peu."""

    NOM_JEU = "Parcours mystère"  # Titre du menu et du bouton de l'accueil
    DESCRIPTION = ("Un joueur célèbre est caché. Sa carrière se dévoile club par club : devine qui c'est avec le "
                   "moins d'indices possible. À plusieurs, le meilleur score gagne.")
    LIBELLE_SUIVANT = "Joueur suivant"  # Bouton des résultats qui lance une nouvelle énigme

    def __init__(self, racine, retour_accueil):
        """Prépare le jeu : base commune, puis l'écran de jeu propre au Parcours mystère."""
        super().__init__(racine, retour_accueil)
        self.manche = None  # Manche en cours (un joueur mystère)
        self.suggestions = []  # Joueurs proposés sous le champ de saisie
        self.construire_jeu()

    # --- Écran de jeu -------------------------------------------------------------

    def construire_jeu(self):
        """Écran de jeu : les indices dévoilés, la saisie du joueur, les boutons."""
        serif, sans, fond = self.f_serif, self.f_sans, chaine.FOND_MENU
        # Barre du haut : numéro de l'énigme, participant dont c'est le tour
        haut = tk.Frame(self.cadre_jeu, bg=fond)
        haut.pack(fill="x", padx=40, pady=(22, 0))
        self.t_numero = tk.Label(haut, text="", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond)
        self.t_numero.pack(side="left")
        self.pastille_tour = tk.Canvas(haut, width=26, height=26, bg=fond, highlightthickness=0)
        self.pastille_tour.pack(side="right")
        self.t_tour = tk.Label(haut, text="", font=(sans, 16, "bold"), fg=chaine.CREME, bg=fond)
        self.t_tour.pack(side="right", padx=(0, 8))
        # Titre de l'énigme
        tk.Label(self.cadre_jeu, text="Qui est ce joueur ?", font=(serif, 30 if self.compact else 36, "bold"),
                 fg=chaine.OR, bg=fond).pack(pady=(12, 6))
        # Zone des indices : le dernier dévoilé est mis en valeur
        self.zone_indices = self.zone_texte(self.cadre_jeu, 7, "#1f3d35", chaine.CREME)
        self.zone_indices.tag_configure("ancien", foreground=chaine.CREME, font=(sans, 15))
        self.zone_indices.tag_configure("nouveau", foreground=chaine.OR, font=(sans, 15, "bold"))
        self.zone_indices.pack(fill="x", padx=70)
        # Compteur d'indices
        self.t_compteur = tk.Label(self.cadre_jeu, text="", font=(sans, 12), fg=chaine.SABLE, bg=fond)
        self.t_compteur.pack(pady=(6, 4))
        # Saisie et suggestions de joueurs
        self.champ = self.champ_saisie(self.cadre_jeu)
        self.champ.config(width=34)
        self.champ.pack()
        self.liste = self.liste_suggestions(self.cadre_jeu, 5)
        self.liste.config(width=48)
        self.liste.pack(pady=(6, 4))
        self.t_message = tk.Label(self.cadre_jeu, text="", font=(sans, 12), fg=chaine.SABLE, bg=fond, wraplength=800)
        self.t_message.pack(pady=(0, 6))
        # Boutons : saisie (Valider, Indice suivant, Abandonner) et fin de tour (Continuer)
        self.cadre_boutons = tk.Frame(self.cadre_jeu, bg=fond)
        self.cadre_boutons.pack(pady=(0, 16))
        self.b_valider = self.bouton(self.cadre_boutons, "Valider", self.valider, 160)
        self.b_indice = self.bouton(self.cadre_boutons, "Indice suivant", self.indice_suivant, 220, principal=False)
        self.b_abandon = self.bouton(self.cadre_boutons, "Abandonner", self.abandonner, 160, principal=False)
        self.b_continuer = self.bouton(self.cadre_boutons, "Continuer", self.fin_tour, 200)
        # Frappe, Entrée et flèche du bas, comme dans les autres jeux
        self.champ.bind("<KeyRelease>", self.frappe)
        self.champ.bind("<Return>", self.entree)
        self.champ.bind("<Down>", self.fleche_bas)

    # --- Lancement et déroulement ---------------------------------------------------

    def lancer(self):
        """Bouton « Lancer la partie » : vérifie les réglages, puis lance la première énigme."""
        participants = self.lire_participants()
        if participants is None:
            return
        self.participants = participants
        self.points = [0] * len(participants)
        self.numero = 0
        self.nouvelle_enigme()

    def manche_suivante(self):
        """Bouton « Joueur suivant » : nouvelle énigme avec les mêmes participants."""
        self.nouvelle_enigme()

    def nouvelle_enigme(self):
        """Tire un joueur mystère, crée la manche et lance le premier participant."""
        try:
            mystere = moteur.tirer_joueur(self.niveau)
        except ValueError as erreur:
            # Pas de joueur possible : retour au menu avec le message
            self.afficher_ecran(self.menu)
            self.label_erreur.config(text=str(erreur))
            return
        self.manche = Manche(self.participants, mystere, self.niveau)
        self.numero += 1
        self.demarrer_tour()

    def demarrer_tour(self):
        """Début du tour d'un participant : écran de passage s'ils sont plusieurs, sinon écran de jeu direct."""
        if len(self.participants) > 1:
            self.afficher_passage(self.participants[self.manche.tour],
                                  f"Énigme {self.numero} : un joueur mystère à trouver")
        else:
            self.afficher_jeu()

    def afficher_jeu(self):
        """Affiche l'écran de jeu pour le participant dont c'est le tour."""
        participant = self.participants[self.manche.tour]
        # En-tête : numéro de l'énigme, nom et couleur du participant
        self.t_numero.config(text=f"Énigme {self.numero}")
        self.t_tour.config(text=participant["nom"])
        self.pastille_tour.delete("all")
        self.pastille_tour.create_oval(2, 2, 24, 24, fill=participant["couleur"], outline="")
        self.t_message.config(text="")
        # Boutons de saisie visibles, bouton « Continuer » caché
        self.b_continuer.pack_forget()
        for b in (self.b_valider, self.b_indice, self.b_abandon):
            b.pack(side="left", padx=6)
        self.champ.config(state="normal")
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.suggestions = []
        self.afficher_indices()
        self.afficher_ecran(self.cadre_jeu)
        self.champ.focus_set()

    def afficher_indices(self):
        """Écrit les indices dévoilés (le dernier en couleur) et met à jour le compteur."""
        visibles = self.manche.indices_visibles()
        morceaux = []
        for k, indice in enumerate(visibles, start=1):
            # Le dernier indice dévoilé est mis en valeur
            style = "nouveau" if k == len(visibles) else "ancien"
            morceaux.append((f"{k}. {indice}\n", style))
        self.ecrire(self.zone_indices, morceaux)
        self.t_compteur.config(text=f"Indice {len(visibles)} sur {len(self.manche.indices)}")

    def frappe(self, evenement):
        """À chaque touche : propose des joueurs correspondant à ce qui est tapé."""
        if evenement.keysym in ("Up", "Down", "Return") or self.manche.a_fini_son_tour():
            return
        self.suggestions = d.suggestions_joueurs(self.champ.get())
        self.liste.delete(0, "end")
        for qid in self.suggestions:
            self.liste.insert("end", d.resume_joueur(qid))

    def entree(self, evenement):
        """Entrée dans le champ : sélectionne la première suggestion, sans valider."""
        if self.suggestions:
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)
            self.t_message.config(text="Proposition sélectionnée : clique sur Valider pour confirmer.")

    def fleche_bas(self, evenement):
        """Flèche du bas dans le champ : passe dans la liste de suggestions."""
        if self.suggestions:
            self.liste.focus_set()
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)

    def valider(self):
        """Bouton Valider : le participant propose le joueur sélectionné."""
        manche = self.manche
        if manche.a_fini_son_tour():
            return
        selection = self.liste.curselection()
        if not selection:
            self.t_message.config(text="Choisis une proposition dans la liste, puis clique sur Valider.")
            return
        qid = self.suggestions[selection[0]]
        resultat = manche.proposer(qid)
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.suggestions = []
        self.afficher_indices()
        if resultat["gagne"]:
            self.fin_visuelle(f"Bravo, trouvé avec {manche.score(manche.tour)} indice"
                              f"{'s' if manche.score(manche.tour) > 1 else ''} !")
        elif resultat["perdu"]:
            self.fin_visuelle(f"Ce n'est pas {d.JOUEURS[qid]['nom']}, et il n'y a plus d'indice : raté.")
        else:
            self.t_message.config(text=f"Ce n'est pas {d.JOUEURS[qid]['nom']} : un nouvel indice est dévoilé.")

    def indice_suivant(self):
        """Bouton « Indice suivant » : dévoile un indice de plus (il compte dans le score)."""
        if self.manche.a_fini_son_tour():
            return
        if self.manche.indice_suivant():
            self.t_message.config(text="Nouvel indice dévoilé.")
            self.afficher_indices()
        else:
            self.t_message.config(text="Tous les indices sont déjà visibles.")

    def abandonner(self):
        """Bouton Abandonner : le participant renonce à cette énigme après confirmation."""
        if messagebox.askyesno("Abandonner", "Abandonner cette énigme ? Tu n'auras pas de score."):
            self.manche.abandonner()
            self.fin_tour()

    def fin_visuelle(self, message):
        """Fin du tour d'un participant (trouvé ou raté) : message, saisie bloquée, bouton « Continuer »."""
        self.t_message.config(text=message + " Les autres ne verront ton résultat qu'à la fin.")
        self.champ.config(state="disabled")
        for b in (self.b_valider, self.b_indice, self.b_abandon):
            b.pack_forget()
        self.b_continuer.pack()

    def fin_tour(self):
        """Fin du tour du participant : au suivant, ou aux résultats quand tout le monde a joué."""
        if self.manche.passer_au_suivant():
            self.demarrer_tour()
        else:
            self.afficher_resultats()

    # --- Résultats ------------------------------------------------------------------

    def afficher_resultats(self):
        """Calcule le classement, attribue les points et révèle le joueur mystère."""
        manche = self.manche
        gagnants = manche.vainqueurs()
        # Un point pour chaque participant qui a trouvé avec le moins d'indices
        for i in gagnants:
            self.points[i] += 1
        self.t_vainqueur.config(text=self.titre_vainqueurs(gagnants))
        # Révélation du joueur mystère et de toute sa carrière
        morceaux = [(f"Énigme {self.numero} : c'était {d.JOUEURS[manche.mystere]['nom']}\n", "rang")]
        morceaux += [(f"    {indice}\n", "normal") for indice in manche.indices]
        morceaux.append(("\n", "normal"))
        # Une ligne par participant : rang, nom, nombre d'indices
        for i, score, rang in manche.classement():
            if score is None:
                morceaux.append((f"{rang}. {self.participants[i]['nom']} : pas trouvé\n", "rang"))
            else:
                morceaux.append((f"{rang}. {self.participants[i]['nom']} : {score} indice{'s' if score > 1 else ''}\n", "rang"))
        morceaux.append(("\n" + self.ligne_points(), "rang"))
        self.ecrire(self.zone_resultats, morceaux)
        self.afficher_ecran(self.cadre_resultats)
