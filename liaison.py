# -*- coding: utf-8 -*-
"""
Interface du jeu « Relie les joueurs » (deuxième jeu de Mercatrace).

On donne deux joueurs (tirés au hasard parmi les plus célèbres, ou choisis) et chaque participant, à son tour,
construit sa propre liaison en alternant club et joueur (Messi, FC Barcelona, Piqué, Manchester United, Bruno
Fernandes). La liaison la plus courte gagne. Les règles sont dans moteur_liaison.py ; ce fichier ne fait que
l'affichage. Il se lance depuis la page d'accueil (accueil.py), dans la même fenêtre que les autres jeux.
"""

# --- Importations -------------------------------------------------------------------

import tkinter as tk  # Bibliothèque graphique standard de Python
import tkinter.font as tkfont  # Liste des polices installées
from tkinter import messagebox  # Boîtes de confirmation

import donnees as d  # Base de données partagée par tous les jeux
import mercatrace as chaine  # Premier jeu : on reprend ses couleurs et ses boutons pour garder le même style
import moteur_liaison as moteur  # Règles du jeu
from moteur_liaison import Manche  # Une manche = un duel joué par tous les participants

# --- Réglages -----------------------------------------------------------------------

NOM_JEU = "Relie les joueurs"  # Nom du jeu (titre du menu)
NB_MAX_PARTICIPANTS = 8  # Nombre maximum de participants
VERT_CLAIR = "#7fd1a0"  # Texte des joueurs sur fond sombre
BLEU_CLAIR = "#7fb2f0"  # Texte des clubs sur fond sombre
VERT_CARTE = "#2f7d4f"  # Texte des joueurs sur fond crème
BLEU_CARTE = "#2a6fb0"  # Texte des clubs sur fond crème


class Liaison:
    """Jeu « Relie les joueurs » : cinq écrans (menu, choix, duel, passage, résultats) dans la fenêtre de l'accueil."""

    def __init__(self, racine, retour_accueil):
        """racine : fenêtre prêtée par l'accueil ; retour_accueil : fonction appelée par « Retour à l'accueil »."""
        self.racine = racine  # Fenêtre principale
        self.retour_accueil = retour_accueil  # Fonction qui ramène à la page d'accueil
        # Sur un écran peu haut, tout est un peu plus petit
        hauteur = min(800, racine.winfo_screenheight() - 120)
        self.compact = hauteur < 700
        # Polices : première police disponible de chaque liste (sinon Arial)
        self.f_serif = self.choisir_police(["Georgia", "Cambria", "Times New Roman"])
        self.f_sans = self.choisir_police(["Segoe UI", "Calibri", "Arial"])
        # Choix du menu
        self.niveau = "Moyen"  # Niveau de difficulté
        self.mode_depart = "hasard"  # Joueur de départ : "hasard" ou "choisir"
        self.mode_arrivee = "hasard"  # Joueur d'arrivée : "hasard" ou "choisir"
        self.var_nombre = tk.StringVar(value="2")  # Nombre de participants
        # Un nom par participant possible, déjà prêt dans le menu
        self.noms = [tk.StringVar(value=f"Joueur {i + 1}") for i in range(NB_MAX_PARTICIPANTS)]
        # État de la partie
        self.participants = []  # Participants (nom et couleur) de la partie en cours
        self.points = []  # Points de chaque participant sur l'ensemble des duels
        self.numero_duel = 0  # Numéro du duel en cours
        self.manche = None  # Manche en cours (un duel)
        self.choix = {"depart": None, "arrivee": None}  # Joueurs choisis à la main pour le duel
        self.etape_choix = None  # "depart" ou "arrivee" : joueur en cours de choix
        self.sugg_choix = []  # Suggestions affichées sur l'écran de choix
        self.sugg_jeu = []  # Suggestions affichées sur l'écran du duel
        # Les cinq écrans, empilés dans la fenêtre au moment de les afficher
        self.menu = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_choix = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_jeu = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_passage = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_resultats = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.ecrans = [self.menu, self.cadre_choix, self.cadre_jeu, self.cadre_passage, self.cadre_resultats]
        # Construction de chaque écran
        self.construire_menu()
        self.construire_choix()
        self.construire_jeu()
        self.construire_passage()
        self.construire_resultats()

    # --- Outils communs -----------------------------------------------------------

    def choisir_police(self, candidats):
        """Renvoie la première police de la liste installée sur l'ordinateur (sinon Arial)."""
        installees = set(tkfont.families(self.racine))
        for nom in candidats:
            if nom in installees:
                return nom
        return "Arial"

    def masquer(self):
        """Cache tous les écrans du jeu (la page d'accueil prend la place)."""
        for ecran in self.ecrans:
            ecran.pack_forget()

    def afficher_ecran(self, ecran):
        """Affiche un seul écran du jeu."""
        self.masquer()
        ecran.pack(fill="both", expand=True)

    def afficher_menu(self):
        """Affiche le menu du jeu (appelé par l'accueil)."""
        self.afficher_ecran(self.menu)

    def sortir_vers_accueil(self):
        """Bouton « Retour à l'accueil » : cache le jeu et rend la main à l'accueil."""
        self.masquer()
        self.retour_accueil()

    def bouton(self, parent, texte, commande, largeur, hauteur=48, principal=True, fond_parent=None):
        """Crée un bouton arrondi : terracotta (principal) ou vide avec un contour sable (secondaire)."""
        fond_parent = fond_parent or chaine.FOND_MENU
        if principal:
            return chaine.BoutonRond(parent, texte, commande, largeur, hauteur, chaine.TERRACOTTA, chaine.TERRACOTTA_SURVOL,
                                     "#ffffff", (self.f_sans, 14, "bold"), fond_parent)
        return chaine.BoutonRond(parent, texte, commande, largeur, hauteur, fond_parent, "#1f3d35", chaine.SABLE,
                                 (self.f_sans, 12), fond_parent, bordure=chaine.SABLE)

    def champ_saisie(self, parent):
        """Crée un champ de saisie crème à la forme de ceux du premier jeu."""
        return tk.Entry(parent, font=(self.f_sans, 15), bg=chaine.CREME_FONCE, fg=chaine.VERT_TEXTE,
                        insertbackground=chaine.VERT_TEXTE, relief="flat", highlightthickness=2,
                        highlightbackground=chaine.SABLE, highlightcolor=chaine.TERRACOTTA)

    def liste_suggestions(self, parent, hauteur):
        """Crée la liste de suggestions (joueurs ou clubs)."""
        return tk.Listbox(parent, height=hauteur, font=(self.f_sans, 13), bg=chaine.CREME, fg=chaine.VERT_TEXTE,
                          selectbackground=chaine.TERRACOTTA, selectforeground="#ffffff", relief="flat",
                          highlightthickness=1, highlightbackground=chaine.SABLE, activestyle="none",
                          exportselection=False)

    def zone_chaine(self, parent, hauteur, fond, fg_joueur, fg_club, fg_texte):
        """Crée une zone de texte en lecture seule pour afficher une liaison (joueurs en vert, clubs en bleu)."""
        zone = tk.Text(parent, height=hauteur, wrap="word", font=(self.f_sans, 14), bg=fond, fg=fg_texte, relief="flat",
                       highlightthickness=0, padx=8, pady=6, state="disabled", cursor="arrow")
        # Styles des trois types de morceaux : joueur, club, flèche
        zone.tag_configure("joueur", foreground=fg_joueur, font=(self.f_sans, 14, "bold"))
        zone.tag_configure("club", foreground=fg_club, font=(self.f_sans, 14, "bold"))
        zone.tag_configure("fleche", foreground=fg_texte)
        zone.tag_configure("rang", foreground=fg_texte, font=(self.f_sans, 14, "bold"))
        return zone

    def ecrire_chaine(self, zone, maillons, effacer=True):
        """Écrit une liaison (liste de maillons) dans une zone de texte : Messi → FC Barcelona → Piqué..."""
        zone.config(state="normal")
        if effacer:
            zone.delete("1.0", "end")
        for k, (genre, cle) in enumerate(maillons):
            # Flèche entre deux maillons
            if k > 0:
                zone.insert("end", "  →  ", "fleche")
            # Nom du joueur ou du club, dans sa couleur
            if genre == "joueur":
                zone.insert("end", d.JOUEURS[cle]["nom"], "joueur")
            else:
                zone.insert("end", d.NOMS_CLUBS[cle], "club")
        zone.config(state="disabled")

    def nom_joueur(self, qid):
        """Nom affiché d'un joueur."""
        return d.JOUEURS[qid]["nom"]

    # --- Menu ---------------------------------------------------------------------

    def construire_menu(self):
        """Menu : à gauche le titre et les réglages, à droite la liste des participants."""
        serif, sans, compact = self.f_serif, self.f_sans, self.compact
        fond = chaine.FOND_MENU
        # Colonne de gauche
        gauche = tk.Frame(self.menu, bg=fond)
        gauche.pack(side="left", fill="y", padx=(40, 10), pady=24)
        # Boutons en bas de la colonne (empilés en premier pour rester toujours visibles)
        bas = tk.Frame(gauche, bg=fond)
        bas.pack(side="bottom", anchor="w")
        self.label_erreur = tk.Label(bas, text="", font=(sans, 11), fg="#ff9b85", bg=fond, wraplength=400, justify="left")
        self.label_erreur.pack(anchor="w", pady=(0, 6))
        self.bouton(bas, "Lancer le duel", self.lancer_duel, 300, 52 if compact else 58).pack(anchor="w", pady=(0, 8))
        self.bouton(bas, "Retour à l'accueil", self.sortir_vers_accueil, 230, 40 if compact else 44,
                    principal=False).pack(anchor="w")
        # Titre du jeu, trait terracotta et description
        tk.Label(gauche, text=NOM_JEU, font=(serif, 30 if compact else 36, "bold"), fg=chaine.CREME, bg=fond,
                 justify="left").pack(anchor="w")
        trait = tk.Canvas(gauche, width=110, height=12, bg=fond, highlightthickness=0)
        trait.create_line(6, 6, 104, 6, width=8, fill=chaine.TERRACOTTA, capstyle="round")
        trait.pack(anchor="w", pady=(0, 6))
        tk.Label(gauche, text="Deux joueurs célèbres : relie-les en passant par des clubs et des joueurs. "
                              "Chacun construit sa liaison à son tour, la plus courte gagne.",
                 font=(sans, 11 if compact else 12), fg=chaine.CREME, bg=fond, wraplength=400, justify="left"
                 ).pack(anchor="w", pady=(0, 10))
        # Nombre de participants
        tk.Label(gauche, text="Combien de participants ?", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond
                 ).pack(anchor="w")
        champ = tk.Entry(gauche, textvariable=self.var_nombre, width=3, justify="center", font=(sans, 22, "bold"),
                         bg="#224a40", fg=chaine.CREME, insertbackground=chaine.CREME, relief="flat",
                         highlightthickness=2, highlightbackground="#2f5a4e", highlightcolor=chaine.TERRACOTTA,
                         validate="key", validatecommand=(self.racine.register(self.valider_nombre), "%P"))
        champ.pack(anchor="w", pady=(2, 8))
        self.var_nombre.trace_add("write", lambda *args: self.maj_lignes())
        # Niveau, joueur de départ, joueur d'arrivée : rangées de boutons à choix unique
        self.pilules_niveau = self.rangee_choix(gauche, "Niveau (célébrité des joueurs)", list(moteur.NIVEAUX),
                                                self.niveau, self.changer_niveau)
        self.pilules_depart = self.rangee_choix(gauche, "Joueur de départ", ["Au hasard", "Je choisis"], "Au hasard",
                                                lambda v: self.changer_mode("depart", v))
        self.pilules_arrivee = self.rangee_choix(gauche, "Joueur d'arrivée", ["Au hasard", "Je choisis"], "Au hasard",
                                                 lambda v: self.changer_mode("arrivee", v))
        # Carte des participants à droite
        carte = chaine.Carte(self.menu, fond, couleur=chaine.CREME)
        carte.pack(side="right", fill="both", expand=True, padx=(10, 40), pady=24)
        tk.Label(carte.contenu, text="Les participants", font=(serif, 24, "bold"), fg=chaine.VERT_TEXTE,
                 bg=chaine.CREME).pack(anchor="w")
        tk.Label(carte.contenu, text="Un nom pour chacun (même duel pour tous).", font=(sans, 11, "italic"),
                 fg="#6b7f76", bg=chaine.CREME).pack(anchor="w", pady=(0, 8))
        self.cadre_noms = tk.Frame(carte.contenu, bg=chaine.CREME)
        self.cadre_noms.pack(fill="both", expand=True)
        self.maj_lignes()

    def valider_nombre(self, contenu):
        """Accepte seulement des chiffres (2 au plus) dans le champ du nombre de participants."""
        return contenu == "" or (contenu.isdigit() and len(contenu) <= 2)

    def rangee_choix(self, parent, titre, options, valeur, commande):
        """Crée une rangée de boutons à choix unique (le choisi est terracotta) ; renvoie {option: bouton}."""
        fond = chaine.FOND_MENU
        tk.Label(parent, text=titre, font=(self.f_sans, 12, "bold"), fg=chaine.SABLE, bg=fond).pack(anchor="w")
        rangee = tk.Frame(parent, bg=fond)
        rangee.pack(anchor="w", pady=(2, 8))
        boutons = {}
        for option in options:
            # Chaque bouton choisit son option et met à jour les couleurs de la rangée
            b = chaine.BoutonRond(rangee, option, lambda o=option: self.choisir(boutons, o, commande), 112 if len(options) > 2 else 150,
                                  36, fond, "#1f3d35", chaine.SABLE, (self.f_sans, 12), fond, bordure=chaine.SABLE)
            b.pack(side="left", padx=(0, 6))
            boutons[option] = b
        # Option de départ mise en évidence
        self.colorier(boutons, valeur)
        return boutons

    def colorier(self, boutons, choisie):
        """Colore la rangée : l'option choisie en terracotta, les autres en contour sable."""
        for option, b in boutons.items():
            if option == choisie:
                b.definir_couleurs(chaine.TERRACOTTA, chaine.TERRACOTTA_SURVOL, "#ffffff")
            else:
                b.definir_couleurs(chaine.FOND_MENU, "#1f3d35", chaine.SABLE)

    def choisir(self, boutons, option, commande):
        """Clic sur une option d'une rangée : colorie la rangée puis prévient le jeu."""
        self.colorier(boutons, option)
        commande(option)

    def changer_niveau(self, valeur):
        """Mémorise le niveau choisi."""
        self.niveau = valeur

    def changer_mode(self, joueur, valeur):
        """Mémorise si le joueur de départ ou d'arrivée est tiré au hasard ou choisi."""
        mode = "choisir" if valeur == "Je choisis" else "hasard"
        if joueur == "depart":
            self.mode_depart = mode
        else:
            self.mode_arrivee = mode

    def maj_lignes(self):
        """Affiche autant de champs de nom que de participants demandés."""
        for widget in self.cadre_noms.winfo_children():
            widget.destroy()
        texte = self.var_nombre.get()
        nombre = int(texte) if texte.isdigit() else 0
        # Hors limites : aucune ligne (l'erreur est signalée au lancement)
        if not 1 <= nombre <= NB_MAX_PARTICIPANTS:
            return
        for i in range(nombre):
            ligne = tk.Frame(self.cadre_noms, bg=chaine.CREME)
            ligne.pack(fill="x", pady=4)
            tk.Label(ligne, text=str(i + 1), font=(self.f_sans, 14, "bold"), fg=chaine.TERRACOTTA, bg=chaine.CREME,
                     width=2).pack(side="left")
            tk.Entry(ligne, textvariable=self.noms[i], font=(self.f_sans, 15), bg=chaine.CREME_FONCE, fg=chaine.VERT_TEXTE,
                     insertbackground=chaine.VERT_TEXTE, relief="flat", highlightthickness=2,
                     highlightbackground=chaine.SABLE, highlightcolor=chaine.TERRACOTTA).pack(side="left", fill="x",
                                                                                              expand=True, padx=(0, 10))
            # Pastille de la couleur du participant (même couleurs que dans le premier jeu)
            pastille = tk.Canvas(ligne, width=26, height=26, bg=chaine.CREME, highlightthickness=0)
            pastille.create_oval(2, 2, 24, 24, fill=chaine.COULEURS_DEFAUT[i], outline="")
            pastille.pack(side="left")

    # --- Lancement d'un duel -------------------------------------------------------

    def lancer_duel(self):
        """Bouton « Lancer le duel » : vérifie les réglages, puis prépare le premier duel."""
        texte = self.var_nombre.get()
        if not texte.isdigit() or not 1 <= int(texte) <= NB_MAX_PARTICIPANTS:
            self.label_erreur.config(text=f"Le nombre de participants doit être entre 1 et {NB_MAX_PARTICIPANTS}.")
            return
        participants, vus = [], set()
        for i in range(int(texte)):
            nom = self.noms[i].get().strip()
            # Chaque participant doit avoir un nom, tous différents
            if not nom:
                self.label_erreur.config(text=f"Le participant {i + 1} n'a pas de nom.")
                return
            if nom.lower() in vus:
                self.label_erreur.config(text=f"Le nom « {nom} » est utilisé deux fois.")
                return
            vus.add(nom.lower())
            participants.append({"nom": nom, "couleur": chaine.COULEURS_DEFAUT[i]})
        # Réglages valides : nouvelle partie, points à zéro
        self.label_erreur.config(text="")
        self.participants = participants
        self.points = [0] * len(participants)
        self.numero_duel = 0
        self.preparer_duel()

    def preparer_duel(self):
        """Prépare le duel suivant : demande les joueurs « choisis » un par un, puis crée le duel."""
        self.choix = {"depart": None, "arrivee": None}
        self.suite_preparation()

    def suite_preparation(self):
        """Étape suivante de la préparation : choix du départ, choix de l'arrivée, puis création du duel."""
        if self.mode_depart == "choisir" and self.choix["depart"] is None:
            self.ouvrir_choix("depart")
        elif self.mode_arrivee == "choisir" and self.choix["arrivee"] is None:
            self.ouvrir_choix("arrivee")
        else:
            self.creer_duel()

    def creer_duel(self):
        """Tire (ou complète) le duel, crée la manche et lance le premier participant."""
        try:
            duel = moteur.tirer_duel(self.niveau, depart=self.choix["depart"], arrivee=self.choix["arrivee"])
        except ValueError as erreur:
            # Pas de liaison possible : retour au menu avec le message
            self.afficher_ecran(self.menu)
            self.label_erreur.config(text=str(erreur))
            return
        self.manche = Manche(self.participants, duel)
        self.numero_duel += 1
        self.demarrer_tour()

    # --- Écran de choix d'un joueur --------------------------------------------------

    def construire_choix(self):
        """Écran où l'on cherche et choisit le joueur de départ ou d'arrivée."""
        fond, sans = chaine.FOND_MENU, self.f_sans
        centre = tk.Frame(self.cadre_choix, bg=fond)
        centre.pack(expand=True)
        self.t_choix = tk.Label(centre, text="", font=(self.f_serif, 30, "bold"), fg=chaine.CREME, bg=fond)
        self.t_choix.pack(pady=(0, 14))
        self.champ_choix = self.champ_saisie(centre)
        self.champ_choix.config(width=34)
        self.champ_choix.pack(pady=(0, 6))
        self.liste_choix = self.liste_suggestions(centre, 7)
        self.liste_choix.config(width=48)
        self.liste_choix.pack(pady=(0, 6))
        self.message_choix = tk.Label(centre, text="", font=(sans, 11), fg=chaine.SABLE, bg=fond)
        self.message_choix.pack(pady=(0, 10))
        boutons = tk.Frame(centre, bg=fond)
        boutons.pack()
        self.bouton(boutons, "Valider", self.valider_choix, 160).pack(side="left", padx=6)
        self.bouton(boutons, "Au hasard", self.choix_au_hasard, 160, principal=False).pack(side="left", padx=6)
        self.bouton(boutons, "Retour", lambda: self.afficher_ecran(self.menu), 120, principal=False).pack(side="left", padx=6)
        # Le champ met à jour les suggestions à chaque frappe
        self.champ_choix.bind("<KeyRelease>", self.frappe_choix)
        self.champ_choix.bind("<Return>", lambda e: self.liste_choix.selection_set(0) if self.sugg_choix else None)

    def ouvrir_choix(self, qui):
        """Affiche l'écran de choix pour le joueur de départ (qui="depart") ou d'arrivée (qui="arrivee")."""
        self.etape_choix = qui
        self.t_choix.config(text="Choisis le joueur de départ" if qui == "depart" else "Choisis le joueur d'arrivée")
        self.champ_choix.delete(0, "end")
        self.liste_choix.delete(0, "end")
        self.sugg_choix = []
        self.message_choix.config(text="Tape un nom, choisis-le dans la liste puis clique sur Valider.")
        self.afficher_ecran(self.cadre_choix)
        self.champ_choix.focus_set()

    def frappe_choix(self, evenement):
        """À chaque touche : propose des joueurs correspondant à ce qui est tapé."""
        if evenement.keysym in ("Up", "Down", "Return"):
            return
        self.sugg_choix = d.suggestions_joueurs(self.champ_choix.get())
        self.liste_choix.delete(0, "end")
        for qid in self.sugg_choix:
            self.liste_choix.insert("end", d.resume_joueur(qid))

    def valider_choix(self):
        """Bouton Valider : enregistre le joueur sélectionné puis passe à l'étape suivante."""
        selection = self.liste_choix.curselection()
        if not selection:
            self.message_choix.config(text="Choisis une proposition dans la liste, puis clique sur Valider.")
            return
        self.choix[self.etape_choix] = self.sugg_choix[selection[0]]
        self.suite_preparation()

    def choix_au_hasard(self):
        """Bouton « Au hasard » : ce joueur sera tiré au hasard parmi les plus célèbres."""
        # Le joueur reste à None : le tirage le choisira ; on passe à l'étape suivante
        if self.etape_choix == "depart":
            self.mode_depart = "hasard"
        else:
            self.mode_arrivee = "hasard"
        self.suite_preparation()

    # --- Écran du duel ---------------------------------------------------------------

    def construire_jeu(self):
        """Écran de jeu : le duel, la liaison en cours du participant, la saisie et les boutons."""
        serif, sans, fond = self.f_serif, self.f_sans, chaine.FOND_MENU
        # Barre du haut : numéro du duel, participant dont c'est le tour
        haut = tk.Frame(self.cadre_jeu, bg=fond)
        haut.pack(fill="x", padx=40, pady=(22, 0))
        self.t_numero = tk.Label(haut, text="", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond)
        self.t_numero.pack(side="left")
        self.pastille_tour = tk.Canvas(haut, width=26, height=26, bg=fond, highlightthickness=0)
        self.pastille_tour.pack(side="right")
        self.t_tour = tk.Label(haut, text="", font=(sans, 16, "bold"), fg=chaine.CREME, bg=fond)
        self.t_tour.pack(side="right", padx=(0, 8))
        # Le duel : « De X à Y »
        self.t_duel = tk.Label(self.cadre_jeu, text="", font=(serif, 26 if self.compact else 32, "bold"), fg=chaine.OR,
                               bg=fond, wraplength=900, justify="center")
        self.t_duel.pack(pady=(14, 8))
        # Liaison construite par le participant
        self.zone_liaison = self.zone_chaine(self.cadre_jeu, 3, "#1f3d35", VERT_CLAIR, BLEU_CLAIR, chaine.CREME)
        self.zone_liaison.pack(fill="x", padx=60)
        # Question en cours
        self.t_question = tk.Label(self.cadre_jeu, text="", font=(sans, 15, "bold"), fg=chaine.CREME, bg=fond)
        self.t_question.pack(pady=(12, 6))
        # Saisie et suggestions
        self.champ = self.champ_saisie(self.cadre_jeu)
        self.champ.config(width=34)
        self.champ.pack()
        self.liste = self.liste_suggestions(self.cadre_jeu, 6)
        self.liste.config(width=48)
        self.liste.pack(pady=(6, 4))
        self.t_message = tk.Label(self.cadre_jeu, text="", font=(sans, 12), fg=chaine.SABLE, bg=fond, wraplength=800)
        self.t_message.pack(pady=(0, 6))
        # Boutons : saisie (Valider, Annuler le dernier maillon, Abandonner) et fin de tour (Continuer)
        self.cadre_boutons = tk.Frame(self.cadre_jeu, bg=fond)
        self.cadre_boutons.pack(pady=(0, 16))
        self.b_valider = self.bouton(self.cadre_boutons, "Valider", self.valider, 160)
        self.b_annuler = self.bouton(self.cadre_boutons, "Annuler le dernier maillon", self.annuler, 270, principal=False)
        self.b_abandon = self.bouton(self.cadre_boutons, "Abandonner", self.abandonner, 160, principal=False)
        self.b_continuer = self.bouton(self.cadre_boutons, "Continuer", self.fin_tour, 200)
        # Frappe, Entrée et flèche du bas, comme dans le premier jeu
        self.champ.bind("<KeyRelease>", self.frappe)
        self.champ.bind("<Return>", self.entree)
        self.champ.bind("<Down>", self.fleche_bas)

    def demarrer_tour(self):
        """Début du tour d'un participant : écran de passage s'ils sont plusieurs, sinon écran de jeu direct."""
        if len(self.participants) > 1:
            participant = self.participants[self.manche.tour]
            self.t_passage_nom.config(text=participant["nom"], fg=participant["couleur"])
            self.t_passage_duel.config(text=f"Duel {self.numero_duel} : de {self.nom_joueur(self.manche.duel.depart)} "
                                            f"à {self.nom_joueur(self.manche.duel.arrivee)}")
            self.afficher_ecran(self.cadre_passage)
        else:
            self.afficher_jeu()

    def afficher_jeu(self):
        """Affiche l'écran de jeu pour le participant dont c'est le tour."""
        manche, i = self.manche, self.manche.tour
        participant = self.participants[i]
        # En-tête : numéro du duel, nom et couleur du participant
        self.t_numero.config(text=f"Duel {self.numero_duel}")
        self.t_tour.config(text=participant["nom"])
        self.pastille_tour.delete("all")
        self.pastille_tour.create_oval(2, 2, 24, 24, fill=participant["couleur"], outline="")
        self.t_duel.config(text=f"{self.nom_joueur(manche.duel.depart)}  →  …  →  {self.nom_joueur(manche.duel.arrivee)}")
        self.t_message.config(text="")
        # Boutons de saisie visibles, bouton « Continuer » caché
        self.b_continuer.pack_forget()
        for b in (self.b_valider, self.b_annuler, self.b_abandon):
            b.pack(side="left", padx=6)
        self.champ.config(state="normal")
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.sugg_jeu = []
        self.afficher_etat()
        self.afficher_ecran(self.cadre_jeu)
        self.champ.focus_set()

    def afficher_etat(self):
        """Met à jour la liaison affichée et la question selon le dernier maillon."""
        manche, i = self.manche, self.manche.tour
        self.ecrire_chaine(self.zone_liaison, manche.chaines[i])
        # Participant qui a fini : plus de question
        if manche.finies[i]:
            return
        dernier = manche.chaines[i][-1]
        if manche.attendu() == "club":
            self.t_question.config(text=f"Cite un club où {self.nom_joueur(dernier[1])} a joué")
        else:
            self.t_question.config(text=f"Cite un joueur passé par {d.NOMS_CLUBS[dernier[1]]}")

    def frappe(self, evenement):
        """À chaque touche : propose des clubs ou des joueurs selon ce qui est attendu."""
        if evenement.keysym in ("Up", "Down", "Return") or self.manche.a_fini_son_tour():
            return
        texte = self.champ.get()
        if self.manche.attendu() == "club":
            self.sugg_jeu = d.suggestions_clubs(texte)
            lignes = [d.NOMS_CLUBS[cle] for cle in self.sugg_jeu]
        else:
            self.sugg_jeu = d.suggestions_joueurs(texte)
            lignes = [d.resume_joueur(qid) for qid in self.sugg_jeu]
        self.liste.delete(0, "end")
        for ligne in lignes:
            self.liste.insert("end", ligne)

    def entree(self, evenement):
        """Entrée dans le champ : sélectionne la première suggestion, sans valider."""
        if self.sugg_jeu:
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)
            self.t_message.config(text="Proposition sélectionnée : clique sur Valider pour confirmer.")

    def fleche_bas(self, evenement):
        """Flèche du bas dans le champ : passe dans la liste de suggestions."""
        if self.sugg_jeu:
            self.liste.focus_set()
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)

    def valider(self):
        """Bouton Valider : ajoute la proposition sélectionnée à la liaison du participant."""
        manche = self.manche
        if manche.a_fini_son_tour():
            return
        selection = self.liste.curselection()
        if not selection:
            self.t_message.config(text="Choisis une proposition dans la liste, puis clique sur Valider.")
            return
        resultat = manche.proposer(manche.attendu(), self.sugg_jeu[selection[0]])
        # Proposition refusée : on explique pourquoi, la liaison ne change pas
        if not resultat["ok"]:
            self.t_message.config(text=resultat["raison"])
            return
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.sugg_jeu = []
        self.afficher_etat()
        if resultat["finie"]:
            self.liaison_trouvee()
        else:
            self.t_message.config(text="")

    def liaison_trouvee(self):
        """Le participant a relié les deux joueurs : on affiche sa longueur et le bouton « Continuer »."""
        i = self.manche.tour
        longueur = self.manche.longueur(i)
        self.t_question.config(text=f"Liaison trouvée en {longueur} maillon{'s' if longueur > 1 else ''} !")
        self.t_message.config(text="Les autres participants ne verront ta liaison qu'à la fin du duel.")
        self.champ.config(state="disabled")
        for b in (self.b_valider, self.b_annuler, self.b_abandon):
            b.pack_forget()
        self.b_continuer.pack()

    def annuler(self):
        """Bouton « Annuler le dernier maillon »."""
        if self.manche.a_fini_son_tour():
            return
        self.manche.annuler()
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.sugg_jeu = []
        self.t_message.config(text="")
        self.afficher_etat()

    def abandonner(self):
        """Bouton Abandonner : le participant renonce à ce duel après confirmation."""
        if messagebox.askyesno("Abandonner", "Abandonner ce duel ? Tu n'auras pas de liaison."):
            self.manche.abandonner()
            self.fin_tour()

    def fin_tour(self):
        """Fin du tour du participant : au suivant, ou aux résultats quand tout le monde a joué."""
        if self.manche.passer_au_suivant():
            self.demarrer_tour()
        else:
            self.afficher_resultats()

    # --- Écran de passage entre participants ------------------------------------------

    def construire_passage(self):
        """Écran intermédiaire : on passe l'appareil au participant suivant sans montrer les liaisons des autres."""
        fond = chaine.FOND_MENU
        centre = tk.Frame(self.cadre_passage, bg=fond)
        centre.pack(expand=True)
        tk.Label(centre, text="Au tour de", font=(self.f_sans, 18), fg=chaine.SABLE, bg=fond).pack()
        self.t_passage_nom = tk.Label(centre, text="", font=(self.f_serif, 56, "bold"), fg=chaine.CREME, bg=fond)
        self.t_passage_nom.pack(pady=(0, 6))
        self.t_passage_duel = tk.Label(centre, text="", font=(self.f_sans, 16), fg=chaine.OR, bg=fond, wraplength=800)
        self.t_passage_duel.pack(pady=(0, 30))
        self.bouton(centre, "Je suis prêt", self.afficher_jeu, 260, 60).pack()

    # --- Écran des résultats ----------------------------------------------------------

    def construire_resultats(self):
        """Écran de résultats : classement avec toutes les liaisons, la plus courte possible, les points."""
        serif, sans, fond = self.f_serif, self.f_sans, chaine.FOND_MENU
        self.t_vainqueur = tk.Label(self.cadre_resultats, text="", font=(serif, 34, "bold"), fg=chaine.OR, bg=fond,
                                    wraplength=900)
        self.t_vainqueur.pack(pady=(24, 10))
        # Boutons en bas (empilés en premier pour rester visibles)
        bas = tk.Frame(self.cadre_resultats, bg=fond)
        bas.pack(side="bottom", pady=(8, 22))
        self.bouton(bas, "Duel suivant", self.duel_suivant, 190).pack(side="left", padx=6)
        self.bouton(bas, "Menu du jeu", self.afficher_menu, 170, principal=False).pack(side="left", padx=6)
        self.bouton(bas, "Retour à l'accueil", self.sortir_vers_accueil, 220, principal=False).pack(side="left", padx=6)
        # Carte crème avec le classement
        carte = chaine.Carte(self.cadre_resultats, fond, couleur=chaine.CREME)
        carte.pack(fill="both", expand=True, padx=40)
        self.zone_resultats = self.zone_chaine(carte.contenu, 14, chaine.CREME, VERT_CARTE, BLEU_CARTE, chaine.VERT_TEXTE)
        self.zone_resultats.pack(fill="both", expand=True)

    def afficher_resultats(self):
        """Calcule le classement, attribue les points et affiche toutes les liaisons."""
        manche, duel = self.manche, self.manche.duel
        classement = manche.classement()
        gagnants = manche.vainqueurs()
        # Un point pour chaque participant qui a trouvé la liaison la plus courte
        for i in gagnants:
            self.points[i] += 1
        # Titre : vainqueur(s) du duel
        if not gagnants:
            self.t_vainqueur.config(text="Personne n'a trouvé de liaison")
        elif len(gagnants) == 1:
            self.t_vainqueur.config(text=f"{self.participants[gagnants[0]]['nom']} gagne ce duel !")
        else:
            self.t_vainqueur.config(text="Égalité : " + ", ".join(self.participants[i]["nom"] for i in gagnants))
        zone = self.zone_resultats
        zone.config(state="normal")
        zone.delete("1.0", "end")
        # Rappel du duel
        zone.insert("end", f"Duel {self.numero_duel} : {self.nom_joueur(duel.depart)} → {self.nom_joueur(duel.arrivee)}\n\n", "rang")
        # Une ligne par participant : rang, nom, longueur, puis sa liaison complète
        for i, longueur, rang in classement:
            if longueur is None:
                zone.insert("end", f"{rang}. {self.participants[i]['nom']} : pas de liaison\n\n", "rang")
                continue
            zone.insert("end", f"{rang}. {self.participants[i]['nom']} : {longueur} maillon{'s' if longueur > 1 else ''}\n", "rang")
            zone.config(state="disabled")
            self.ecrire_chaine(zone, manche.chaines[i], effacer=False)
            zone.config(state="normal")
            zone.insert("end", "\n\n")
        # La liaison la plus courte possible
        zone.insert("end", f"La plus courte possible : {duel.longueur} maillon{'s' if duel.longueur > 1 else ''}\n", "rang")
        zone.config(state="disabled")
        self.ecrire_chaine(zone, duel.chemin, effacer=False)
        zone.config(state="normal")
        # Points cumulés si la partie compte plusieurs duels
        zone.insert("end", "\n\nPoints : " + "   ".join(f"{p['nom']} {self.points[k]}" for k, p in enumerate(self.participants)), "rang")
        zone.config(state="disabled")
        self.afficher_ecran(self.cadre_resultats)

    def duel_suivant(self):
        """Bouton « Duel suivant » : nouveau duel avec les mêmes participants et les mêmes réglages."""
        self.preparer_duel()
