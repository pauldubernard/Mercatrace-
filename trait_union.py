# -*- coding: utf-8 -*-
"""
Interface du jeu « Trait d'union » (quatrième jeu de Mercatrace).

Chaque manche, un participant fixe de 2 à 4 clubs (il les choisit lui-même ou les fait tirer au hasard). Ensuite TOUS
les participants répondent à tour de rôle : il faut citer un joueur passé par TOUS ces clubs. Le choisisseur répond en
dernier, puis le rôle passe au suivant. Bonne réponse : autant de points que de clubs ; mauvaise réponse ou « Passer » :
-1 point. La partie dure jusqu'à ce qu'on clique sur « Terminer la partie » : le classement s'affiche alors.
Les règles sont dans moteur_trait_union.py ; ce fichier ne fait que l'affichage, sur la base commune base_jeu.py.
"""

# --- Importations -------------------------------------------------------------------

import tkinter as tk  # Bibliothèque graphique standard de Python
from tkinter import messagebox  # Boîtes de confirmation

import donnees as d  # Base de données partagée par tous les jeux
import mercatrace as chaine  # Couleurs et boutons du premier jeu
import moteur_trait_union as moteur  # Règles du jeu
from base_jeu import JeuBase  # Menu, passage et résultats communs
from moteur_trait_union import Manche  # Une manche = des clubs, une réponse par participant

NOM_JEU = "Trait d'union"  # Nom du jeu (titre du menu et du bouton de l'accueil)


def texte_clubs(noms):
    """Assemble les noms de clubs en une phrase : « A, B et C »."""
    if len(noms) <= 1:
        return "".join(noms)
    return ", ".join(noms[:-1]) + " et " + noms[-1]


class TraitUnion(JeuBase):
    """Jeu « Trait d'union » : trouver un joueur passé par tous les clubs de la manche."""

    NOM_JEU = NOM_JEU  # Titre du menu
    DESCRIPTION = ("À chaque manche, un participant fixe 2 à 4 clubs (choisis par lui ou tirés au hasard). Chacun son tour, "
                   "cite un joueur passé par TOUS ces clubs. Bonne réponse : un point par club ; erreur ou passer : -1.")
    LIBELLE_SUIVANT = "Manche suivante"  # Bouton des résultats qui lance la manche suivante
    AVEC_NIVEAU = False  # Pas de niveau : les clubs sont choisis ou tirés dans toute la base
    TEXTE_PARTICIPANTS = "Un nom pour chacun. Chacun fixe les clubs à son tour."  # Sous-titre de la carte du menu

    def __init__(self, racine, retour_accueil):
        """Prépare le jeu : base commune, puis l'écran de choix des clubs et l'écran de réponse."""
        super().__init__(racine, retour_accueil)
        self.manche = None  # Manche en cours
        self.phase = "choix"  # "choix" (le choisisseur fixe les clubs) ou "reponse" (les participants répondent)
        self.final = False  # Vrai quand le classement final est affiché
        self.utilises = set()  # Joueurs déjà cités dans la partie (interdits ensuite)
        self.nb_clubs = moteur.NB_CLUBS_MIN  # Nombre de clubs voulu par le choisisseur
        self.cles_choisies = []  # Clubs déjà choisis à la main pendant le choix
        self.sugg_clubs = []  # Clubs proposés sous le champ de saisie (écran de choix)
        self.suggestions = []  # Joueurs proposés sous le champ de saisie (écran de réponse)
        # Écran de choix des clubs : ajouté à la liste des écrans pour que masquer() le cache aussi
        self.cadre_choix = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.ecrans.append(self.cadre_choix)
        self.construire_choix()
        self.construire_jeu()
        # Bouton « Terminer la partie » sur l'écran des résultats d'une manche (à côté des boutons de la base)
        self.b_terminer = self.bouton(self.bas_resultats, "Terminer la partie", self.terminer_partie, 210,
                                      principal=False)
        self.b_terminer.pack(side="left", padx=6)

    # --- Écran de choix des clubs ----------------------------------------------------

    def construire_choix(self):
        """Écran de choix : nombre de clubs, puis « Choisir moi-même » ou « Tirer au hasard »."""
        serif, sans, fond = self.f_serif, self.f_sans, chaine.FOND_MENU
        # Barre du haut : numéro de la manche et choisisseur
        haut = tk.Frame(self.cadre_choix, bg=fond)
        haut.pack(fill="x", padx=40, pady=(22, 0))
        self.c_numero = tk.Label(haut, text="", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond)
        self.c_numero.pack(side="left")
        self.c_pastille = tk.Canvas(haut, width=26, height=26, bg=fond, highlightthickness=0)
        self.c_pastille.pack(side="right")
        self.c_nom = tk.Label(haut, text="", font=(sans, 16, "bold"), fg=chaine.CREME, bg=fond)
        self.c_nom.pack(side="right", padx=(0, 8))
        # Titre et explication
        tk.Label(self.cadre_choix, text="Choisis les clubs", font=(serif, 30 if self.compact else 36, "bold"),
                 fg=chaine.OR, bg=fond).pack(pady=(12, 2))
        tk.Label(self.cadre_choix, text="Les autres devront trouver un joueur passé par tous ces clubs.",
                 font=(sans, 13), fg=chaine.CREME, bg=fond).pack(pady=(0, 8))
        # Bas de l'écran empilé en premier pour rester visible : message d'erreur, bouton « Terminer la partie »
        bas = tk.Frame(self.cadre_choix, bg=fond)
        bas.pack(side="bottom", pady=(0, 16))
        self.c_message = tk.Label(bas, text="", font=(sans, 12), fg="#ff9b85", bg=fond, wraplength=800)
        self.c_message.pack(pady=(0, 6))
        self.bouton(bas, "Terminer la partie", self.terminer_partie, 210, 40, principal=False).pack()
        # Nombre de clubs (2, 3 ou 4) : rangée de boutons à choix unique
        centre = tk.Frame(self.cadre_choix, bg=fond)
        centre.pack()
        valeurs = [str(n) for n in range(moteur.NB_CLUBS_MIN, moteur.NB_CLUBS_MAX + 1)]
        self.pilules_nb = self.rangee_choix(centre, "Combien de clubs ?", valeurs, str(self.nb_clubs), self.changer_nb)
        # Choix du mode : deux gros boutons
        self.cadre_mode = tk.Frame(self.cadre_choix, bg=fond)
        self.cadre_mode.pack(pady=(10, 0))
        self.bouton(self.cadre_mode, "Choisir moi-même", self.ouvrir_panneau, 270, 56).pack(side="left", padx=8)
        self.bouton(self.cadre_mode, "Tirer au hasard", self.tirer_au_hasard, 270, 56).pack(side="left", padx=8)
        # Panneau de choix à la main (caché tant qu'on n'a pas cliqué sur « Choisir moi-même »)
        self.panneau = tk.Frame(self.cadre_choix, bg=fond)
        self.c_progression = tk.Label(self.panneau, text="", font=(sans, 14, "bold"), fg=chaine.SABLE, bg=fond)
        self.c_progression.pack()
        self.c_choisis = tk.Label(self.panneau, text="", font=(sans, 15, "bold"), fg=chaine.OR, bg=fond, wraplength=800)
        self.c_choisis.pack(pady=(2, 6))
        self.champ_club = self.champ_saisie(self.panneau)
        self.champ_club.config(width=34)
        self.champ_club.pack()
        self.liste_club = self.liste_suggestions(self.panneau, 5)
        self.liste_club.config(width=48)
        self.liste_club.pack(pady=(6, 6))
        boutons = tk.Frame(self.panneau, bg=fond)
        boutons.pack()
        self.bouton(boutons, "Ajouter ce club", self.ajouter_club, 200).pack(side="left", padx=5)
        self.bouton(boutons, "Effacer le dernier", self.effacer_dernier, 200, principal=False).pack(side="left", padx=5)
        self.bouton(boutons, "Retour", self.fermer_panneau, 120, principal=False).pack(side="left", padx=5)
        # Frappe, Entrée et flèche du bas, comme dans les autres jeux
        self.champ_club.bind("<KeyRelease>", self.frappe_club)
        self.champ_club.bind("<Return>", self.entree_club)
        self.champ_club.bind("<Down>", self.fleche_bas_club)

    def afficher_choix(self):
        """Affiche l'écran de choix pour le choisisseur de la manche."""
        participant = self.participants[self.manche_choisisseur()]
        # En-tête : numéro de la manche, nom et couleur du choisisseur
        self.c_numero.config(text=f"Manche {self.numero}")
        self.c_nom.config(text=f"{participant['nom']} fixe les clubs")
        self.c_pastille.delete("all")
        self.c_pastille.create_oval(2, 2, 24, 24, fill=participant["couleur"], outline="")
        # On repart de zéro : aucun club choisi, panneau fermé, boutons de mode visibles
        self.c_message.config(text="")
        self.cles_choisies = []
        self.fermer_panneau()
        self.afficher_ecran(self.cadre_choix)

    def manche_choisisseur(self):
        """Indice du participant qui fixe les clubs de la manche en cours (chacun son tour)."""
        return (self.numero - 1) % len(self.participants)

    def changer_nb(self, valeur):
        """Clic sur 2, 3 ou 4 : mémorise le nombre de clubs et recommence le choix à la main."""
        self.nb_clubs = int(valeur)
        self.cles_choisies = []
        self.c_message.config(text="")
        self.maj_panneau()

    def ouvrir_panneau(self):
        """Bouton « Choisir moi-même » : cache les deux gros boutons et montre la saisie des clubs."""
        self.cadre_mode.pack_forget()
        self.panneau.pack(pady=(10, 0))
        self.cles_choisies = []
        self.c_message.config(text="")
        self.maj_panneau()
        self.champ_club.focus_set()

    def fermer_panneau(self):
        """Bouton « Retour » : cache la saisie des clubs et remet les deux gros boutons."""
        self.panneau.pack_forget()
        self.cadre_mode.pack(pady=(10, 0))
        self.cles_choisies = []
        self.c_message.config(text="")

    def maj_panneau(self):
        """Met à jour « Club 2 sur 3 » et la liste des clubs déjà choisis ; vide la saisie."""
        deja = len(self.cles_choisies)
        self.c_progression.config(text=f"Club {min(deja + 1, self.nb_clubs)} sur {self.nb_clubs}")
        self.c_choisis.config(text=" • ".join(d.NOMS_CLUBS[cle] for cle in self.cles_choisies))
        self.champ_club.delete(0, "end")
        self.liste_club.delete(0, "end")
        self.sugg_clubs = []

    def frappe_club(self, evenement):
        """À chaque touche : propose des clubs correspondant à ce qui est tapé."""
        if evenement.keysym in ("Up", "Down", "Return"):
            return
        self.sugg_clubs = d.suggestions_clubs(self.champ_club.get())
        self.liste_club.delete(0, "end")
        for cle in self.sugg_clubs:
            self.liste_club.insert("end", d.NOMS_CLUBS[cle])

    def entree_club(self, evenement):
        """Entrée dans le champ : sélectionne le premier club proposé, sans valider."""
        if self.sugg_clubs:
            self.liste_club.selection_clear(0, "end")
            self.liste_club.selection_set(0)
            self.c_message.config(text="Club sélectionné : clique sur « Ajouter ce club » pour confirmer.", fg=chaine.SABLE)

    def fleche_bas_club(self, evenement):
        """Flèche du bas dans le champ : passe dans la liste de suggestions."""
        if self.sugg_clubs:
            self.liste_club.focus_set()
            self.liste_club.selection_clear(0, "end")
            self.liste_club.selection_set(0)

    def ajouter_club(self):
        """Bouton « Ajouter ce club » : ajoute le club sélectionné, SAUF si plus aucun joueur ne correspondrait."""
        selection = self.liste_club.curselection()
        if not selection:
            self.c_message.config(text="Choisis un club dans la liste, puis clique sur « Ajouter ce club ».", fg="#ff9b85")
            return
        cle = self.sugg_clubs[selection[0]]
        # Un même club ne peut pas être choisi deux fois
        if cle in self.cles_choisies:
            self.c_message.config(text=f"{d.NOMS_CLUBS[cle]} est déjà choisi.", fg="#ff9b85")
            return
        # Combinaison refusée s'il n'existe aucun joueur (encore disponible) passé par tous ces clubs
        nouveaux = self.cles_choisies + [cle]
        if not (moteur.joueurs_valides(nouveaux) - self.utilises):
            if len(nouveaux) == 1:
                texte = f"Aucun joueur disponible n'est passé par {d.NOMS_CLUBS[cle]} : choisis un autre club."
            else:
                texte = (f"Combinaison refusée : aucun joueur disponible n'est passé par "
                         f"{texte_clubs([d.NOMS_CLUBS[c] for c in nouveaux])}. Choisis un autre club.")
            self.c_message.config(text=texte, fg="#ff9b85")
            return
        # Club accepté
        self.cles_choisies.append(cle)
        self.c_message.config(text="")
        # Tous les clubs sont choisis : les réponses peuvent commencer
        if len(self.cles_choisies) == self.nb_clubs:
            self.demarrer_reponses(list(self.cles_choisies))
        else:
            self.maj_panneau()

    def effacer_dernier(self):
        """Bouton « Effacer le dernier » : retire le dernier club choisi."""
        if self.cles_choisies:
            self.cles_choisies.pop()
        self.c_message.config(text="")
        self.maj_panneau()

    def tirer_au_hasard(self):
        """Bouton « Tirer au hasard » : le jeu tire des clubs (au moins un joueur valide garanti)."""
        try:
            cles = moteur.tirer_clubs(self.nb_clubs, self.utilises)
        except ValueError as erreur:
            # Tirage impossible : message, le choisisseur peut essayer à la main
            self.c_message.config(text=str(erreur), fg="#ff9b85")
            return
        self.demarrer_reponses(cles)

    # --- Écran de réponse ----------------------------------------------------------------

    def construire_jeu(self):
        """Écran de réponse : les clubs de la manche, la saisie d'un joueur, les boutons."""
        serif, sans, fond = self.f_serif, self.f_sans, chaine.FOND_MENU
        # Barre du haut : numéro de la manche, participant dont c'est le tour
        haut = tk.Frame(self.cadre_jeu, bg=fond)
        haut.pack(fill="x", padx=40, pady=(22, 0))
        self.t_numero = tk.Label(haut, text="", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond)
        self.t_numero.pack(side="left")
        self.pastille_tour = tk.Canvas(haut, width=26, height=26, bg=fond, highlightthickness=0)
        self.pastille_tour.pack(side="right")
        self.t_tour = tk.Label(haut, text="", font=(sans, 16, "bold"), fg=chaine.CREME, bg=fond)
        self.t_tour.pack(side="right", padx=(0, 8))
        # Question : le cœur du jeu
        tk.Label(self.cadre_jeu, text="Quel joueur est passé par tous ces clubs ?",
                 font=(serif, 24 if self.compact else 28, "bold"), fg=chaine.OR, bg=fond).pack(pady=(12, 6))
        # Carte sombre avec les clubs
        self.zone_clubs = tk.Label(self.cadre_jeu, text="", font=(sans, 20, "bold"), fg=chaine.CREME, bg="#1f3d35",
                                   wraplength=820, justify="center", padx=20, pady=14)
        self.zone_clubs.pack(fill="x", padx=70)
        # Rappel des points et joueurs déjà cités
        self.t_regle = tk.Label(self.cadre_jeu, text="", font=(sans, 12), fg=chaine.SABLE, bg=fond)
        self.t_regle.pack(pady=(6, 0))
        self.t_cites = tk.Label(self.cadre_jeu, text="", font=(sans, 12, "italic"), fg=chaine.SABLE, bg=fond, wraplength=820)
        self.t_cites.pack(pady=(0, 4))
        # Saisie et suggestions de joueurs
        self.champ = self.champ_saisie(self.cadre_jeu)
        self.champ.config(width=34)
        self.champ.pack()
        self.liste = self.liste_suggestions(self.cadre_jeu, 5)
        self.liste.config(width=48)
        self.liste.pack(pady=(6, 4))
        self.t_message = tk.Label(self.cadre_jeu, text="", font=(sans, 12), fg=chaine.SABLE, bg=fond, wraplength=800)
        self.t_message.pack(pady=(0, 4))
        # Points de tous les participants
        self.t_points = tk.Label(self.cadre_jeu, text="", font=(sans, 12, "bold"), fg=chaine.CREME, bg=fond)
        self.t_points.pack(pady=(0, 6))
        # Boutons : saisie (Valider, Passer, Terminer) et fin de tour (Continuer)
        self.cadre_boutons = tk.Frame(self.cadre_jeu, bg=fond)
        self.cadre_boutons.pack(pady=(0, 16))
        self.b_valider = self.bouton(self.cadre_boutons, "Valider", self.valider, 160)
        self.b_passer = self.bouton(self.cadre_boutons, "Passer (-1)", self.passer, 190, principal=False)
        self.b_fin = self.bouton(self.cadre_boutons, "Terminer la partie", self.terminer_partie, 210, principal=False)
        self.b_continuer = self.bouton(self.cadre_boutons, "Continuer", self.fin_tour, 200)
        # Frappe, Entrée et flèche du bas, comme dans les autres jeux
        self.champ.bind("<KeyRelease>", self.frappe)
        self.champ.bind("<Return>", self.entree)
        self.champ.bind("<Down>", self.fleche_bas)

    # --- Lancement et déroulement ---------------------------------------------------

    def lancer(self):
        """Bouton « Lancer la partie » : vérifie les réglages, remet tout à zéro, lance la première manche."""
        participants = self.lire_participants()
        if participants is None:
            return
        self.participants = participants
        self.points = [0] * len(participants)
        self.numero = 0
        self.utilises = set()
        self.final = False
        # Les boutons des résultats retrouvent leur rôle normal (ils changent à la fin de la partie)
        self.b_suivant.itemconfigure("texte", text=self.LIBELLE_SUIVANT)
        self.b_terminer.config(state="normal")
        self.nouvelle_manche()

    def manche_suivante(self):
        """Bouton des résultats : manche suivante, ou nouvelle partie si le classement final est affiché."""
        if self.final:
            self.lancer()
        else:
            self.nouvelle_manche()

    def nouvelle_manche(self):
        """Démarre une manche : le choisisseur fixe d'abord les clubs."""
        self.numero += 1
        self.phase = "choix"
        choisisseur = self.participants[self.manche_choisisseur()]
        # À plusieurs : écran de passage (on tend l'appareil au choisisseur) ; seul : direct
        if len(self.participants) > 1:
            self.afficher_passage(choisisseur, f"Manche {self.numero} : tu fixes les clubs")
        else:
            self.afficher_jeu()

    def afficher_jeu(self):
        """Appelé par « Je suis prêt » : écran de choix ou de réponse selon la phase."""
        if self.phase == "choix":
            self.afficher_choix()
        else:
            self.afficher_reponse()

    def demarrer_reponses(self, cles):
        """Les clubs sont fixés : crée la manche et lance le premier participant qui répond."""
        self.manche = Manche(self.participants, self.manche_choisisseur(), cles, self.utilises)
        self.phase = "reponse"
        self.demarrer_tour_reponse()

    def demarrer_tour_reponse(self):
        """Début du tour d'un participant : écran de passage s'ils sont plusieurs, sinon écran de réponse direct."""
        if len(self.participants) > 1:
            self.afficher_passage(self.participants[self.manche.courant()],
                                  "Trouve un joueur passé par : " + texte_clubs(self.manche.noms_clubs()))
        else:
            self.afficher_reponse()

    def afficher_reponse(self):
        """Affiche l'écran de réponse pour le participant dont c'est le tour."""
        manche = self.manche
        participant = self.participants[manche.courant()]
        # En-tête : numéro de la manche, nom et couleur du participant
        self.t_numero.config(text=f"Manche {self.numero} • clubs fixés par {self.participants[manche.choisisseur]['nom']}")
        self.t_tour.config(text=participant["nom"])
        self.pastille_tour.delete("all")
        self.pastille_tour.create_oval(2, 2, 24, 24, fill=participant["couleur"], outline="")
        # Les clubs de la manche, un par ligne, et le rappel des points
        self.zone_clubs.config(text="  •  ".join(manche.noms_clubs()))
        self.t_regle.config(text=f"Bonne réponse : +{manche.points_si_juste()} points   |   Erreur ou passer : {moteur.POINTS_ERREUR} point")
        # Joueurs déjà cités dans la partie (ils sont interdits)
        cites = sorted(d.JOUEURS[qid]["nom"] for qid in self.utilises)
        self.t_cites.config(text=("Déjà cités (interdits) : " + ", ".join(cites)) if cites else "")
        self.t_points.config(text=self.ligne_points())
        self.t_message.config(text="", fg=chaine.SABLE)
        # Boutons de saisie visibles, bouton « Continuer » caché
        self.b_continuer.pack_forget()
        for b in (self.b_valider, self.b_passer, self.b_fin):
            b.pack(side="left", padx=6)
        self.champ.config(state="normal")
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.suggestions = []
        self.afficher_ecran(self.cadre_jeu)
        self.champ.focus_set()

    def frappe(self, evenement):
        """À chaque touche : propose des joueurs correspondant à ce qui est tapé."""
        if evenement.keysym in ("Up", "Down", "Return") or self.manche.a_repondu():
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
            self.t_message.config(text="Proposition sélectionnée : clique sur Valider pour confirmer.", fg=chaine.SABLE)

    def fleche_bas(self, evenement):
        """Flèche du bas dans le champ : passe dans la liste de suggestions."""
        if self.suggestions:
            self.liste.focus_set()
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)

    def valider(self):
        """Bouton Valider : le participant propose le joueur sélectionné."""
        manche = self.manche
        if manche.a_repondu():
            return
        selection = self.liste.curselection()
        if not selection:
            self.t_message.config(text="Choisis une proposition dans la liste, puis clique sur Valider.", fg=chaine.SABLE)
            return
        qid = self.suggestions[selection[0]]
        resultat = manche.proposer(qid)
        # Joueur déjà cité : refusé sans pénalité, le participant peut en proposer un autre
        if not resultat["ok"]:
            self.t_message.config(text=resultat["raison"], fg="#ff9b85")
            return
        nom = d.JOUEURS[qid]["nom"]
        # Les points sont comptés tout de suite
        self.points[manche.courant()] += resultat["points"]
        if resultat["juste"]:
            self.fin_visuelle(f"Bravo ! {nom} est bien passé par tous ces clubs : +{resultat['points']} points.", True)
        else:
            manquants = texte_clubs(resultat["manquants"])
            self.fin_visuelle(f"Raté : {nom} n'a pas joué à {manquants}. {moteur.POINTS_ERREUR} point.", False)

    def passer(self):
        """Bouton « Passer » : le participant renonce, avec confirmation, et perd un point."""
        if self.manche.a_repondu():
            return
        if messagebox.askyesno("Passer", f"Passer ton tour ? Tu perds {abs(moteur.POINTS_ERREUR)} point."):
            resultat = self.manche.passer()
            self.points[self.manche.courant()] += resultat["points"]
            self.fin_visuelle(f"Tu passes ton tour : {moteur.POINTS_ERREUR} point.", False)

    def fin_visuelle(self, message, reussi):
        """Fin du tour d'un participant : message, saisie bloquée, bouton « Continuer »."""
        self.t_message.config(text=message, fg=chaine.OR if reussi else "#ff9b85")
        self.t_points.config(text=self.ligne_points())
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.suggestions = []
        self.champ.config(state="disabled")
        for b in (self.b_valider, self.b_passer, self.b_fin):
            b.pack_forget()
        self.b_continuer.pack()

    def fin_tour(self):
        """Fin du tour du participant : au suivant, ou aux résultats quand tout le monde a répondu."""
        if self.manche.avancer():
            self.demarrer_tour_reponse()
        else:
            self.afficher_resultats()

    # --- Résultats ------------------------------------------------------------------

    def afficher_resultats(self):
        """Résultats d'une manche : clubs, réponse de chacun, bonnes réponses possibles, points cumulés."""
        manche = self.manche
        self.t_vainqueur.config(text=f"Manche {self.numero} terminée")
        morceaux = [(f"Clubs : {texte_clubs(manche.noms_clubs())}\n\n", "rang")]
        # Une ligne par participant, dans l'ordre où ils ont répondu
        for i in manche.ordre:
            resultat = manche.resultats.get(i)
            nom = self.participants[i]["nom"]
            if resultat is None:
                morceaux.append((f"{nom} : pas de réponse\n", "normal"))
            elif resultat["statut"] == "passe":
                morceaux.append((f"{nom} : a passé ({resultat['points']} point)\n", "normal"))
            else:
                joueur = d.JOUEURS[resultat["joueur"]]["nom"]
                signe = "+" if resultat["points"] > 0 else ""
                verdict = "bonne réponse" if resultat["statut"] == "juste" else "mauvaise réponse"
                morceaux.append((f"{nom} : {joueur} ({verdict}, {signe}{resultat['points']})\n", "normal"))
        # Quelques bonnes réponses possibles encore non citées
        exemples, total = manche.exemples()
        if exemples:
            morceaux.append(("\nAutres joueurs possibles : " + ", ".join(d.resume_joueur(q) for q in exemples), "normal"))
            if total > len(exemples):
                morceaux.append((f" … ({total} au total)", "normal"))
            morceaux.append(("\n", "normal"))
        else:
            morceaux.append(("\nTous les joueurs possibles ont été cités.\n", "normal"))
        morceaux.append(("\n" + self.ligne_points(), "rang"))
        self.ecrire(self.zone_resultats, morceaux)
        self.afficher_ecran(self.cadre_resultats)

    def terminer_partie(self):
        """Bouton « Terminer la partie » : après confirmation, affiche le classement final."""
        if not messagebox.askyesno("Terminer la partie", "Terminer la partie et afficher le classement ?"):
            return
        self.afficher_final()

    def afficher_final(self):
        """Classement final : rang, nom et points de chaque participant."""
        self.final = True
        meilleur = max(self.points)
        gagnants = [i for i, p in enumerate(self.points) if p == meilleur]
        if len(self.participants) == 1:
            self.t_vainqueur.config(text=f"Partie terminée : {meilleur} points")
        else:
            self.t_vainqueur.config(text=self.titre_vainqueurs(gagnants))
        # Classement : les rangs sont partagés en cas d'égalité de points
        ordre = sorted(range(len(self.participants)), key=lambda i: (-self.points[i], i))
        morceaux = [("Classement final\n\n", "rang")]
        rang, precedent = 0, None
        for position, i in enumerate(ordre, start=1):
            if self.points[i] != precedent:
                rang, precedent = position, self.points[i]
            morceaux.append((f"{rang}. {self.participants[i]['nom']} : {self.points[i]} points\n", "rang"))
        morceaux.append((f"\n{self.numero} manche(s) jouée(s), {len(self.utilises)} joueur(s) cité(s).", "normal"))
        self.ecrire(self.zone_resultats, morceaux)
        # Le bouton principal propose une nouvelle partie ; « Terminer » n'a plus de sens
        self.b_suivant.itemconfigure("texte", text="Nouvelle partie")
        self.b_terminer.config(state="disabled")
        self.afficher_ecran(self.cadre_resultats)
