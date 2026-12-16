# -*- coding: utf-8 -*-
"""
MERCATRACE - le jeu des carrières de footballeurs.

Lancement : ouvrir ce fichier dans Thonny et cliquer sur le bouton vert.

Principe :
  - Au tour 1, le jeu demande au hasard « un joueur » ou « un club » au Joueur 1, qui le saisit :
    c'est la première bulle de la chaîne.
  - Chaque participant doit citer, selon le cas, un club où le joueur a joué
    ou un joueur qui a joué dans le club. Les bonnes réponses forment une "chenille" de bulles.
  - Une mauvaise réponse élimine son auteur ; le dernier participant en jeu gagne.
    En solo (1 joueur), une erreur mène à l'écran « Game Over ».
    Après une erreur, le bouton « Réessayer » annule l'élimination (sans limite).

Fichiers utilisés :
  - donnees.py     : données des joueurs et des clubs, recherche, mise à jour automatique ;
  - moteur_jeu.py  : les règles du jeu (sans dessin) ;
  - mercatrace.py  : ce fichier, l'interface graphique.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -----------------------------------------------------------------

import math  # Fonctions trigonométriques (feux d'artifice, ballon)
import random  # Hasard (feux d'artifice)
import threading  # Chargement des données en arrière-plan (la fenêtre reste réactive)
import time  # Chronomètre affiché pendant le chargement
import tkinter as tk  # Bibliothèque graphique standard de Python
import tkinter.font as tkfont  # Mesure de la largeur des textes
from tkinter import ttk  # Barre de défilement au style du système
from tkinter import colorchooser, messagebox  # Sélecteur de couleur et boîtes de dialogue

import donnees as d  # Données et recherche
from moteur_jeu import Partie  # Règles du jeu

# --- Constantes -------------------------------------------------------------------

NB_MIN = 1  # Nombre minimum de joueurs (1 = mode solo)
NB_MAX = 10  # Nombre maximum de joueurs
POLICE = "Arial"  # Police utilisée partout
FOND_MENU = "#17302a"  # Vert forêt (fond du menu)
TRAIT_MENU = "#24493f"  # Vert un peu plus clair (tracé du rond central en décor)
CREME = "#f5edda"  # Crème (carte des joueurs, texte clair)
CREME_FONCE = "#efe5cf"  # Crème foncé (champs de saisie)
VERT_TEXTE = "#1f3a32"  # Vert très foncé (texte sur fond crème)
TERRACOTTA = "#c8643c"  # Terracotta (accent)
TERRACOTTA_SURVOL = "#d97a52"  # Terracotta plus clair (survol d'un bouton)
SABLE = "#d9c9a8"  # Sable (textes secondaires)
GRIS_VERT = "#5d7a6f"  # Vert grisé (bouton inactif)
OR = "#ffd166"  # Doré (titres, boutons des écrans de jeu)
GRIS = "#9aa0a6"  # Gris (joueur éliminé, maillon de départ)
FOND_GAMEOVER = "#241a17"  # Brun très sombre (écran Game Over)
ROUGE_ELIMINATION = "#b23a2a"  # Brique : couleur de l'interface quand quelqu'un est éliminé
# Couleurs proposées par défaut aux participants (modifiables dans le menu)
COULEURS_DEFAUT = ["#e63946", "#1d7af0", "#2bb673", "#f4a100", "#8e44ad",
                   "#e83e8c", "#17a2b8", "#8b5a2b", "#607d8b", "#222222"]
# Couleurs des feux d'artifice et des confettis (tons chauds et naturels)
COULEURS_FEUX = ["#e8b04a", "#c8643c", "#7fae7a", "#f5edda", "#8fb8a8", "#d98c6a"]


# --- Fonctions utilitaires pour les couleurs --------------------------------------

def hex_vers_rgb(couleur):
    """Convertit '#rrggbb' en trio (rouge, vert, bleu) d'entiers de 0 à 255."""
    # Retire le '#' puis lit chaque paire de caractères en hexadécimal
    couleur = couleur.lstrip("#")
    return tuple(int(couleur[i:i + 2], 16) for i in (0, 2, 4))


def melanger(couleur, autre, t):
    """Mélange deux couleurs : t = 0 donne 'couleur', t = 1 donne 'autre'."""
    # Composantes des deux couleurs
    r1, g1, b1 = hex_vers_rgb(couleur)
    r2, g2, b2 = hex_vers_rgb(autre)
    # Moyenne pondérée de chaque composante
    return "#%02x%02x%02x" % (round(r1 * (1 - t) + r2 * t), round(g1 * (1 - t) + g2 * t), round(b1 * (1 - t) + b2 * t))


def couleur_texte(fond):
    """Renvoie noir ou blanc selon la luminosité du fond, pour que le texte reste lisible."""
    # Composantes du fond
    r, g, b = hex_vers_rgb(fond)
    # Luminosité perçue (l'œil est plus sensible au vert)
    luminosite = 0.299 * r + 0.587 * g + 0.114 * b
    # Fond clair : texte noir ; fond sombre : texte blanc
    return "#111111" if luminosite > 150 else "#ffffff"


def rectangle_arrondi(canvas, x1, y1, x2, y2, rayon, **options):
    """Dessine un rectangle à coins arrondis (un polygone lissé) et renvoie son identifiant."""
    # Points du contour : le lissage arrondit les angles autour de chaque coin
    points = [x1 + rayon, y1, x2 - rayon, y1, x2, y1, x2, y1 + rayon, x2, y2 - rayon, x2, y2,
              x2 - rayon, y2, x1 + rayon, y2, x1, y2, x1, y2 - rayon, x1, y1 + rayon, x1, y1]
    return canvas.create_polygon(points, smooth=True, **options)


class BoutonRond(tk.Canvas):
    """Bouton en forme de pilule dessiné sur un Canvas (Tkinter n'a pas de bouton arrondi)."""

    def __init__(self, parent, texte, commande, largeur, hauteur, fond, fond_survol, couleur_texte, police,
                 fond_parent, bordure=None):
        """Crée le bouton ; bordure : couleur du contour (si le bouton est "vide")."""
        super().__init__(parent, width=largeur, height=hauteur, bg=fond_parent, highlightthickness=0)
        self.commande = commande  # Fonction appelée au clic
        self.etat = "normal"  # "normal" ou "disabled"
        self.fond, self.fond_survol, self.couleur_texte = fond, fond_survol, couleur_texte
        self.bordure = bordure
        # Forme arrondie (rayon = moitié de la hauteur : une pilule) puis texte centré
        self.forme = rectangle_arrondi(self, 3, 3, largeur - 3, hauteur - 3, hauteur // 2, fill=fond,
                                       outline=bordure or fond, width=2)
        self.create_text(largeur / 2, hauteur / 2, text=texte, font=police, fill=couleur_texte, tags="texte")
        # Clic et survol de la souris
        self.bind("<Button-1>", lambda e: self.commande() if self.etat == "normal" else None)
        self.bind("<Enter>", lambda e: self._dessiner(True))
        self.bind("<Leave>", lambda e: self._dessiner(False))
        self._dessiner(False)

    def _dessiner(self, survol):
        """Applique les couleurs selon l'état (normal, survolé, inactif)."""
        if self.etat == "disabled":
            fond, texte, contour = GRIS_VERT, "#a9bdb4", GRIS_VERT
            tk.Canvas.configure(self, cursor="arrow")
        else:
            fond = self.fond_survol if survol else self.fond
            texte, contour = self.couleur_texte, self.bordure or fond
            tk.Canvas.configure(self, cursor="hand2")
        self.itemconfigure(self.forme, fill=fond, outline=contour)
        self.itemconfigure("texte", fill=texte)

    def configure(self, cnf=None, **options):
        """Gère l'option state= (comme un vrai bouton) ; le reste est transmis au Canvas."""
        if "state" in options:
            self.etat = options.pop("state")
            self._dessiner(False)
        if cnf or options:
            super().configure(cnf, **options)

    config = configure  # config est un autre nom de configure

    def definir_couleurs(self, fond, fond_survol, couleur_texte):
        """Change les couleurs du bouton (par exemple pour suivre la couleur du joueur)."""
        self.fond, self.fond_survol, self.couleur_texte = fond, fond_survol, couleur_texte
        self._dessiner(False)

    def cget(self, cle):
        """Renvoie l'état du bouton pour state, sinon l'option demandée au Canvas."""
        return self.etat if cle == "state" else super().cget(cle)


class Pilule(tk.Canvas):
    """Étiquette en forme de pilule : un texte sur un fond arrondi dont la couleur peut changer."""

    def __init__(self, parent, fond_parent, police, hauteur=44, marge_x=24):
        """police : tuple (famille, taille, style) ; hauteur et marge horizontale en pixels."""
        super().__init__(parent, bg=fond_parent, highlightthickness=0, height=hauteur)
        self.police = tkfont.Font(font=police)  # Police (sert à mesurer la largeur du texte)
        self.haut = hauteur  # Hauteur de la pilule
        self.marge_x = marge_x  # Espace à gauche et à droite du texte

    def definir(self, texte, fond, couleur_texte, contour=None):
        """Dessine la pilule avec ce texte et ces couleurs."""
        self.delete("all")
        # Largeur = texte + marges
        largeur = self.police.measure(texte) + 2 * self.marge_x
        self.config(width=largeur)
        rectangle_arrondi(self, 2, 2, largeur - 2, self.haut - 2, self.haut // 2, fill=fond,
                          outline=contour or fond, width=3 if contour else 1)
        self.create_text(largeur / 2, self.haut / 2, text=texte, font=self.police, fill=couleur_texte)


class Carte(tk.Canvas):
    """Carte à coins arrondis : un fond dessiné sur un Canvas et un cadre 'contenu' posé dessus."""

    def __init__(self, parent, fond_parent, couleur=CREME, rayon=30, marge=(28, 20), **options):
        """fond_parent : couleur derrière la carte ; marge : (horizontale, verticale) autour du contenu."""
        super().__init__(parent, bg=fond_parent, highlightthickness=0, **options)
        self.couleur, self.rayon, self.marge, self.contour = couleur, rayon, marge, None
        # Cadre qui reçoit les widgets de la carte
        self.contenu = tk.Frame(self, bg=couleur)
        self.fenetre = self.create_window(marge[0], marge[1], window=self.contenu, anchor="nw")
        # Le fond est redessiné à chaque changement de taille
        self.bind("<Configure>", lambda e: self._dessiner(e.width, e.height))

    def _dessiner(self, largeur, hauteur):
        """Redessine le fond arrondi et ajuste la taille du contenu."""
        self.delete("fond")
        rectangle_arrondi(self, 3, 3, largeur - 3, hauteur - 3, self.rayon, fill=self.couleur,
                          outline=self.contour or self.couleur, width=5 if self.contour else 1, tags="fond")
        self.tag_lower("fond")
        self.itemconfigure(self.fenetre, width=max(largeur - 2 * self.marge[0], 10),
                           height=max(hauteur - 2 * self.marge[1], 10))

    def definir_contour(self, contour):
        """Colore le contour de la carte (None pour aucun)."""
        self.contour = contour
        self._dessiner(self.winfo_width(), self.winfo_height())


# --- Feux d'artifice et confettis -------------------------------------------------

class Feux:
    """Gère des explosions de particules sur un Canvas (feux d'artifice, confettis)."""

    def __init__(self, canvas, couleurs, dessus=None):
        """canvas : zone de dessin ; couleurs : palette ; dessus : étiquette à garder au premier plan."""
        self.canvas = canvas  # Zone de dessin
        self.couleurs = couleurs  # Palette des particules
        self.dessus = dessus  # Étiquette des éléments (textes) qui doivent rester au-dessus
        self.particules = []  # Chaque particule : [id, x, y, vx, vy, vie]
        self.actif = False  # Vrai quand l'animation tourne
        self.auto = False  # Vrai pour lancer des explosions au hasard (victoire)
        self.tache = None  # Identifiant de la prochaine image planifiée

    def explosion(self, x, y, nombre=45, couleurs=None):
        """Crée une explosion de 'nombre' particules au point (x, y)."""
        # Palette de cette explosion
        palette = couleurs or self.couleurs
        for _ in range(nombre):
            # Direction aléatoire et vitesse aléatoire
            angle = random.uniform(0, 2 * math.pi)
            vitesse = random.uniform(1.5, 7)
            # Petit disque coloré
            ident = self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=random.choice(palette), outline="")
            # Mémorise la particule : position, vitesse (vx, vy) et durée de vie en images
            self.particules.append([ident, x, y, math.cos(angle) * vitesse, math.sin(angle) * vitesse,
                                    random.randint(28, 50)])

    def demarrer(self, auto=False):
        """Lance l'animation ; auto=True déclenche des feux d'artifice au hasard."""
        self.auto = auto
        # Déjà en marche : rien de plus
        if self.actif:
            return
        self.actif = True
        self._image()

    def arreter(self):
        """Arrête l'animation et efface les particules."""
        self.actif = False
        self.auto = False
        try:
            # Annule la prochaine image planifiée
            if self.tache:
                self.canvas.after_cancel(self.tache)
            # Efface toutes les particules
            for p in self.particules:
                self.canvas.delete(p[0])
        except tk.TclError:
            # Le canvas n'existe plus : rien à faire
            pass
        self.particules.clear()

    def _image(self):
        """Calcule et dessine une image de l'animation (appelée environ 33 fois par seconde)."""
        # Animation arrêtée entre-temps
        if not self.actif:
            return
        try:
            # Mode automatique : de temps en temps, une nouvelle explosion à un endroit aléatoire
            if self.auto and random.random() < 0.07:
                largeur = max(self.canvas.winfo_width(), 300)
                hauteur = max(self.canvas.winfo_height(), 200)
                self.explosion(random.uniform(0.1, 0.9) * largeur, random.uniform(0.15, 0.75) * hauteur, 60)
            # Particules encore vivantes après cette image
            restantes = []
            for p in self.particules:
                p[1] += p[3]  # x avance de vx
                p[2] += p[4]  # y avance de vy
                p[4] += 0.18  # La gravité augmente la vitesse vers le bas
                p[5] -= 1  # Une image de vie en moins
                # Fin de vie : on efface la particule
                if p[5] <= 0:
                    self.canvas.delete(p[0])
                    continue
                # Les particules rétrécissent avec le temps
                taille = max(1, p[5] / 10)
                self.canvas.coords(p[0], p[1] - taille, p[2] - taille, p[1] + taille, p[2] + taille)
                restantes.append(p)
            self.particules = restantes
            # Garde les textes au premier plan, au-dessus des particules
            if self.dessus:
                self.canvas.tag_raise(self.dessus)
            # Planifie l'image suivante dans 30 millisecondes
            self.tache = self.canvas.after(30, self._image)
        except tk.TclError:
            # Le canvas a été détruit (fenêtre fermée) : on arrête
            self.actif = False


# --- Application ------------------------------------------------------------------

class Application:
    """Jeu « La Chaîne des carrières » : menu, partie, victoire et Game Over.

    Lancé seul (python mercatrace.py), il crée sa propre fenêtre. Lancé depuis la page d'accueil (accueil.py), il utilise
    la fenêtre qu'on lui prête (racine), n'affiche rien tant qu'on ne lui demande pas, et son menu propose un bouton
    « Retour à l'accueil » (retour_accueil : fonction à appeler)."""

    def __init__(self, racine=None, retour_accueil=None, donnees_chargees=False):
        """Crée la fenêtre (ou utilise celle prêtée) et les écrans.

        donnees_chargees : vrai si la page d'accueil a déjà chargé la base de données."""
        # Fenêtre principale : prêtée par la page d'accueil, ou créée ici
        self.retour_accueil = retour_accueil
        self.integree = racine is not None
        self.racine = racine if self.integree else tk.Tk()
        # Taille adaptée à l'écran (jamais plus grande que lui, pour que la chenille en bas reste visible), centrée
        largeur = min(1000, self.racine.winfo_screenwidth() - 60)
        hauteur = min(800, self.racine.winfo_screenheight() - 120)
        if not self.integree:
            self.racine.title("Mercatrace")
            x = max((self.racine.winfo_screenwidth() - largeur) // 2, 0)
            y = max((self.racine.winfo_screenheight() - hauteur) // 2 - 20, 0)
            self.racine.geometry(f"{largeur}x{hauteur}+{x}+{y}")
            self.racine.minsize(min(860, largeur), min(640, hauteur))
        # Sur un écran peu haut, la liste de suggestions est réduite à 2 lignes pour laisser plus de place à la chenille
        self.petit_ecran = hauteur < 700
        self.racine.configure(bg=FOND_MENU)
        # Polices : première police disponible de chaque liste (sinon Arial)
        self.f_serif = self.choisir_police(["Georgia", "Cambria", "Times New Roman"])
        self.f_sans = self.choisir_police(["Segoe UI", "Calibri", "Arial"])
        # État du jeu
        self.partie = None  # Partie en cours (None dans le menu)
        self.bloque = False  # Vrai pendant l'affichage d'une élimination (saisie bloquée)
        self.suggestions = []  # Identifiants correspondant aux lignes de la liste de suggestions
        self.donnees_ok = False  # Vrai quand les données sont chargées
        self.configs = []  # Configuration des joueurs du menu : nom (variable) et couleur
        self.var_nombre = tk.StringVar(value="2")  # Contenu du champ "nombre de joueurs"
        self.redessin = None  # Redessin différé de la chenille lors d'un redimensionnement
        self.derniere_raison = ""  # Motif de la dernière erreur (affiché sur l'écran Game Over)
        # Construction des écrans
        self.construire_menu()
        self.construire_jeu()
        self.construire_victoire()
        self.construire_gameover()
        # Prépare les lignes de joueurs du menu ; le menu n'est affiché tout de suite que si le jeu est lancé seul
        if not self.integree:
            self.afficher_ecran("menu")
        self.var_nombre.trace_add("write", lambda *args: self.maj_lignes_joueurs())
        self.maj_lignes_joueurs()
        if not self.integree:
            # Ferme proprement les animations quand on quitte
            self.racine.protocol("WM_DELETE_WINDOW", self.fermer)
            # Charge les données juste après l'ouverture de la fenêtre
            self.racine.after(200, self.charger_donnees)
        elif donnees_chargees:
            # La page d'accueil a déjà chargé la base : le jeu est prêt
            self.donnees_ok = True
            self.label_donnees.config(text=d.texte_statut())
            self.maj_lignes_joueurs()

    def lancer(self):
        """Démarre la boucle principale (garde la fenêtre ouverte)."""
        self.racine.mainloop()

    def fermer(self):
        """Arrête les animations puis ferme la fenêtre."""
        self.feux_jeu.arreter()
        self.feux_victoire.arreter()
        self.racine.destroy()

    def masquer(self):
        """Cache tous les écrans du jeu (la page d'accueil prend la place)."""
        for cadre in (self.menu, self.cadre_jeu, self.cadre_victoire, self.cadre_gameover):
            cadre.pack_forget()

    def afficher_menu(self):
        """Affiche le menu du jeu (choix du nombre de joueurs)."""
        self.afficher_ecran("menu")

    def sortir_vers_accueil(self):
        """Bouton « Retour à l'accueil » du menu : arrête ce qui tourne, cache le jeu et rend la main à l'accueil."""
        self.bloque = False
        self.cacher_elimination()
        self.feux_jeu.arreter()
        self.feux_victoire.arreter()
        self.partie = None
        self.masquer()
        self.retour_accueil()

    def afficher_ecran(self, nom):
        """Affiche un seul écran parmi 'menu', 'jeu', 'victoire' et 'gameover'."""
        # Cache tous les écrans
        for cadre in (self.menu, self.cadre_jeu, self.cadre_victoire, self.cadre_gameover):
            cadre.pack_forget()
        # Affiche celui demandé
        ecrans = {"menu": self.menu, "jeu": self.cadre_jeu, "victoire": self.cadre_victoire,
                  "gameover": self.cadre_gameover}
        ecrans[nom].pack(fill="both", expand=True)

    def charger_donnees(self):
        """Lance le chargement des données dans un fil séparé : la fenêtre reste réactive et affiche l'avancement."""
        self.chargement = {"fini": False, "ok": False, "erreur": None}
        d.PROGRES["texte"] = "Vérification des mises à jour"

        def travail():
            """Exécuté en arrière-plan : mise à jour éventuelle puis chargement (sans toucher à l'interface)."""
            try:
                d.ETAT_MAJ["texte"] = d.mettre_a_jour_donnees()
                self.chargement["ok"] = d.charger_fichier()
            except Exception as erreur:  # Toute erreur est affichée dans le menu au lieu de bloquer le jeu
                self.chargement["erreur"] = f"{type(erreur).__name__} : {erreur}"
            self.chargement["fini"] = True

        threading.Thread(target=travail, daemon=True).start()
        self.surveiller_chargement(time.time())

    def surveiller_chargement(self, debut):
        """Met à jour le message d'avancement toutes les 0,3 s jusqu'à la fin du chargement, puis active le menu."""
        # Chargement en cours : affiche l'étape et le temps écoulé
        if not self.chargement["fini"]:
            self.label_donnees.config(text=f"Chargement : {d.PROGRES['texte']}... ({int(time.time() - debut)} s)")
            self.racine.after(300, lambda: self.surveiller_chargement(debut))
            return
        # Chargement terminé : résultat
        if self.chargement["erreur"]:
            self.label_donnees.config(text=f"Erreur de chargement des données : {self.chargement['erreur']}")
        elif self.chargement["ok"]:
            self.donnees_ok = True
            self.label_donnees.config(text=d.texte_statut())
        else:
            self.label_donnees.config(
                text="Données introuvables : configure URL_DONNEES dans donnees.py "
                     "ou lance telecharger_transfermarkt.py.")
        # Met à jour l'état du bouton "Lancer la partie"
        self.maj_lignes_joueurs()

    # --- Menu ---------------------------------------------------------------------

    def choisir_police(self, candidats):
        """Renvoie la première police de la liste installée sur cet ordinateur (sinon Arial)."""
        # Polices installées
        installees = set(tkfont.families(self.racine))
        for nom in candidats:
            if nom in installees:
                return nom
        return "Arial"

    def construire_menu(self):
        """Construit l'écran du menu : titre et réglages à gauche, carte des joueurs à droite."""
        serif, sans = self.f_serif, self.f_sans
        # Cadre principal du menu
        self.menu = tk.Frame(self.racine, bg=FOND_MENU)
        # --- Colonne de gauche -------------------------------------------------------
        # Sur un écran peu haut (compact), tout est un peu plus petit pour que les boutons restent visibles
        compact = self.petit_ecran
        gauche = tk.Frame(self.menu, bg=FOND_MENU)
        gauche.pack(side="left", fill="y", padx=(40 if compact else 52, 20), pady=(24, 12) if compact else (44, 20))
        # Bas de la colonne, empilé EN PREMIER pour garder sa place : ligne d'état des données, puis boutons
        self.label_donnees = tk.Label(gauche, text="", font=(sans, 10), fg=SABLE, bg=FOND_MENU, wraplength=340, justify="left")
        self.label_donnees.pack(side="bottom", anchor="w")
        cadre_boutons = tk.Frame(gauche, bg=FOND_MENU)
        cadre_boutons.pack(side="bottom", anchor="w", pady=(0, 8))
        self.bouton_lancer = BoutonRond(cadre_boutons, "Lancer la partie", self.lancer_partie, 300, 50 if compact else 58,
                                        TERRACOTTA, TERRACOTTA_SURVOL, "#ffffff", (sans, 16, "bold"), FOND_MENU)
        self.bouton_lancer.pack(anchor="w", pady=(0, 8))
        # Depuis la page d'accueil : retour à l'accueil ; lancé seul : quitter le programme
        texte_sortie, commande_sortie, largeur_sortie = (("Retour à l'accueil", self.sortir_vers_accueil, 230)
                                                         if self.retour_accueil else ("Quitter", self.fermer, 150))
        BoutonRond(cadre_boutons, texte_sortie, commande_sortie, largeur_sortie, 38 if compact else 44, FOND_MENU,
                   "#1f3d35", SABLE, (sans, 13), FOND_MENU, bordure=SABLE).pack(anchor="w")
        # Haut de la colonne : titre, petit trait terracotta et sous-titre
        tk.Label(gauche, text="Mercatrace", font=(serif, 38 if compact else 50, "bold"), fg=CREME, bg=FOND_MENU).pack(anchor="w")
        trait = tk.Canvas(gauche, width=96, height=10, bg=FOND_MENU, highlightthickness=0)
        trait.create_line(5, 5, 91, 5, width=7, fill=TERRACOTTA, capstyle="round")
        trait.pack(anchor="w", pady=(0, 8 if compact else 10))
        tk.Label(gauche, text="Le jeu des carrières de footballeurs", font=(serif, 15 if compact else 16, "italic"),
                 fg=SABLE, bg=FOND_MENU).pack(anchor="w")
        tk.Label(gauche, text="Un joueur ou un club pour commencer, puis chacun donne la suite : un club "
                 "où le joueur a évolué, un joueur passé par le club. Une erreur et c'est l'élimination.",
                 font=(sans, 11 if compact else 12), fg=CREME, bg=FOND_MENU, wraplength=340,
                 justify="left").pack(anchor="w", pady=(10, 14) if compact else (16, 28))
        # Nombre de joueurs : champ de chiffres dans un cadre arrondi
        tk.Label(gauche, text="Combien de joueurs ?", font=(sans, 13, "bold"), fg=SABLE, bg=FOND_MENU).pack(anchor="w")
        hauteur_nombre = 64 if compact else 84
        cadre_nombre = tk.Canvas(gauche, width=150, height=hauteur_nombre, bg=FOND_MENU, highlightthickness=0)
        rectangle_arrondi(cadre_nombre, 3, 3, 147, hauteur_nombre - 3, hauteur_nombre // 3, fill="#22443b",
                          outline="#2f5a4e", width=2)
        # Champ qui n'accepte que des chiffres (2 au maximum), grâce à la validation à chaque frappe
        champ_nombre = tk.Entry(cadre_nombre, textvariable=self.var_nombre, width=3, justify="center",
                                font=(serif, 30 if compact else 40, "bold"), bg="#22443b", fg=CREME,
                                insertbackground=CREME, relief="flat", bd=0, highlightthickness=0, validate="key",
                                validatecommand=(self.racine.register(self.valider_nombre), "%P"))
        cadre_nombre.create_window(75, hauteur_nombre / 2, window=champ_nombre)
        cadre_nombre.pack(anchor="w", pady=(6, 2))
        tk.Label(gauche, text=f"De {NB_MIN} à {NB_MAX} · 1 pour jouer seul", font=(sans, 11, "italic"), fg=SABLE,
                 bg=FOND_MENU).pack(anchor="w")
        # Message d'erreur (terracotta clair)
        self.label_erreur = tk.Label(gauche, text="", font=(sans, 12, "bold"), fg="#f0a07c", bg=FOND_MENU,
                                     wraplength=340, justify="left")
        self.label_erreur.pack(anchor="w", pady=(8, 0))
        # Décor : rond central d'un terrain, dans l'espace libre entre le haut et les boutons (peut être très petit)
        deco = tk.Canvas(gauche, bg=FOND_MENU, highlightthickness=0, height=10)
        deco.pack(fill="both", expand=True)
        deco.bind("<Configure>", lambda e: self.dessiner_deco(deco, e.width, e.height))
        # --- Carte des joueurs (à droite) --------------------------------------------
        self.canvas_carte = tk.Canvas(self.menu, bg=FOND_MENU, highlightthickness=0)
        self.canvas_carte.pack(side="left", fill="both", expand=True, padx=(0, 30), pady=30)
        contenu = tk.Frame(self.canvas_carte, bg=CREME)
        self.fenetre_carte = self.canvas_carte.create_window(32, 26, window=contenu, anchor="nw")
        self.canvas_carte.bind("<Configure>", self.ajuster_carte)
        tk.Label(contenu, text="Les joueurs", font=(serif, 28, "bold"), fg=VERT_TEXTE, bg=CREME).pack(anchor="w")
        tk.Label(contenu, text="Un nom et une couleur pour chacun.", font=(sans, 12, "italic"), fg="#6b7d73",
                 bg=CREME).pack(anchor="w")
        # Zone des lignes de joueurs : canvas défilant, pour les parties à nombreux joueurs
        zone = tk.Frame(contenu, bg=CREME)
        zone.pack(fill="both", expand=True, pady=(14, 0))
        barre = ttk.Scrollbar(zone, orient="vertical")
        barre.pack(side="right", fill="y")
        self.canvas_lignes = tk.Canvas(zone, bg=CREME, highlightthickness=0, yscrollcommand=barre.set)
        self.canvas_lignes.pack(side="left", fill="both", expand=True)
        barre.config(command=self.canvas_lignes.yview)
        # Cadre contenant une ligne (nom + couleur) par joueur, en colonne ; il est posé dans le canvas
        self.cadre_lignes = tk.Frame(self.canvas_lignes, bg=CREME)
        self.fenetre_lignes = self.canvas_lignes.create_window((0, 0), window=self.cadre_lignes, anchor="nw")
        self.cadre_lignes.bind("<Configure>", self.ajuster_lignes)
        self.canvas_lignes.bind("<Configure>", lambda e: self.canvas_lignes.itemconfigure(self.fenetre_lignes, width=e.width))
        # Molette de la souris (n'agit que si le menu est affiché)
        self.racine.bind_all("<MouseWheel>", self.molette_menu)

    def dessiner_deco(self, canvas, largeur, hauteur):
        """Dessine le rond central d'un terrain (cercle et ligne médiane), très discret."""
        canvas.delete("all")
        # Espace trop petit (écran peu haut) : on ne dessine rien plutôt qu'un morceau de cercle
        if hauteur < 90:
            return
        rayon = min(largeur * 0.4, 170)
        cx, cy = largeur * 0.32, hauteur + rayon * 0.35
        canvas.create_oval(cx - rayon, cy - rayon, cx + rayon, cy + rayon, outline=TRAIT_MENU, width=4)
        canvas.create_line(cx, cy - rayon, cx, hauteur, fill=TRAIT_MENU, width=4)
        canvas.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill=TRAIT_MENU, outline="")

    def ajuster_carte(self, evenement):
        """Redessine le fond arrondi de la carte et adapte la taille de son contenu."""
        canvas = self.canvas_carte
        canvas.delete("fond")
        rectangle_arrondi(canvas, 2, 2, evenement.width - 2, evenement.height - 2, 32, fill=CREME, outline="", tags="fond")
        canvas.tag_lower("fond")
        canvas.itemconfigure(self.fenetre_carte, width=evenement.width - 64, height=evenement.height - 52)

    def ajuster_lignes(self, evenement):
        """Met à jour la zone de défilement de la liste des joueurs."""
        self.canvas_lignes.config(scrollregion=self.canvas_lignes.bbox("all"))

    def molette_menu(self, evenement):
        """Fait défiler la liste des joueurs avec la molette, seulement quand le menu est affiché."""
        if self.menu.winfo_ismapped():
            self.canvas_lignes.yview_scroll(int(-evenement.delta / 120), "units")

    def valider_nombre(self, contenu):
        """Autorise la frappe seulement si le contenu futur est vide ou fait au plus 2 chiffres."""
        return contenu == "" or (contenu.isdigit() and len(contenu) <= 2)

    def maj_lignes_joueurs(self):
        """Reconstruit les lignes (nom + couleur) selon le nombre de joueurs saisi."""
        # Supprime les anciennes lignes
        for widget in self.cadre_lignes.winfo_children():
            widget.destroy()
        # Nombre saisi
        texte = self.var_nombre.get()
        # Valeur invalide : message d'aide et bouton bloqué
        if not texte.isdigit() or not NB_MIN <= int(texte) <= NB_MAX:
            self.label_erreur.config(text=f"Entre un nombre de joueurs entre {NB_MIN} et {NB_MAX}.")
            self.bouton_lancer.config(state="disabled")
            return
        # Valeur correcte
        nombre = int(texte)
        self.label_erreur.config(text="")
        self.bouton_lancer.config(state="normal" if self.donnees_ok else "disabled")
        # Complète les configurations manquantes (nom et couleur par défaut)
        while len(self.configs) < nombre:
            i = len(self.configs)
            self.configs.append({"nom": tk.StringVar(value=f"Joueur {i + 1}"), "couleur": COULEURS_DEFAUT[i]})
        # Crée une ligne par joueur, en colonne
        for i in range(nombre):
            ligne = tk.Frame(self.cadre_lignes, bg=CREME)
            ligne.pack(fill="x", pady=5)
            # Numéro du joueur en terracotta
            tk.Label(ligne, text=str(i + 1), width=2, font=(self.f_sans, 14, "bold"), fg=TERRACOTTA, bg=CREME).pack(side="left")
            # Zone de texte du nom : fond crème foncé, cadre terracotta quand elle est active
            tk.Entry(ligne, textvariable=self.configs[i]["nom"], font=(self.f_sans, 14), bg=CREME_FONCE, fg=VERT_TEXTE,
                     insertbackground=VERT_TEXTE, relief="flat", highlightthickness=2, highlightbackground="#e0d3b6",
                     highlightcolor=TERRACOTTA).pack(side="left", padx=10, ipady=6, fill="x", expand=True)
            # Pastille de couleur : un clic ouvre le sélecteur de couleur
            pastille = tk.Canvas(ligne, width=38, height=38, bg=CREME, highlightthickness=0, cursor="hand2")
            pastille.create_oval(3, 3, 35, 35, fill=self.configs[i]["couleur"], outline="#cdbf9f", width=2, tags="pastille")
            pastille.bind("<Button-1>", lambda e, i=i, p=pastille: self.choisir_couleur(i, p))
            pastille.pack(side="left", padx=(0, 6))

    def choisir_couleur(self, i, bouton):
        """Ouvre le sélecteur de couleur pour le joueur i et applique le choix."""
        # Boîte de dialogue : renvoie ((r, g, b), '#rrggbb') ou (None, None) si annulé
        resultat = colorchooser.askcolor(color=self.configs[i]["couleur"], title=f"Couleur du joueur {i + 1}")
        if resultat[1]:
            self.configs[i]["couleur"] = resultat[1]
            bouton.itemconfigure("pastille", fill=resultat[1])

    def lancer_partie(self):
        """Vérifie la configuration puis démarre la partie."""
        nombre = int(self.var_nombre.get())
        participants = []
        noms_vus = set()
        couleurs_vues = set()
        for i in range(nombre):
            # Nom et couleur du joueur i
            nom = self.configs[i]["nom"].get().strip()
            couleur = self.configs[i]["couleur"].lower()
            # Contrôles : nom présent, noms différents, couleurs différentes
            if not nom:
                self.label_erreur.config(text=f"Le joueur {i + 1} n'a pas de nom.")
                return
            if nom.lower() in noms_vus:
                self.label_erreur.config(text=f"Deux joueurs ont le même nom : {nom}.")
                return
            if couleur in couleurs_vues:
                self.label_erreur.config(text="Deux joueurs ont la même couleur : change l'une d'elles.")
                return
            noms_vus.add(nom.lower())
            couleurs_vues.add(couleur)
            participants.append({"nom": nom, "couleur": couleur})
        # Tout est correct : on démarre la partie
        self.label_erreur.config(text="")
        self.demarrer_partie(participants)

    def demarrer_partie(self, participants):
        """Crée une nouvelle partie avec ces participants et affiche l'écran de jeu."""
        # Arrête les feux d'artifice de l'écran de victoire (cas du bouton Rejouer)
        self.feux_victoire.arreter()
        self.partie = Partie(participants)
        self.partie.demarrer()
        self.bloque = False
        self.cacher_elimination()
        # Affiche l'écran de jeu
        self.afficher_ecran("jeu")
        self.racine.update_idletasks()
        self.l_message.config(text="C'est parti ! Tape un nom, choisis dans la liste, puis clique sur Valider.")
        self.maj_tour()
        self.feux_jeu.demarrer()

    # --- Écran de jeu -------------------------------------------------------------

    def construire_jeu(self):
        """Construit l'écran de jeu : barre du haut, pastilles des joueurs, puis deux colonnes
        (à gauche : cible, consigne, saisie, boutons ; à droite : la chaîne en puces)."""
        serif, sans = self.f_serif, self.f_sans
        # Widgets dont le fond suit la couleur du joueur dont c'est le tour
        self.widgets_fond = []
        self.fond_courant = FOND_MENU  # Fond actuellement appliqué
        # Cadre principal
        self.cadre_jeu = tk.Frame(self.racine, bg=FOND_MENU)
        self.widgets_fond.append(self.cadre_jeu)
        # --- Barre du haut : « Tour N » à gauche ; pastille du joueur puis chaîne à droite
        haut = tk.Frame(self.cadre_jeu, bg=FOND_MENU)
        haut.pack(fill="x", padx=36, pady=(20, 0))
        self.l_numero_tour = tk.Label(haut, text="Tour 1", font=(serif, 26, "bold"), fg=CREME, bg=FOND_MENU)
        self.l_numero_tour.pack(side="left")
        self.p_score = Pilule(haut, FOND_MENU, (sans, 15, "bold"), hauteur=44)
        self.p_score.pack(side="right")
        self.p_tour = Pilule(haut, FOND_MENU, (sans, 15, "bold"), hauteur=44, marge_x=22)
        self.p_tour.pack(side="right", padx=(0, 12))
        self.widgets_fond += [haut, self.l_numero_tour, self.p_score, self.p_tour]
        # --- Pastilles des participants (dessinées dans un canvas, centrées)
        self.canvas_chips = tk.Canvas(self.cadre_jeu, height=44, bg=FOND_MENU, highlightthickness=0)
        self.canvas_chips.pack(fill="x", padx=36, pady=(8, 0))
        self.canvas_chips.bind("<Configure>", lambda e: self.maj_chips())
        self.widgets_fond.append(self.canvas_chips)
        # --- Deux colonnes
        corps = tk.Frame(self.cadre_jeu, bg=FOND_MENU)
        corps.pack(fill="both", expand=True, padx=36, pady=(6, 20))
        gauche = tk.Frame(corps, bg=FOND_MENU)
        gauche.pack(side="left", fill="y", padx=(0, 16))
        droite = tk.Frame(corps, bg=FOND_MENU)
        droite.pack(side="left", fill="both", expand=True)
        self.widgets_fond += [corps, gauche, droite]
        petite = "#6b7d73"  # Gris-vert des petites étiquettes
        # --- Carte « à relier » : petite étiquette et grand nom
        self.carte_cible = Carte(gauche, FOND_MENU, marge=(24, 14), width=540)
        self.l_etiquette = tk.Label(self.carte_cible.contenu, text="CLUB À RELIER", font=(sans, 10, "bold"),
                                    fg=petite, bg=CREME)
        self.l_etiquette.pack(anchor="w")
        self.l_cible = tk.Label(self.carte_cible.contenu, text="Nom", font=(serif, 28, "bold"), fg=VERT_TEXTE, bg=CREME)
        self.l_cible.pack(anchor="w")
        # --- Carte de la consigne : phrase avec des mots en gras
        self.carte_consigne = Carte(gauche, FOND_MENU, marge=(24, 12), width=540)
        self.t_consigne = tk.Text(self.carte_consigne.contenu, height=2, width=44, wrap="word", font=(sans, 14),
                                  bg=CREME, fg=VERT_TEXTE, relief="flat", bd=0, highlightthickness=0, cursor="arrow",
                                  state="disabled")
        self.t_consigne.tag_configure("gras", font=(sans, 14, "bold"))
        self.t_consigne.pack(fill="x")
        # --- Carte de saisie : champ de texte et suggestions
        self.carte_saisie = Carte(gauche, FOND_MENU, marge=(24, 14), width=540)
        contenu = self.carte_saisie.contenu
        tk.Label(contenu, text="TA RÉPONSE", font=(sans, 10, "bold"), fg=petite, bg=CREME).pack(anchor="w")
        self.champ = tk.Entry(contenu, font=(sans, 17), bg=CREME_FONCE, fg=VERT_TEXTE, insertbackground=VERT_TEXTE,
                              relief="flat", highlightthickness=3, highlightbackground="#e0d3b6", highlightcolor=TERRACOTTA)
        self.champ.pack(fill="x", ipady=5, pady=(4, 0))
        self.champ.bind("<KeyRelease>", self.a_la_frappe)  # Suggestions à chaque touche
        self.champ.bind("<Return>", self.sur_entree)  # Entrée : sélectionne la 1re suggestion (ne valide pas)
        self.champ.bind("<Down>", self.sur_fleche_bas)  # Flèche bas : va dans la liste
        self.liste = tk.Listbox(contenu, font=(sans, 14), height=2 if self.petit_ecran else 5, exportselection=False,
                                activestyle="none", bg=CREME_FONCE, fg=VERT_TEXTE, selectbackground=TERRACOTTA,
                                selectforeground="#ffffff", relief="flat", bd=0, highlightthickness=0)
        self.liste.pack(fill="x", pady=(8, 0))
        # --- Boutons : Valider et Quitter la partie (la couleur de Valider suit le joueur)
        self.cadre_boutons = tk.Frame(gauche, bg=FOND_MENU)
        self.bouton_valider = BoutonRond(self.cadre_boutons, "VALIDER", self.valider, 320, 50, TERRACOTTA,
                                         TERRACOTTA_SURVOL, "#ffffff", (sans, 14, "bold"), FOND_MENU)
        self.bouton_valider.pack(side="left", padx=(0, 10))
        self.bouton_quitter = BoutonRond(self.cadre_boutons, "QUITTER LA PARTIE", self.quitter_partie, 210, 50,
                                         FOND_MENU, "#1f3d35", SABLE, (sans, 11, "bold"), FOND_MENU, bordure=SABLE)
        self.bouton_quitter.pack(side="left")
        # Boutons de l'écran d'élimination (affichés à la place des précédents après une mauvaise réponse)
        self.cadre_elimination = tk.Frame(gauche, bg=FOND_MENU)
        self.bouton_reessayer = BoutonRond(self.cadre_elimination, "RÉESSAYER", self.reessayer, 320, 50, TERRACOTTA,
                                           TERRACOTTA_SURVOL, "#ffffff", (sans, 14, "bold"), FOND_MENU)
        self.bouton_reessayer.pack(side="left", padx=(0, 10))
        self.bouton_continuer = BoutonRond(self.cadre_elimination, "CONTINUER", self.continuer, 210, 50, FOND_MENU,
                                           "#1f3d35", SABLE, (sans, 12, "bold"), FOND_MENU, bordure=SABLE)
        self.bouton_continuer.pack(side="left")
        # --- Message d'information (bonne réponse, aide...)
        self.l_message = tk.Label(gauche, text="", font=(sans, 12, "italic"), fg=SABLE, bg=FOND_MENU, wraplength=540,
                                  justify="left")
        self.widgets_fond += [gauche, self.l_message, self.cadre_boutons, self.cadre_elimination, self.bouton_valider,
                              self.bouton_quitter, self.bouton_reessayer, self.bouton_continuer]
        # Chaque carte de gauche prend exactement la hauteur dont son contenu a besoin
        self.racine.update_idletasks()
        for carte in (self.carte_cible, self.carte_consigne, self.carte_saisie):
            carte.config(height=carte.contenu.winfo_reqheight() + 2 * carte.marge[1] + 6)
        # Empilement de la colonne de gauche, de haut en bas
        self.carte_cible.pack(fill="x", pady=(0, 8))
        self.carte_consigne.pack(fill="x", pady=(0, 8))
        self.carte_saisie.pack(fill="x", pady=(0, 10))
        self.cadre_boutons.pack(anchor="w")
        self.l_message.pack(anchor="w", pady=(8, 0))
        # --- Colonne de droite : « Chaîne en cours » (puces)
        self.carte_chaine = Carte(droite, FOND_MENU, marge=(22, 16))
        self.carte_chaine.pack(fill="both", expand=True)
        contenu2 = self.carte_chaine.contenu
        tk.Label(contenu2, text="Chaîne en cours", font=(serif, 18, "bold"), fg=VERT_TEXTE, bg=CREME).pack(anchor="w")
        tk.Label(contenu2, text="Clique sur un joueur pour voir sa carrière (sauf le dernier).", font=(sans, 10, "italic"),
                 fg=petite, bg=CREME, wraplength=300, justify="left").pack(anchor="w", pady=(0, 6))
        zone = tk.Frame(contenu2, bg=CREME)
        zone.pack(fill="both", expand=True)
        barre = ttk.Scrollbar(zone, orient="vertical")
        barre.pack(side="right", fill="y")
        self.canvas_chaine = tk.Canvas(zone, bg=CREME, height=100, highlightthickness=0, yscrollcommand=barre.set)
        self.canvas_chaine.pack(side="left", fill="both", expand=True)
        barre.config(command=self.canvas_chaine.yview)
        # Molette de la souris pour faire défiler la chaîne
        self.canvas_chaine.bind("<MouseWheel>", lambda e: self.canvas_chaine.yview_scroll(int(-e.delta / 120), "units"))
        # Redessine la chaîne quand la fenêtre change de taille
        self.canvas_chaine.bind("<Configure>", self.sur_redimension)
        # Confettis sur la chaîne (couleurs visibles sur fond crème)
        self.feux_jeu = Feux(self.canvas_chaine, ["#c8643c", "#e8b04a", "#7fae7a", "#8fb8a8"])

    def afficher_cible(self, etiquette, texte):
        """Met à jour la carte « à relier » ; réduit la taille du texte s'il est trop long pour la carte."""
        self.l_etiquette.config(text=etiquette)
        taille = 28
        police = tkfont.Font(family=self.f_serif, size=taille, weight="bold")
        # Réduit la police jusqu'à ce que le nom tienne sur une ligne (largeur utile : 480 pixels)
        while police.measure(texte) > 480 and taille > 14:
            taille -= 2
            police.config(size=taille)
        self.l_cible.config(text=texte, font=(self.f_serif, taille, "bold"))

    def ecrire_consigne(self, morceaux):
        """Écrit la consigne dans la zone de texte : liste de (texte, en gras ?)."""
        self.t_consigne.config(state="normal")
        self.t_consigne.delete("1.0", "end")
        for texte, gras in morceaux:
            self.t_consigne.insert("end", texte, "gras" if gras else "")
        self.t_consigne.config(state="disabled")

    def appliquer_theme(self, couleur):
        """Teinte l'interface avec la couleur du joueur dont c'est le tour (fond doux, accents marqués)."""
        # Fond : le vert forêt, légèrement teinté par la couleur du joueur
        self.fond_courant = melanger(FOND_MENU, couleur, 0.22)
        for widget in self.widgets_fond:
            widget.config(bg=self.fond_courant)
        for carte in (self.carte_cible, self.carte_consigne, self.carte_saisie, self.carte_chaine):
            carte.config(bg=self.fond_courant)
        # Boutons "vides" (Quitter, Continuer) : intérieur de la même teinte que le fond
        for bouton in (self.bouton_quitter, self.bouton_continuer):
            bouton.definir_couleurs(self.fond_courant, melanger(self.fond_courant, "#ffffff", 0.07), SABLE)
        # Accents : contour de la carte de saisie, bouton Valider, cadre du champ, sélection dans la liste
        self.carte_saisie.definir_contour(couleur)
        self.bouton_valider.definir_couleurs(couleur, melanger(couleur, "#ffffff", 0.2), couleur_texte(couleur))
        self.champ.config(highlightcolor=couleur)
        self.liste.config(selectbackground=couleur, selectforeground=couleur_texte(couleur))

    def maj_chips(self):
        """Redessine les pastilles des participants (éliminés grisés et barrés, joueur actuel entouré)."""
        canvas = self.canvas_chips
        canvas.delete("all")
        # Rien à dessiner hors partie
        if self.partie is None:
            return
        police = tkfont.Font(family=self.f_sans, size=12, weight="bold")
        largeurs = [police.measure(p["nom"]) + 40 for p in self.partie.participants]
        # Position de départ pour centrer l'ensemble (jamais en dehors du canvas à gauche)
        total = sum(largeurs) + 10 * (len(largeurs) - 1)
        x = max((max(canvas.winfo_width(), 400) - total) / 2, 8)
        for i, p in enumerate(self.partie.participants):
            elimine = i in self.partie.elimines
            en_cours = i == self.partie.tour and not self.partie.terminee and not elimine
            # Éliminé : vert grisé ; sinon la couleur du joueur
            fond = "#4b5f57" if elimine else p["couleur"]
            texte = "#9fb2aa" if elimine else couleur_texte(fond)
            rectangle_arrondi(canvas, x, 5, x + largeurs[i], 39, 17, fill=fond,
                              outline=CREME if en_cours else fond, width=3 if en_cours else 1)
            style = "bold overstrike" if elimine else "bold"
            canvas.create_text(x + largeurs[i] / 2, 22, text=p["nom"], font=(self.f_sans, 12, style), fill=texte)
            x += largeurs[i] + 10

    def maj_tour(self):
        """Met à jour tout l'écran pour le joueur dont c'est le tour ; renvoie les positions des puces."""
        # Participant dont c'est le tour
        p = self.partie.participants[self.partie.tour]
        # Couleurs de l'interface
        self.appliquer_theme(p["couleur"])
        # Barre du haut : numéro du tour, pastille du joueur, chaîne (bonnes réponses à la suite)
        self.l_numero_tour.config(text=f"Tour {self.partie.numero_tour()}")
        self.p_tour.definir(p["nom"], p["couleur"], couleur_texte(p["couleur"]))
        self.p_score.definir(f"Chaîne : {self.partie.score()}", melanger(self.fond_courant, "#000000", 0.3), CREME)
        # Cartes « à relier » et consigne
        etiquette, cible = self.partie.cible()
        self.afficher_cible(etiquette, cible)
        self.ecrire_consigne(self.partie.consigne())
        self.maj_chips()
        # Vide la saisie et les suggestions
        self.champ.config(state="normal")
        self.champ.delete(0, "end")
        self.liste.delete(0, "end")
        self.suggestions = []
        self.champ.focus_set()
        # Redessine la chaîne
        return self.dessiner_chaine(self.canvas_chaine, "jeu")

    def a_la_frappe(self, evenement):
        """Appelée à chaque touche relâchée dans le champ : met à jour les suggestions."""
        # Les flèches et Entrée sont gérées ailleurs
        if evenement.keysym in ("Up", "Down", "Return"):
            return
        # Partie absente ou saisie bloquée : rien à faire
        if self.partie is None or self.bloque:
            return
        texte = self.champ.get()
        # Selon le type attendu, on propose des clubs ou des joueurs
        if self.partie.attendu() == "club":
            self.suggestions = d.suggestions_clubs(texte)
            lignes = [d.NOMS_CLUBS[cle] for cle in self.suggestions]
        else:
            self.suggestions = d.suggestions_joueurs(texte)
            lignes = [d.resume_joueur(qid) for qid in self.suggestions]
        # Remplit la liste
        self.liste.delete(0, "end")
        for ligne in lignes:
            self.liste.insert("end", ligne)

    def sur_entree(self, evenement):
        """Entrée dans le champ : sélectionne la première suggestion, sans valider."""
        if self.suggestions and not self.bloque:
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)
            self.liste.activate(0)
            self.l_message.config(text="Proposition sélectionnée : clique sur Valider pour confirmer.")

    def sur_fleche_bas(self, evenement):
        """Flèche du bas dans le champ : passe dans la liste de suggestions."""
        if self.suggestions and not self.bloque:
            self.liste.focus_set()
            self.liste.selection_clear(0, "end")
            self.liste.selection_set(0)
            self.liste.activate(0)

    def valider(self):
        """Bouton Valider : enregistre la proposition sélectionnée."""
        # Rien à faire hors partie, pendant une élimination ou après la fin
        if self.partie is None or self.bloque or self.partie.terminee:
            return
        # Il faut avoir sélectionné une proposition dans la liste (pas de validation automatique)
        selection = self.liste.curselection()
        if not selection:
            self.l_message.config(text="Choisis une proposition dans la liste, puis clique sur Valider.")
            return
        # Réponse choisie et participant qui répond
        cle = self.suggestions[selection[0]]
        genre = self.partie.attendu()
        auteur = self.partie.tour
        nom_auteur = self.partie.participants[auteur]["nom"]
        couleur_auteur = self.partie.participants[auteur]["couleur"]
        # Les règles décident si la réponse est bonne
        resultat = self.partie.proposer(genre, cle)
        if resultat["ok"]:
            # Bonne réponse : nouveau tour, la chenille s'allonge, petits confettis
            positions = self.maj_tour()
            self.l_message.config(text=f"Bien joué {nom_auteur} !" + (" " + resultat["impasse"] if resultat["impasse"] else ""))
            if positions:
                x, y = positions[-1]
                self.feux_jeu.explosion(x, y, 30, [couleur_auteur, TERRACOTTA, "#e8b04a"])
            # Impasse : le joueur cité n'a qu'un club, un message l'annonce avant de continuer
            if resultat["impasse"]:
                messagebox.showinfo("Impasse", resultat["impasse"])
        else:
            # Mauvaise réponse : élimination
            self.eliminer(auteur, resultat["raison"])

    def eliminer(self, auteur, raison):
        """Affiche l'élimination (interface teintée de brique) avec les boutons Réessayer et Continuer."""
        # Bloque la saisie tant qu'on n'a pas cliqué sur un des deux boutons
        self.bloque = True
        self.derniere_raison = raison
        nom = self.partie.participants[auteur]["nom"]
        self.champ.delete(0, "end")
        self.champ.config(state="disabled")
        self.liste.delete(0, "end")
        self.suggestions = []
        # Interface teintée de brique, avec le motif de l'élimination
        self.appliquer_theme(ROUGE_ELIMINATION)
        self.p_tour.definir(nom, ROUGE_ELIMINATION, "#ffffff")
        self.afficher_cible("MAUVAISE RÉPONSE", f"{nom} a perdu !" if self.partie.solo() else f"{nom} est éliminé !")
        self.ecrire_consigne([(raison + ".", False)])
        self.l_message.config(text="« Réessayer » annule l'erreur et te redonne la main.")
        self.maj_chips()
        # Remplace les boutons Valider / Quitter par Réessayer / Continuer (au même endroit, avant le message)
        self.cadre_boutons.pack_forget()
        self.cadre_elimination.pack(anchor="w", before=self.l_message)

    def cacher_elimination(self):
        """Masque les boutons Réessayer / Continuer et rétablit Valider / Quitter."""
        self.cadre_elimination.pack_forget()
        self.cadre_boutons.pack(anchor="w", before=self.l_message)

    def reessayer(self):
        """Bouton Réessayer : annule l'erreur, le joueur rejoue sur la même question."""
        # Seulement pendant l'écran d'élimination
        if self.partie is None or not self.bloque:
            return
        # Le moteur remet le joueur en jeu (et reprend la partie si elle était terminée)
        if self.partie.annuler_erreur():
            self.cacher_elimination()
            self.bloque = False
            self.maj_tour()
            self.l_message.config(text="Nouvel essai ! Même question, même joueur.")

    def continuer(self):
        """Bouton Continuer : confirme l'élimination puis passe au joueur suivant ou à la fin de partie."""
        # Seulement pendant l'écran d'élimination
        if self.partie is None or not self.bloque:
            return
        self.cacher_elimination()
        self.bloque = False
        # Partie terminée : Game Over en solo, sinon écran de victoire
        if self.partie.terminee:
            if self.partie.vainqueur is None:
                self.afficher_game_over()
            else:
                self.afficher_victoire()
            return
        # Sinon on reprend sur le même maillon, avec le participant suivant
        self.maj_tour()
        self.l_message.config(text="La chaîne continue sur le même nom...")

    def sur_redimension(self, evenement):
        """Redessine la chenille (après un court délai) quand la taille de la zone change."""
        if self.partie is None or self.bloque:
            return
        # Annule un redessin déjà planifié pour n'en faire qu'un
        if self.redessin:
            self.racine.after_cancel(self.redessin)
        self.redessin = self.racine.after(120, lambda: self.dessiner_chaine(self.canvas_chaine, "jeu"))

    # --- Chenille -----------------------------------------------------------------

    def dessiner_chaine(self, canvas, mode):
        """Dessine la chaîne en puces compactes sur un canvas ; renvoie le centre de chaque puce.

        Joueurs : texte vert ; clubs : texte bleu. Le contour est de la couleur du participant qui a répondu.
        mode "jeu" : les puces de joueurs sont cliquables sauf la dernière (anti-triche) ;
        mode "fin" : toutes les puces de joueurs sont cliquables.
        """
        # Efface l'ancien dessin
        canvas.delete("all")
        if self.partie is None:
            return []
        # Dimensions et police
        largeur = max(canvas.winfo_width(), 260)
        police = tkfont.Font(family=self.f_sans, size=11, weight="bold")
        marge, hauteur, ecart_x, ecart_y = 6, 32, 8, 10
        x, y = marge, marge  # Coin haut-gauche de la prochaine puce
        positions = []
        chaine = self.partie.chaine
        for i, maillon in enumerate(chaine):
            # Largeur de la puce : texte + marges
            w = police.measure(maillon["nom"]) + 28
            # Retour à la ligne si la puce dépasse la zone
            if x + w > largeur - marge and x > marge:
                x = marge
                y += hauteur + ecart_y
            # Contour : couleur du participant qui a donné la réponse (neutre pour un maillon sans auteur)
            auteur = maillon["auteur"]
            contour = "#b8ab8c" if auteur is None else self.partie.participants[auteur]["couleur"]
            # Joueurs : texte vert sur blanc cassé ; clubs : texte bleu sur sable clair
            est_joueur = maillon["genre"] == "joueur"
            remplissage = "#fffaf0" if est_joueur else "#f1e7cc"
            couleur_texte_puce = "#2e6b4f" if est_joueur else "#2f5d86"
            tag = f"maillon{i}"
            # Puce arrondie et son texte
            rectangle_arrondi(canvas, x, y, x + w, y + hauteur, hauteur // 2, fill=remplissage, outline=contour,
                              width=3, tags=(tag,))
            canvas.create_text(x + w / 2, y + hauteur / 2, text=maillon["nom"], font=police,
                               fill=couleur_texte_puce, tags=(tag,))
            # Joueurs cliquables ; en jeu, le dernier maillon est interdit (sinon on lirait la réponse)
            if est_joueur and (mode == "fin" or i != len(chaine) - 1):
                canvas.tag_bind(tag, "<Button-1>", lambda e, qid=maillon["cle"]: self.afficher_carriere(qid))
                canvas.tag_bind(tag, "<Enter>", lambda e: canvas.config(cursor="hand2"))
                canvas.tag_bind(tag, "<Leave>", lambda e: canvas.config(cursor=""))
            positions.append((x + w / 2, y + hauteur / 2))
            x += w + ecart_x
        # Zone de défilement et retour automatique vers la dernière puce
        canvas.config(scrollregion=(0, 0, largeur, y + hauteur + marge))
        canvas.yview_moveto(1.0)
        return positions

    def afficher_carriere(self, qid):
        """Ouvre une fenêtre MODALE avec la carrière d'un joueur (le jeu est bloqué tant qu'elle est ouverte)."""
        fiche = d.JOUEURS[qid]
        fenetre = tk.Toplevel(self.racine)
        fenetre.title(fiche["nom"])
        fenetre.configure(bg=CREME)
        # La fenêtre dépend de la fenêtre principale (reste devant elle)
        fenetre.transient(self.racine)
        # Centre la fenêtre sur la fenêtre principale
        self.racine.update_idletasks()
        x = self.racine.winfo_rootx() + (self.racine.winfo_width() - 420) // 2
        y = self.racine.winfo_rooty() + (self.racine.winfo_height() - 460) // 2
        fenetre.geometry(f"420x460+{max(x, 0)}+{max(y, 0)}")
        # Titre (renvoyé à la ligne si le nom est long)
        tk.Label(fenetre, text=fiche["nom"], font=(self.f_serif, 22, "bold"), fg=VERT_TEXTE, bg=CREME,
                 wraplength=370).pack(pady=(18, 4))
        # Carrière en lecture seule
        zone = tk.Text(fenetre, font=(self.f_sans, 13), wrap="word", bd=0, padx=14, pady=10, bg=CREME_FONCE,
                       fg=VERT_TEXTE, relief="flat")
        zone.pack(fill="both", expand=True, padx=20, pady=8)
        # Le nom est déjà dans le titre : on retire la première ligne du texte de carrière
        zone.insert("1.0", d.formater_carriere(qid, avec_id=False).split("\n", 1)[1])
        zone.config(state="disabled")
        # Bouton de fermeture ; la touche Échap ferme aussi la fenêtre
        BoutonRond(fenetre, "Fermer", fenetre.destroy, 150, 44, TERRACOTTA, TERRACOTTA_SURVOL, "#ffffff",
                   (self.f_sans, 13, "bold"), CREME).pack(pady=(4, 16))
        fenetre.bind("<Escape>", lambda e: fenetre.destroy())
        # Rend la fenêtre modale : attend qu'elle soit visible, puis capte tous les clics
        fenetre.wait_visibility()
        fenetre.grab_set()
        fenetre.focus_set()

    # --- Quitter la partie --------------------------------------------------------

    def quitter_partie(self):
        """Bouton 'Quitter la partie' : retour au menu après confirmation."""
        if messagebox.askyesno("Quitter la partie", "Retourner au menu ?\nLa partie en cours sera perdue."):
            self.retour_menu()

    def retour_menu(self):
        """Arrête tout ce qui tourne et affiche le menu."""
        self.bloque = False
        self.cacher_elimination()
        self.feux_jeu.arreter()
        self.feux_victoire.arreter()
        self.partie = None
        self.afficher_ecran("menu")

    # --- Écran de victoire --------------------------------------------------------

    def construire_victoire(self):
        """Construit l'écran de victoire : feux d'artifice, nom du vainqueur et chenille."""
        sans = self.f_sans
        self.cadre_victoire = tk.Frame(self.racine, bg=FOND_MENU)
        # Zone des feux d'artifice et des textes
        self.canvas_feux = tk.Canvas(self.cadre_victoire, height=288, bg=FOND_MENU, highlightthickness=0)
        self.canvas_feux.pack(fill="x")
        self.canvas_feux.bind("<Configure>", lambda e: self.dessiner_victoire())
        # Les textes (étiquette "texte") restent au-dessus des particules
        self.feux_victoire = Feux(self.canvas_feux, COULEURS_FEUX, dessus="texte")
        # Carte crème contenant la chenille, avec barre de défilement
        carte = Carte(self.cadre_victoire, FOND_MENU, marge=(24, 16))
        carte.pack(fill="both", expand=True, padx=36, pady=(0, 10))
        zone = tk.Frame(carte.contenu, bg=CREME)
        zone.pack(fill="both", expand=True)
        barre = ttk.Scrollbar(zone, orient="vertical")
        barre.pack(side="right", fill="y")
        self.canvas_chaine_fin = tk.Canvas(zone, bg=CREME, height=120, highlightthickness=0, yscrollcommand=barre.set)
        self.canvas_chaine_fin.pack(side="left", fill="both", expand=True)
        barre.config(command=self.canvas_chaine_fin.yview)
        self.canvas_chaine_fin.bind("<MouseWheel>", lambda e: self.canvas_chaine_fin.yview_scroll(int(-e.delta / 120), "units"))
        # Redessine la chenille si la fenêtre change de taille
        self.canvas_chaine_fin.bind("<Configure>", lambda e: self.partie and self.dessiner_chaine(self.canvas_chaine_fin, "fin"))
        # Boutons : rejouer avec les mêmes joueurs, ou retourner au menu principal
        boutons = tk.Frame(self.cadre_victoire, bg=FOND_MENU)
        boutons.pack(pady=(0, 20))
        BoutonRond(boutons, "Rejouer", self.rejouer, 200, 54, TERRACOTTA, TERRACOTTA_SURVOL, "#ffffff",
                   (sans, 15, "bold"), FOND_MENU).pack(side="left", padx=10)
        BoutonRond(boutons, "Menu principal", self.retour_menu, 220, 54, FOND_MENU, "#1f3d35", SABLE,
                   (sans, 15, "bold"), FOND_MENU, bordure=SABLE).pack(side="left", padx=10)
        # La carte de la chenille est replacée après les boutons : ils gardent ainsi toujours leur place en bas
        carte.pack_forget()
        carte.pack(fill="both", expand=True, padx=36, pady=(0, 10))

    def afficher_victoire(self):
        """Affiche l'écran de victoire de la partie terminée."""
        self.feux_jeu.arreter()
        self.afficher_ecran("victoire")
        self.racine.update_idletasks()
        self.dessiner_victoire()
        self.dessiner_chaine(self.canvas_chaine_fin, "fin")
        # La couleur du vainqueur rejoint la palette des feux d'artifice
        vainqueur = self.partie.participants[self.partie.vainqueur]
        self.feux_victoire.couleurs = COULEURS_FEUX + [vainqueur["couleur"]] * 3
        # Premier gros feu d'artifice immédiat puis feux automatiques
        largeur = max(self.canvas_feux.winfo_width(), 600)
        self.feux_victoire.explosion(largeur / 2, 120, 90)
        self.feux_victoire.demarrer(auto=True)

    def dessiner_victoire(self):
        """Dessine (ou redessine) les textes de victoire, centrés."""
        # Rien à dessiner sans partie terminée
        if self.partie is None or self.partie.vainqueur is None:
            return
        canvas = self.canvas_feux
        canvas.delete("texte")
        largeur = max(canvas.winfo_width(), 600)
        centre = largeur / 2
        vainqueur = self.partie.participants[self.partie.vainqueur]
        # Taille du nom réduite si besoin pour qu'il tienne dans la fenêtre
        taille = 64
        police = tkfont.Font(family=self.f_serif, size=taille, weight="bold")
        while police.measure(vainqueur["nom"]) > largeur - 100 and taille > 18:
            taille -= 4
            police.config(size=taille)
        largeur_nom = police.measure(vainqueur["nom"])
        # Textes : « Victoire », nom du vainqueur, trait dans sa couleur, longueur de la chaîne
        canvas.create_text(centre, 52, text="Victoire", font=(self.f_serif, 24, "italic"), fill=SABLE, tags="texte")
        canvas.create_text(centre, 140, text=vainqueur["nom"], font=police, fill=CREME, tags="texte")
        canvas.create_line(centre - largeur_nom / 2, 205, centre + largeur_nom / 2, 205, width=9, fill=vainqueur["couleur"],
                           capstyle="round", tags="texte")
        canvas.create_text(centre, 250, text=f"{self.partie.score()} bonnes réponses d'affilée",
                           font=(self.f_sans, 16), fill=SABLE, tags="texte")

    # --- Écran Game Over (mode solo) ----------------------------------------------

    def construire_gameover(self):
        """Construit l'écran Game Over : score, motif de l'erreur, chenille, boutons Rejouer et Menu principal."""
        sans = self.f_sans
        self.cadre_gameover = tk.Frame(self.racine, bg=FOND_GAMEOVER)
        # Zone des textes
        self.canvas_go = tk.Canvas(self.cadre_gameover, height=285, bg=FOND_GAMEOVER, highlightthickness=0)
        self.canvas_go.pack(fill="x")
        self.canvas_go.bind("<Configure>", lambda e: self.dessiner_gameover())
        # Carte crème contenant la chenille, avec barre de défilement
        carte = Carte(self.cadre_gameover, FOND_GAMEOVER, marge=(24, 16))
        carte.pack(fill="both", expand=True, padx=36, pady=(0, 10))
        zone = tk.Frame(carte.contenu, bg=CREME)
        zone.pack(fill="both", expand=True)
        barre = ttk.Scrollbar(zone, orient="vertical")
        barre.pack(side="right", fill="y")
        self.canvas_chaine_go = tk.Canvas(zone, bg=CREME, height=120, highlightthickness=0, yscrollcommand=barre.set)
        self.canvas_chaine_go.pack(side="left", fill="both", expand=True)
        barre.config(command=self.canvas_chaine_go.yview)
        self.canvas_chaine_go.bind("<MouseWheel>", lambda e: self.canvas_chaine_go.yview_scroll(int(-e.delta / 120), "units"))
        # Redessine la chenille si la fenêtre change de taille
        self.canvas_chaine_go.bind("<Configure>", lambda e: self.partie and self.dessiner_chaine(self.canvas_chaine_go, "fin"))
        # Boutons Rejouer et Menu principal
        boutons = tk.Frame(self.cadre_gameover, bg=FOND_GAMEOVER)
        boutons.pack(pady=(0, 20))
        BoutonRond(boutons, "Rejouer", self.rejouer, 200, 54, TERRACOTTA, TERRACOTTA_SURVOL, "#ffffff",
                   (sans, 15, "bold"), FOND_GAMEOVER).pack(side="left", padx=10)
        BoutonRond(boutons, "Menu principal", self.retour_menu, 220, 54, FOND_GAMEOVER, "#33231f", SABLE,
                   (sans, 15, "bold"), FOND_GAMEOVER, bordure=SABLE).pack(side="left", padx=10)
        # La carte de la chenille est replacée après les boutons : ils gardent ainsi toujours leur place en bas
        carte.pack_forget()
        carte.pack(fill="both", expand=True, padx=36, pady=(0, 10))

    def afficher_game_over(self):
        """Affiche l'écran Game Over de la partie solo terminée."""
        self.feux_jeu.arreter()
        self.afficher_ecran("gameover")
        self.racine.update_idletasks()
        self.dessiner_gameover()
        self.dessiner_chaine(self.canvas_chaine_go, "fin")

    def dessiner_gameover(self):
        """Dessine (ou redessine) les textes de l'écran Game Over, centrés."""
        # Rien à dessiner hors d'une partie solo terminée
        if self.partie is None or not self.partie.terminee or self.partie.vainqueur is not None:
            return
        canvas = self.canvas_go
        canvas.delete("texte")
        largeur = max(canvas.winfo_width(), 600)
        centre = largeur / 2
        nom = self.partie.participants[0]["nom"]
        # Titre, score, motif de l'erreur et message au joueur
        canvas.create_text(centre, 62, text="Game over", font=(self.f_serif, 52, "bold"), fill="#e98a65", tags="texte")
        canvas.create_text(centre, 140, text=f"Score : {self.partie.score()}", font=(self.f_serif, 38, "bold"),
                           fill=CREME, tags="texte")
        canvas.create_text(centre, 205, text=self.derniere_raison, font=(self.f_sans, 16), fill=CREME,
                           width=largeur - 100, justify="center", tags="texte")
        canvas.create_text(centre, 258, text=f"{nom}, ta chaîne s'arrête ici : {self.partie.score()} bonnes réponses d'affilée.",
                           font=(self.f_sans, 13, "italic"), fill=SABLE, width=largeur - 100, justify="center", tags="texte")

    def rejouer(self):
        """Bouton Rejouer (victoire ou Game Over) : relance une partie avec les mêmes joueurs, noms et couleurs."""
        if self.partie is None:
            return
        # Copie des participants de la partie qui vient de finir
        self.demarrer_partie([dict(p) for p in self.partie.participants])

# --- Point d'entrée ---------------------------------------------------------------

# Le jeu ne démarre que si on lance ce fichier directement (pas s'il est importé pour des tests)
if __name__ == "__main__":
    Application().lancer()
