# -*- coding: utf-8 -*-
"""
Page d'accueil de Mercatrace : le titre du projet et un bouton par jeu.

C'est le SEUL fichier à lancer pour jouer (bouton vert dans Thonny, une seule fois) : il construit la base tout
seul au premier lancement si elle n'existe pas encore (voir bootstrap_donnees ci-dessous), puis il :
  1. ouvre la fenêtre et charge la base de données UNE SEULE FOIS, en arrière-plan (tous les jeux la partagent) ;
  2. affiche un bouton par jeu de la liste JEUX ;
  3. ouvre le jeu choisi dans la même fenêtre ; le menu de chaque jeu a un bouton « Retour à l'accueil ».

Quatre jeux sont proposés : « La Chaîne des carrières », « Relie les joueurs », « Parcours mystère » et
« Trait d'union ». Les deux derniers peuvent être masqués sans rien supprimer : voir JEU_PARCOURS_ACTIF et
JEU_TRAIT_UNION_ACTIF ci-dessous (False = bouton masqué, True = bouton affiché).
"""

# --- Importations -------------------------------------------------------------------

import os  # Vérifie si joueurs_brut.json existe déjà
import threading  # Chargement (et construction) des données en arrière-plan : la fenêtre reste réactive
import time  # Chronomètre affiché pendant le chargement
import tkinter as tk  # Bibliothèque graphique standard de Python
import tkinter.font as tkfont  # Liste des polices installées

import donnees as d  # Base de données partagée par tous les jeux
import mercatrace as chaine  # Jeu « La Chaîne des carrières » : on y reprend aussi les couleurs et les boutons
import liaison  # Jeu « Relie les joueurs »
import telecharger_transfermarkt  # Construction automatique de joueurs_brut.json s'il n'existe pas encore (un clic)

# Mettre à True pour réactiver le troisième jeu « Parcours mystère » (déjà construit, juste mis de côté ici)
JEU_PARCOURS_ACTIF = True  # Affiche le bouton « Parcours mystère » (False pour le masquer)
JEU_TRAIT_UNION_ACTIF = True  # Affiche le bouton « Trait d'union » (False pour le masquer)
if JEU_PARCOURS_ACTIF:
    import parcours  # Jeu « Parcours mystère »
if JEU_TRAIT_UNION_ACTIF:
    import trait_union  # Jeu « Trait d'union »

# --- Réglages -----------------------------------------------------------------------

NOM_PROJET = "Mercatrace"  # Titre affiché en haut de la page
SOUS_TITRE = "Des jeux de football construits sur les carrières des joueurs"  # Phrase sous le titre


class Accueil:
    """Fenêtre d'accueil : titre, boutons des jeux, état du chargement des données."""

    def __init__(self):
        """Crée la fenêtre, la page d'accueil et lance le chargement des données."""
        # Fenêtre principale, de la même taille que celle du jeu (jamais plus grande que l'écran), centrée
        self.racine = tk.Tk()
        self.racine.title(NOM_PROJET)
        largeur = min(1000, self.racine.winfo_screenwidth() - 60)
        hauteur = min(800, self.racine.winfo_screenheight() - 120)
        x = max((self.racine.winfo_screenwidth() - largeur) // 2, 0)
        y = max((self.racine.winfo_screenheight() - hauteur) // 2 - 20, 0)
        self.racine.geometry(f"{largeur}x{hauteur}+{x}+{y}")
        self.racine.minsize(min(860, largeur), min(640, hauteur))
        self.racine.configure(bg=chaine.FOND_MENU)
        # Sur un écran peu haut, tout est un peu plus petit
        self.compact = hauteur < 700
        # Polices : première police disponible de chaque liste (sinon Arial)
        self.f_serif = self.choisir_police(["Georgia", "Cambria", "Times New Roman"])
        self.f_sans = self.choisir_police(["Segoe UI", "Calibri", "Arial"])
        # Jeux : créés à la première ouverture seulement
        self.jeu_chaine = None  # « La Chaîne des carrières »
        self.jeu_liaison = None  # « Relie les joueurs »
        self.jeu_parcours = None  # « Parcours mystère » (créé seulement si JEU_PARCOURS_ACTIF)
        self.jeu_trait_union = None  # « Trait d'union » (créé seulement si JEU_TRAIT_UNION_ACTIF)
        # Liste des jeux : un bouton par ligne. Pour ajouter un jeu : {"nom": ..., "description": ..., "ouvrir": fonction}
        self.jeux = [{"nom": "La Chaîne des carrières",
                      "description": "Un joueur, un club, un joueur… Chacun donne la suite : une erreur et c'est l'élimination.",
                      "ouvrir": self.ouvrir_chaine},
                     {"nom": liaison.NOM_JEU,
                      "description": "Deux joueurs célèbres : relie-les par des clubs et des joueurs. La liaison la plus courte gagne.",
                      "ouvrir": self.ouvrir_liaison}]
        # Troisième et quatrième jeux : affichés seulement si leur drapeau est activé (voir en haut du fichier)
        if JEU_PARCOURS_ACTIF:
            self.jeux.append({"nom": parcours.Parcours.NOM_JEU,
                              "description": "Un joueur célèbre est caché : sa carrière se dévoile club par club. "
                                             "Devine-le avec le moins d'indices.",
                              "ouvrir": self.ouvrir_parcours})
        if JEU_TRAIT_UNION_ACTIF:
            self.jeux.append({"nom": trait_union.NOM_JEU,
                              "description": "Des clubs sont fixés : cite un joueur passé par TOUS ces clubs. "
                                             "Plus il y a de clubs, plus ça rapporte.",
                              "ouvrir": self.ouvrir_trait_union})
        self.boutons_jeux = []  # Boutons créés (activés quand les données sont prêtes)
        self.donnees_ok = False  # Vrai quand la base est chargée
        # Construction de la page, puis chargement des données juste après l'ouverture de la fenêtre
        self.construire_accueil()
        self.racine.protocol("WM_DELETE_WINDOW", self.fermer)
        self.racine.after(200, self.charger_donnees)

    def lancer(self):
        """Démarre la boucle principale (garde la fenêtre ouverte)."""
        self.racine.mainloop()

    def fermer(self):
        """Ferme le programme (en arrêtant d'abord les animations du jeu s'il a été ouvert)."""
        if self.jeu_chaine is not None:
            self.jeu_chaine.fermer()
        else:
            self.racine.destroy()

    def choisir_police(self, candidats):
        """Renvoie la première police de la liste installée sur l'ordinateur (sinon Arial)."""
        installees = set(tkfont.families(self.racine))
        for nom in candidats:
            if nom in installees:
                return nom
        return "Arial"

    # --- Page d'accueil -----------------------------------------------------------

    def construire_accueil(self):
        """Construit la page : titre, trait terracotta, sous-titre, un bouton par jeu, état des données, Quitter."""
        serif, sans, compact = self.f_serif, self.f_sans, self.compact
        # Cadre de la page d'accueil
        self.cadre = tk.Frame(self.racine, bg=chaine.FOND_MENU)
        self.cadre.pack(fill="both", expand=True)
        # Bas de la page, empilé EN PREMIER pour garder sa place : ligne d'état des données, puis bouton Quitter
        bas = tk.Frame(self.cadre, bg=chaine.FOND_MENU)
        bas.pack(side="bottom", fill="x", padx=40, pady=(0, 24))
        self.label_donnees = tk.Label(bas, text="", font=(sans, 10), fg=chaine.SABLE, bg=chaine.FOND_MENU,
                                      wraplength=520, justify="left")
        self.label_donnees.pack(side="left")
        chaine.BoutonRond(bas, "Quitter", self.fermer, 150, 40, chaine.FOND_MENU, "#1f3d35", chaine.SABLE, (sans, 13),
                          chaine.FOND_MENU, bordure=chaine.SABLE).pack(side="right")
        # Centre de la page : un bloc centré avec le titre, le trait, le sous-titre puis les boutons des jeux
        centre = tk.Frame(self.cadre, bg=chaine.FOND_MENU)
        centre.pack(expand=True)
        # Titre du projet
        tk.Label(centre, text=NOM_PROJET, font=(serif, 54 if compact else 72, "bold"), fg=chaine.CREME,
                 bg=chaine.FOND_MENU).pack()
        # Petit trait terracotta sous le titre
        trait = tk.Canvas(centre, width=110, height=12, bg=chaine.FOND_MENU, highlightthickness=0)
        trait.create_line(6, 6, 104, 6, width=8, fill=chaine.TERRACOTTA, capstyle="round")
        trait.pack(pady=(0, 10))
        # Sous-titre
        tk.Label(centre, text=SOUS_TITRE, font=(serif, 15 if compact else 18, "italic"), fg=chaine.SABLE,
                 bg=chaine.FOND_MENU).pack(pady=(0, 18 if compact else 34))
        # Les jeux sont rangés en grille de deux colonnes : un bouton (et sa description) par jeu de la liste
        grille = tk.Frame(centre, bg=chaine.FOND_MENU)
        grille.pack()
        for k, jeu in enumerate(self.jeux):
            case = tk.Frame(grille, bg=chaine.FOND_MENU)
            case.grid(row=k // 2, column=k % 2, padx=14, pady=(0, 8 if compact else 14), sticky="n")
            bouton = chaine.BoutonRond(case, jeu["nom"], jeu["ouvrir"], 380, 56 if compact else 66, chaine.TERRACOTTA,
                                       chaine.TERRACOTTA_SURVOL, "#ffffff", (sans, 17 if compact else 20, "bold"),
                                       chaine.FOND_MENU)
            # Inactif tant que les données ne sont pas chargées
            bouton.config(state="disabled")
            bouton.pack(pady=(0, 6))
            self.boutons_jeux.append(bouton)
            tk.Label(case, text=jeu["description"], font=(sans, 11), fg=chaine.CREME, bg=chaine.FOND_MENU,
                     wraplength=380, justify="center").pack()

    # --- Chargement des données ---------------------------------------------------

    def charger_donnees(self):
        """Lance le chargement (et, au tout premier lancement, la CONSTRUCTION) de la base dans un fil séparé :
        la fenêtre reste réactive et affiche l'avancement. Un clic sur le bouton vert suffit toujours : si
        joueurs_brut.json n'existe pas encore, il est construit automatiquement (quelques minutes la toute
        première fois ; ensuite, le cache rend les lancements quasi instantanés)."""
        self.chargement = {"fini": False, "ok": False, "erreur": None, "construction": False}
        d.PROGRES["texte"] = "Vérification des mises à jour"

        def travail():
            """Exécuté en arrière-plan : construction éventuelle, mise à jour éventuelle, puis chargement."""
            try:
                # 1. D'abord la base DÉJÀ PRÊTE publiée par le robot GitHub (si URL_DONNEES est configurée dans
                #    donnees.py) : un simple téléchargement d'environ 1 minute, même au tout premier lancement.
                #    Sans configuration ou sans Internet, cette étape ne fait rien et ne casse rien.
                d.PROGRES["texte"] = "Téléchargement de la base à jour (si disponible)"
                d.ETAT_MAJ["texte"] = d.mettre_a_jour_donnees()
                # 2. Solution de secours : toujours aucune base sur ce PC (robot GitHub non configuré ou injoignable)
                #    -> construction complète ici même (Transfermarkt + Wikidata, 10 à 30 minutes la première fois)
                if not os.path.exists(d.FICHIER_DONNEES):
                    self.chargement["construction"] = True
                    d.PROGRES["texte"] = "Première installation : construction de la base (10 à 30 minutes)"
                    telecharger_transfermarkt.construire_et_ecrire(rapporter=lambda m: None)
                    d.ETAT_MAJ["texte"] = "base construite sur ce PC"
                # 3. Chargement de la base en mémoire (quelques secondes grâce au cache)
                self.chargement["ok"] = d.charger_fichier()
            except telecharger_transfermarkt.ErreurTelechargement as erreur:
                # Construction impossible (pas d'internet, serveur injoignable...) : message clair, rien ne casse
                self.chargement["erreur"] = str(erreur)
            except Exception as erreur:  # Toute autre erreur est affichée au lieu de bloquer le programme
                self.chargement["erreur"] = f"{type(erreur).__name__} : {erreur}"
            self.chargement["fini"] = True

        threading.Thread(target=travail, daemon=True).start()
        self.surveiller_chargement(time.time())

    def surveiller_chargement(self, debut):
        """Met à jour le message d'avancement toutes les 0,3 s jusqu'à la fin du chargement, puis active les boutons."""
        # Chargement en cours : affiche l'étape et le temps écoulé
        if not self.chargement["fini"]:
            self.label_donnees.config(text=f"Chargement : {d.PROGRES['texte']}... ({int(time.time() - debut)} s)")
            self.racine.after(300, lambda: self.surveiller_chargement(debut))
            return
        # Chargement terminé : résultat
        if self.chargement["erreur"]:
            prefixe = "Construction de la base impossible" if self.chargement["construction"] else "Erreur de chargement"
            self.label_donnees.config(text=f"{prefixe} : {self.chargement['erreur']} "
                                           "(vérifie la connexion Internet, puis relance accueil.py)")
        elif self.chargement["ok"]:
            self.donnees_ok = True
            self.label_donnees.config(text=f"{d.texte_statut()} - version {d.VERSION_DONNEES}")
            # Les boutons des jeux deviennent actifs
            for bouton in self.boutons_jeux:
                bouton.config(state="normal")
        else:
            # Ne devrait plus arriver (la construction automatique ci-dessus s'en charge), gardé par sécurité
            self.label_donnees.config(text="Données introuvables : lance telecharger_transfermarkt.py "
                                           "ou configure URL_DONNEES dans donnees.py.")

    # --- Ouverture des jeux -------------------------------------------------------

    def ouvrir_chaine(self):
        """Bouton « La Chaîne des carrières » : cache l'accueil et affiche le menu du jeu."""
        # Le jeu est créé à la première ouverture, dans la même fenêtre, avec la base déjà chargée
        if self.jeu_chaine is None:
            self.jeu_chaine = chaine.Application(racine=self.racine, retour_accueil=self.afficher_accueil,
                                                 donnees_chargees=True)
        self.cadre.pack_forget()
        self.jeu_chaine.afficher_menu()

    def ouvrir_liaison(self):
        """Bouton « Relie les joueurs » : cache l'accueil et affiche le menu du jeu."""
        # Le jeu est créé à la première ouverture, dans la même fenêtre, avec la base déjà chargée
        if self.jeu_liaison is None:
            self.jeu_liaison = liaison.Liaison(self.racine, self.afficher_accueil)
        self.cadre.pack_forget()
        self.jeu_liaison.afficher_menu()

    def ouvrir_parcours(self):
        """Bouton « Parcours mystère » : cache l'accueil et affiche le menu du jeu (seulement si JEU_PARCOURS_ACTIF)."""
        # Le jeu est créé à la première ouverture, dans la même fenêtre, avec la base déjà chargée
        if self.jeu_parcours is None:
            self.jeu_parcours = parcours.Parcours(self.racine, self.afficher_accueil)
        self.cadre.pack_forget()
        self.jeu_parcours.afficher_menu()

    def ouvrir_trait_union(self):
        """Bouton « Trait d'union » : cache l'accueil et affiche le menu du jeu (seulement si JEU_TRAIT_UNION_ACTIF)."""
        # Le jeu est créé à la première ouverture, dans la même fenêtre, avec la base déjà chargée
        if self.jeu_trait_union is None:
            self.jeu_trait_union = trait_union.TraitUnion(self.racine, self.afficher_accueil)
        self.cadre.pack_forget()
        self.jeu_trait_union.afficher_menu()

    def afficher_accueil(self):
        """Retour à la page d'accueil (appelé par le bouton « Retour à l'accueil » du jeu)."""
        self.cadre.pack(fill="both", expand=True)


# --- Point d'entrée ---------------------------------------------------------------

# La page ne s'ouvre que si on lance ce fichier directement (pas s'il est importé pour des tests)
if __name__ == "__main__":
    Accueil().lancer()
