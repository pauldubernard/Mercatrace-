# -*- coding: utf-8 -*-
"""
Base commune des jeux de Mercatrace (Parcours mystère, Plus ou moins, La Grille...).

Elle fournit ce que tous ces jeux ont en commun, pour ne pas l'écrire plusieurs fois :
  - le menu (titre, description, nombre de participants, noms, niveau, boutons) ;
  - l'écran de passage « Au tour de X » entre deux participants ;
  - l'écran de résultats (classement, points) ;
  - les boutons, champs de saisie et listes de suggestions au style de Mercatrace.
Chaque jeu hérite de JeuBase, donne son nom et sa description, et écrit seulement ce qui lui est propre
(son écran de jeu et ses règles). Il se branche sur la page d'accueil (accueil.py).
"""

# --- Importations -------------------------------------------------------------------

import tkinter as tk  # Bibliothèque graphique standard de Python
import tkinter.font as tkfont  # Liste des polices installées

import mercatrace as chaine  # Premier jeu : on reprend ses couleurs et ses boutons pour garder le même style

# --- Réglages -----------------------------------------------------------------------

NB_MAX_PARTICIPANTS = 8  # Nombre maximum de participants
NIVEAUX = ["Facile", "Moyen", "Difficile"]  # Niveaux proposés (le nombre de joueurs célèbres du tirage dépend du jeu)


class JeuBase:
    """Squelette d'un jeu : menu, passage entre participants, résultats ; le reste est écrit par chaque jeu."""

    NOM_JEU = "Jeu"  # Titre du menu (à remplacer dans chaque jeu)
    DESCRIPTION = ""  # Phrase d'explication sous le titre (à remplacer)
    LIBELLE_SUIVANT = "Manche suivante"  # Texte du bouton qui relance une partie (à remplacer dans chaque jeu)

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
        # Réglages du menu
        self.niveau = "Moyen"  # Niveau choisi
        self.var_nombre = tk.StringVar(value="2")  # Nombre de participants
        # Un nom par participant possible, déjà prêt dans le menu
        self.noms = [tk.StringVar(value=f"Joueur {i + 1}") for i in range(NB_MAX_PARTICIPANTS)]
        # État de la partie
        self.participants = []  # Participants (nom et couleur) de la partie en cours
        self.points = []  # Points de chaque participant sur l'ensemble des manches
        self.numero = 0  # Numéro de la manche en cours
        # Écrans communs : le menu, le passage et les résultats ; le jeu ajoute le sien (cadre_jeu)
        self.menu = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_passage = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_resultats = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.cadre_jeu = tk.Frame(racine, bg=chaine.FOND_MENU)
        self.ecrans = [self.menu, self.cadre_passage, self.cadre_resultats, self.cadre_jeu]
        # Construction des écrans communs (l'écran du jeu est construit par le jeu lui-même)
        self.construire_menu()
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
        """Affiche le menu du jeu (appelé par l'accueil et par « Menu du jeu »)."""
        self.afficher_ecran(self.menu)

    def sortir_vers_accueil(self):
        """Bouton « Retour à l'accueil » : cache le jeu et rend la main à l'accueil."""
        self.masquer()
        self.retour_accueil()

    def bouton(self, parent, texte, commande, largeur, hauteur=48, principal=True):
        """Crée un bouton arrondi : terracotta (principal) ou vide avec un contour sable (secondaire)."""
        fond = chaine.FOND_MENU
        if principal:
            return chaine.BoutonRond(parent, texte, commande, largeur, hauteur, chaine.TERRACOTTA, chaine.TERRACOTTA_SURVOL,
                                     "#ffffff", (self.f_sans, 14, "bold"), fond)
        return chaine.BoutonRond(parent, texte, commande, largeur, hauteur, fond, "#1f3d35", chaine.SABLE,
                                 (self.f_sans, 12), fond, bordure=chaine.SABLE)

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

    def zone_texte(self, parent, hauteur, fond, fg):
        """Crée une zone de texte en lecture seule avec les styles « rang » (gras) et « normal »."""
        zone = tk.Text(parent, height=hauteur, wrap="word", font=(self.f_sans, 14), bg=fond, fg=fg, relief="flat",
                       highlightthickness=0, padx=8, pady=6, state="disabled", cursor="arrow")
        zone.tag_configure("rang", foreground=fg, font=(self.f_sans, 14, "bold"))
        zone.tag_configure("normal", foreground=fg)
        return zone

    def ecrire(self, zone, morceaux, effacer=True):
        """Écrit dans une zone de texte une liste de (texte, style) ; style : "rang", "normal" ou un style du jeu."""
        zone.config(state="normal")
        if effacer:
            zone.delete("1.0", "end")
        for texte, style in morceaux:
            zone.insert("end", texte, style)
        zone.config(state="disabled")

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
        self.bouton(bas, "Lancer la partie", self.lancer, 300, 52 if compact else 58).pack(anchor="w", pady=(0, 8))
        self.bouton(bas, "Retour à l'accueil", self.sortir_vers_accueil, 230, 40 if compact else 44,
                    principal=False).pack(anchor="w")
        # Titre du jeu, trait terracotta et description
        tk.Label(gauche, text=self.NOM_JEU, font=(serif, 30 if compact else 36, "bold"), fg=chaine.CREME, bg=fond,
                 justify="left").pack(anchor="w")
        trait = tk.Canvas(gauche, width=110, height=12, bg=fond, highlightthickness=0)
        trait.create_line(6, 6, 104, 6, width=8, fill=chaine.TERRACOTTA, capstyle="round")
        trait.pack(anchor="w", pady=(0, 6))
        tk.Label(gauche, text=self.DESCRIPTION, font=(sans, 11 if compact else 12), fg=chaine.CREME, bg=fond,
                 wraplength=400, justify="left").pack(anchor="w", pady=(0, 10))
        # Nombre de participants
        tk.Label(gauche, text="Combien de participants ?", font=(sans, 12, "bold"), fg=chaine.SABLE, bg=fond).pack(anchor="w")
        champ = tk.Entry(gauche, textvariable=self.var_nombre, width=3, justify="center", font=(sans, 22, "bold"),
                         bg="#224a40", fg=chaine.CREME, insertbackground=chaine.CREME, relief="flat",
                         highlightthickness=2, highlightbackground="#2f5a4e", highlightcolor=chaine.TERRACOTTA,
                         validate="key", validatecommand=(self.racine.register(self.valider_nombre), "%P"))
        champ.pack(anchor="w", pady=(2, 8))
        self.var_nombre.trace_add("write", lambda *args: self.maj_lignes())
        # Niveau (célébrité des joueurs)
        self.pilules_niveau = self.rangee_choix(gauche, "Niveau (célébrité des joueurs)", NIVEAUX, self.niveau,
                                                self.changer_niveau)
        # Réglages propres au jeu (par défaut aucun)
        self.reglages_du_jeu(gauche)
        # Carte des participants à droite
        carte = chaine.Carte(self.menu, fond, couleur=chaine.CREME)
        carte.pack(side="right", fill="both", expand=True, padx=(10, 40), pady=24)
        tk.Label(carte.contenu, text="Les participants", font=(serif, 24, "bold"), fg=chaine.VERT_TEXTE,
                 bg=chaine.CREME).pack(anchor="w")
        tk.Label(carte.contenu, text="Un nom pour chacun (même énigme pour tous).", font=(sans, 11, "italic"),
                 fg="#6b7f76", bg=chaine.CREME).pack(anchor="w", pady=(0, 8))
        self.cadre_noms = tk.Frame(carte.contenu, bg=chaine.CREME)
        self.cadre_noms.pack(fill="both", expand=True)
        self.maj_lignes()

    def reglages_du_jeu(self, parent):
        """Réglages supplémentaires du menu : rien par défaut, un jeu peut en ajouter en remplaçant cette méthode."""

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
            b = chaine.BoutonRond(rangee, option, lambda o=option: self.choisir(boutons, o, commande),
                                  112 if len(options) > 2 else 150, 36, fond, "#1f3d35", chaine.SABLE,
                                  (self.f_sans, 12), fond, bordure=chaine.SABLE)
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
            # Pastille de la couleur du participant (mêmes couleurs que dans le premier jeu)
            pastille = tk.Canvas(ligne, width=26, height=26, bg=chaine.CREME, highlightthickness=0)
            pastille.create_oval(2, 2, 24, 24, fill=chaine.COULEURS_DEFAUT[i], outline="")
            pastille.pack(side="left")

    def lire_participants(self):
        """Lit le menu : renvoie la liste des participants, ou None après avoir affiché l'erreur sous les boutons."""
        texte = self.var_nombre.get()
        if not texte.isdigit() or not 1 <= int(texte) <= NB_MAX_PARTICIPANTS:
            self.label_erreur.config(text=f"Le nombre de participants doit être entre 1 et {NB_MAX_PARTICIPANTS}.")
            return None
        participants, vus = [], set()
        for i in range(int(texte)):
            nom = self.noms[i].get().strip()
            # Chaque participant doit avoir un nom, tous différents
            if not nom:
                self.label_erreur.config(text=f"Le participant {i + 1} n'a pas de nom.")
                return None
            if nom.lower() in vus:
                self.label_erreur.config(text=f"Le nom « {nom} » est utilisé deux fois.")
                return None
            vus.add(nom.lower())
            participants.append({"nom": nom, "couleur": chaine.COULEURS_DEFAUT[i]})
        self.label_erreur.config(text="")
        return participants

    def lancer(self):
        """Bouton « Lancer la partie » : à écrire dans chaque jeu (lire_participants, puis première manche)."""
        raise NotImplementedError

    def manche_suivante(self):
        """Bouton « Manche suivante » des résultats : à écrire dans chaque jeu."""
        raise NotImplementedError

    # --- Écran de passage entre participants ------------------------------------------

    def construire_passage(self):
        """Écran intermédiaire : on passe l'appareil au participant suivant sans montrer ce que les autres ont fait."""
        fond = chaine.FOND_MENU
        centre = tk.Frame(self.cadre_passage, bg=fond)
        centre.pack(expand=True)
        tk.Label(centre, text="Au tour de", font=(self.f_sans, 18), fg=chaine.SABLE, bg=fond).pack()
        self.t_passage_nom = tk.Label(centre, text="", font=(self.f_serif, 56, "bold"), fg=chaine.CREME, bg=fond)
        self.t_passage_nom.pack(pady=(0, 6))
        self.t_passage_info = tk.Label(centre, text="", font=(self.f_sans, 16), fg=chaine.OR, bg=fond, wraplength=800)
        self.t_passage_info.pack(pady=(0, 30))
        # « Je suis prêt » affiche l'écran de jeu du participant (défini par chaque jeu)
        self.bouton(centre, "Je suis prêt", lambda: self.afficher_jeu(), 260, 60).pack()

    def afficher_passage(self, participant, info):
        """Affiche l'écran de passage pour un participant, avec une ligne d'information."""
        self.t_passage_nom.config(text=participant["nom"], fg=participant["couleur"])
        self.t_passage_info.config(text=info)
        self.afficher_ecran(self.cadre_passage)

    def afficher_jeu(self):
        """Affiche l'écran de jeu pour le participant dont c'est le tour : à écrire dans chaque jeu."""
        raise NotImplementedError

    # --- Écran des résultats ----------------------------------------------------------

    def construire_resultats(self):
        """Écran de résultats : un titre, une carte crème avec le détail, et les boutons du bas."""
        serif, fond = self.f_serif, chaine.FOND_MENU
        self.t_vainqueur = tk.Label(self.cadre_resultats, text="", font=(serif, 34, "bold"), fg=chaine.OR, bg=fond,
                                    wraplength=900)
        self.t_vainqueur.pack(pady=(24, 10))
        # Boutons en bas (empilés en premier pour rester visibles)
        bas = tk.Frame(self.cadre_resultats, bg=fond)
        bas.pack(side="bottom", pady=(8, 22))
        # Barre gardée en mémoire : un jeu peut y ajouter ses propres boutons (ex. « Terminer la partie » de Trait d'union)
        self.bas_resultats = bas
        # Bouton principal gardé en mémoire : un jeu peut changer son texte (ex. « Nouvelle partie » en fin de partie)
        self.b_suivant = self.bouton(bas, self.LIBELLE_SUIVANT, lambda: self.manche_suivante(), 230)
        self.b_suivant.pack(side="left", padx=6)
        self.bouton(bas, "Menu du jeu", self.afficher_menu, 170, principal=False).pack(side="left", padx=6)
        self.bouton(bas, "Retour à l'accueil", self.sortir_vers_accueil, 220, principal=False).pack(side="left", padx=6)
        # Carte crème avec le détail
        carte = chaine.Carte(self.cadre_resultats, fond, couleur=chaine.CREME)
        carte.pack(fill="both", expand=True, padx=40)
        self.zone_resultats = self.zone_texte(carte.contenu, 14, chaine.CREME, chaine.VERT_TEXTE)
        self.zone_resultats.pack(fill="both", expand=True)

    def titre_vainqueurs(self, gagnants):
        """Titre de l'écran de résultats selon la liste des indices des gagnants."""
        if not gagnants:
            return "Personne n'a trouvé"
        if len(gagnants) == 1:
            return f"{self.participants[gagnants[0]]['nom']} gagne !"
        return "Égalité : " + ", ".join(self.participants[i]["nom"] for i in gagnants)

    def ligne_points(self):
        """Ligne de points cumulés de tous les participants."""
        return "Points : " + "   ".join(f"{p['nom']} {self.points[k]}" for k, p in enumerate(self.participants))
