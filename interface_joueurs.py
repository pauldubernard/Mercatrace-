# -*- coding: utf-8 -*-
"""
Interface de test : recherche d'un joueur parmi tous ceux de la base.

- Les données viennent de donnees.py (mise à jour automatique depuis GitHub, puis lecture de
  joueurs_brut.json).
- Pendant la frappe, une liste de suggestions se met à jour (les plus célèbres d'abord).
- Clic (ou flèches) sur une suggestion : la carrière s'affiche.
- Si aucune suggestion, appuyer sur Entrée lance une recherche tolérante aux fautes.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -----------------------------------------------------------------

import tkinter as tk  # Bibliothèque graphique standard de Python

import donnees as d  # Données, recherche et mise à jour automatique

# Identifiants correspondant aux lignes actuellement affichées dans la liste de suggestions
ids_affiches = []


# --- Interface graphique ----------------------------------------------------------

def afficher_suggestions(identifiants):
    """Remplit la liste de suggestions avec les joueurs donnés."""
    # Mémorise les identifiants dans le même ordre que les lignes
    ids_affiches.clear()
    ids_affiches.extend(identifiants)
    # Vide la liste visuelle
    liste.delete(0, "end")
    # Ajoute une ligne par joueur (nom et année de naissance)
    for qid in identifiants:
        liste.insert("end", d.resume_joueur(qid))


def afficher_carriere(qid):
    """Affiche la carrière du joueur dans la zone de texte."""
    message(d.formater_carriere(qid))


def message(texte):
    """Affiche un texte dans la zone de résultat (lecture seule le reste du temps)."""
    zone.config(state="normal")  # Autorise l'écriture
    zone.delete("1.0", "end")  # Efface l'ancien contenu
    zone.insert("1.0", texte)  # Écrit le nouveau texte
    zone.config(state="disabled")  # Remet en lecture seule


def a_la_frappe(event):
    """Appelée à chaque touche relâchée dans le champ : met à jour les suggestions."""
    # On ignore les flèches et Entrée (gérées ailleurs) pour ne pas relancer la recherche
    if event.keysym in ("Up", "Down", "Return"):
        return
    # Recherche et affichage des suggestions (début de mot uniquement)
    afficher_suggestions(d.chercher(champ.get()))
    # Indication d'aide quand rien n'est trouvé
    if champ.get().strip() and not ids_affiches:
        statut.config(text="Aucun résultat. Appuie sur Entrée pour une recherche tolérante aux fautes.")
    else:
        statut.config(text=d.texte_statut())


def sur_entree(event):
    """Entrée dans le champ : choisit la première suggestion, sinon recherche tolérante."""
    # Si des suggestions existent, on affiche la première
    if ids_affiches:
        liste.selection_clear(0, "end")  # Efface une sélection éventuelle
        liste.selection_set(0)  # Sélectionne la première ligne
        afficher_carriere(ids_affiches[0])  # Affiche sa carrière
    else:
        # Sinon recherche tolérante aux fautes
        trouves = d.chercher_tolerant(champ.get())
        afficher_suggestions(trouves)
        # Message selon le résultat
        if trouves:
            statut.config(text="Résultats approchants (fautes de frappe corrigées) :")
        else:
            statut.config(text="Aucun résultat, même approchant.")


def sur_fleche_bas(event):
    """Flèche du bas dans le champ : passe dans la liste de suggestions."""
    # Rien à faire s'il n'y a pas de suggestions
    if not ids_affiches:
        return
    liste.focus_set()  # Donne le focus clavier à la liste
    liste.selection_clear(0, "end")  # Efface la sélection
    liste.selection_set(0)  # Sélectionne la première ligne
    liste.activate(0)  # Marque la ligne comme active (curseur clavier)
    afficher_carriere(ids_affiches[0])  # Affiche sa carrière


def sur_selection(event):
    """Sélection d'une ligne de la liste (clic ou flèches) : affiche la carrière."""
    # Indices des lignes sélectionnées
    selection = liste.curselection()
    # Si une ligne est sélectionnée, on affiche le joueur correspondant
    if selection:
        afficher_carriere(ids_affiches[selection[0]])


def charger_donnees():
    """Met à jour puis charge les données, et active le champ de saisie."""
    # Mise à jour automatique : télécharge seulement s'il existe une nouvelle version
    statut.config(text="Vérification des mises à jour...")
    fenetre.update_idletasks()  # Force l'affichage du message avant le téléchargement
    d.ETAT_MAJ["texte"] = d.mettre_a_jour_donnees()
    # Chargement du fichier et construction des index
    if not d.charger_fichier():
        message(f"Fichier introuvable :\n{d.FICHIER_DONNEES}\n\n"
                "Configure URL_DONNEES dans donnees.py (mise à jour automatique) "
                "ou lance telecharger_transfermarkt.py.")
        statut.config(text="Données absentes")
        return
    # Active le champ de saisie et place le curseur dedans
    champ.config(state="normal")
    champ.focus()
    # Affiche le nombre de joueurs chargés
    statut.config(text=d.texte_statut())
    message("Tape un nom (ex. Messi) puis choisis dans la liste.")


# Crée la fenêtre principale
fenetre = tk.Tk()
fenetre.title("Carrières de footballeurs - test")  # Titre de la fenêtre
fenetre.geometry("720x560")  # Taille initiale (largeur x hauteur)

# Texte d'explication au-dessus du champ
tk.Label(fenetre, text="Nom du joueur :", font=("Arial", 12)).pack(pady=(12, 2))

# Champ de saisie, désactivé tant que les données ne sont pas chargées
champ = tk.Entry(fenetre, font=("Arial", 14), width=40, state="disabled")
champ.pack(pady=4)  # Place le champ
champ.bind("<KeyRelease>", a_la_frappe)  # Mise à jour des suggestions à chaque frappe
champ.bind("<Return>", sur_entree)  # Touche Entrée
champ.bind("<Down>", sur_fleche_bas)  # Flèche du bas

# Ligne de statut (nombre de joueurs, messages d'aide)
statut = tk.Label(fenetre, text="Chargement des données...", font=("Arial", 10), fg="gray")
statut.pack()

# Cadre contenant la liste de suggestions et sa barre de défilement
cadre_liste = tk.Frame(fenetre)
cadre_liste.pack(padx=15, pady=5, fill="x")
barre = tk.Scrollbar(cadre_liste)  # Barre de défilement verticale
barre.pack(side="right", fill="y")
# exportselection=False : la sélection reste visible quand on clique ailleurs
liste = tk.Listbox(cadre_liste, font=("Arial", 11), height=8, exportselection=False, yscrollcommand=barre.set)
liste.pack(side="left", fill="x", expand=True)
barre.config(command=liste.yview)  # Relie la barre à la liste
liste.bind("<<ListboxSelect>>", sur_selection)  # Sélection d'une ligne

# Zone de texte affichant la carrière (lecture seule)
zone = tk.Text(fenetre, font=("Arial", 12), state="disabled", height=14)
zone.pack(padx=15, pady=10, fill="both", expand=True)

# Lance le chargement 200 ms après l'ouverture, pour que la fenêtre s'affiche d'abord
fenetre.after(200, charger_donnees)
# Boucle principale : garde la fenêtre ouverte
fenetre.mainloop()
