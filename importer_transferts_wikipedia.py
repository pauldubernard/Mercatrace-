# -*- coding: utf-8 -*-
"""
Importation automatique des transferts de l'été 2026 depuis les listes de Wikipédia.

Wikipédia (en anglais) publie, pour plusieurs pays, une page "List of ... football transfers summer 2026" avec
un grand tableau (date, joueur, club d'origine, club de destination, indemnité) et un tableau des prêts.
Ce script :
  1. télécharge ces pages par l'API de Wikipédia (contenu libre, licence CC BY-SA) ;
  2. lit les tableaux (en gérant les cellules "fusionnées" comme les dates répétées sur plusieurs lignes) ;
  3. ne garde que les joueurs présents dans ta base joueurs_brut.json (si FILTRER_SUR_BASE est True) ;
  4. écrit transferts_importes.json, que le jeu applique au lancement (voir donnees.py).

Les transferts saisis à la main dans transferts_recents.json passent APRÈS ceux-ci : ils ont le dernier mot.
Une page introuvable est simplement signalée : le script continue avec les autres.

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -------------------------------------------------------------------

import json  # Lecture de la réponse de l'API et écriture du fichier
import os  # Chemins de fichiers
import re  # Nettoyage des textes et lecture des dates
import time  # Pause entre deux pages
import urllib.error  # Erreurs réseau
import urllib.parse  # Encodage du titre de la page dans l'URL
import urllib.request  # Téléchargement
from datetime import date  # Comparaison avec la date du jour (prêts terminés)
from html.parser import HTMLParser  # Lecture des tableaux HTML

import donnees as d  # Normalisation des noms (même règle que le jeu)

# --- Paramètres ---------------------------------------------------------------------

# Pages Wikipédia à importer : pour chaque pays, des titres à essayer dans l'ordre (le premier trouvé est utilisé).
# Ajoute ici d'autres pages si tu veux (par exemple une autre année ou un autre championnat).
PAGES = {
    "Angleterre": ["List_of_English_football_transfers_summer_2026"],
    "Italie": ["List_of_Italian_football_transfers_summer_2026"],
    "Espagne": ["List_of_Spanish_football_transfers_summer_2026"],
    "Allemagne": ["List_of_German_football_transfers_summer_2026"],
    "France": ["List_of_French_football_transfers_summer_2026"],
    "Portugal": ["List_of_Portuguese_football_transfers_summer_2026"],
    "Arabie saoudite": ["List_of_Saudi_Pro_League_football_transfers_summer_2026",
                        "List_of_Saudi_Arabian_football_transfers_summer_2026"],
}

# Année des transferts gardés
ANNEE = 2026

# True : on ne garde que les joueurs présents dans joueurs_brut.json (fichier plus petit, aucun "introuvable")
FILTRER_SUR_BASE = True

# Destinations qui ne sont pas des clubs (le joueur n'a pas de nouveau club)
SANS_CLUB = {"free agent", "unattached", "released", "retired", "without club", "end of contract", "n/a", ""}

# Fichiers (dans le dossier du script)
DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_DONNEES = os.path.join(DOSSIER, "joueurs_brut.json")
FICHIER_SORTIE = os.path.join(DOSSIER, "transferts_importes.json")

# Identification du programme auprès de Wikipédia (obligatoire pour l'API)
USER_AGENT = "MercatraceImport/0.1 (projet etudiant BUT GEII; usage personnel)"

# Mois en anglais (pour lire "1 July 2026")
MOIS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                    "september", "october", "november", "december"], start=1)}


# --- Lecture des tableaux HTML ------------------------------------------------------

class AnalyseurTableaux(HTMLParser):
    """Découpe une page HTML en tableaux ; chaque cellule garde son texte, son rowspan et son colspan."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tableaux = []  # Liste de tableaux ; un tableau = liste de lignes ; une ligne = liste de cellules
        self._ligne = None  # Ligne en cours
        self._cellule = None  # Cellule en cours : [morceaux de texte, rowspan, colspan, est_entete]
        self._ignorer = 0  # > 0 dans <sup>, <style>, <script> (références, mises en forme)
        self._profondeur = 0  # Profondeur des tableaux imbriqués

    def handle_starttag(self, balise, attributs):
        attrs = dict(attributs)
        if balise == "table":
            self._profondeur += 1
            if self._profondeur == 1:
                self.tableaux.append([])
        elif self._profondeur == 1 and balise == "tr":
            self._ligne = []
        elif self._profondeur == 1 and balise in ("td", "th") and self._ligne is not None:
            # Les cellules fusionnées sont décrites par rowspan (lignes) et colspan (colonnes)
            self._cellule = [[], self._entier(attrs.get("rowspan")), self._entier(attrs.get("colspan")), balise == "th"]
        elif balise in ("sup", "style", "script"):
            self._ignorer += 1
        elif balise == "br" and self._cellule is not None:
            self._cellule[0].append(" ")

    def handle_endtag(self, balise):
        if balise == "table":
            self._profondeur -= 1
        elif self._profondeur == 1 and balise in ("td", "th") and self._cellule is not None and self._ligne is not None:
            texte = re.sub(r"\[[^\]]*\]", "", "".join(self._cellule[0]))  # Retire les renvois [1], [a]...
            self._ligne.append((re.sub(r"\s+", " ", texte).strip(), self._cellule[1], self._cellule[2], self._cellule[3]))
            self._cellule = None
        elif self._profondeur == 1 and balise == "tr" and self._ligne is not None:
            if self._ligne:
                self.tableaux[-1].append(self._ligne)
            self._ligne = None
        elif balise in ("sup", "style", "script") and self._ignorer > 0:
            self._ignorer -= 1

    def handle_data(self, donnees):
        if self._cellule is not None and self._ignorer == 0:
            self._cellule[0].append(donnees)

    @staticmethod
    def _entier(valeur):
        """Convertit un attribut rowspan/colspan en entier (1 par défaut)."""
        try:
            return max(int(re.sub(r"\D", "", valeur or "1") or 1), 1)
        except ValueError:
            return 1


def developper(lignes):
    """Remplit les cellules fusionnées : chaque ligne renvoyée a une valeur dans CHAQUE colonne."""
    resultat = []
    reports = {}  # colonne -> (texte, nombre de lignes restantes à remplir)
    for ligne in lignes:
        courante = []
        col = 0
        i = 0
        while i < len(ligne) or col in reports:
            # Colonne déjà occupée par une cellule fusionnée venue d'une ligne précédente
            if col in reports:
                texte, reste = reports[col]
                courante.append(texte)
                if reste > 1:
                    reports[col] = (texte, reste - 1)
                else:
                    del reports[col]
                col += 1
                continue
            texte, rowspan, colspan, _ = ligne[i]
            i += 1
            for _ in range(colspan):
                courante.append(texte)
                if rowspan > 1:
                    reports[col] = (texte, rowspan - 1)
                col += 1
        resultat.append(courante)
    return resultat


# --- Interprétation des tableaux de transferts -------------------------------------

def lire_date(texte):
    """Lit une date anglaise ("1 July 2026", "July 2026") et renvoie un objet date, ou None."""
    m = re.search(r"(?:(\d{1,2})\s+)?([A-Za-z]+)\s+(20\d{2})", texte or "")
    if not m or m.group(2).lower() not in MOIS:
        return None
    return date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1) or 1))


def nettoyer_nom(texte):
    """Retire les mentions entre parenthèses et les symboles ("Nom (loan)" -> "Nom")."""
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)|[†‡*]", "", texte or "")).strip()


def colonne(entetes, *mots):
    """Indice de la première colonne dont l'en-tête contient l'un des mots, ou None."""
    for i, entete in enumerate(entetes):
        if any(mot in entete for mot in mots):
            return i
    return None


def lire_tableaux(html, titre_page):
    """Extrait les transferts d'une page : liste de dictionnaires {joueur, club, date, type, source}."""
    analyseur = AnalyseurTableaux()
    analyseur.feed(html)
    transferts = []
    for tableau in analyseur.tableaux:
        if not tableau:
            continue
        # En-tête : première ligne dont les cellules sont des <th>
        entete_brut = next((l for l in tableau if all(c[3] for c in l)), None)
        if entete_brut is None:
            continue
        entetes = [c[0].lower() for c in entete_brut]
        i_joueur = colonne(entetes, "player", "name")
        i_vers = colonne(entetes, "moving to", "transferred to", "destination", "to")
        i_fin = colonne(entetes, "end")
        i_date = colonne(entetes, "start", "date")
        # Sans joueur ni destination, ce n'est pas un tableau de transferts
        if i_joueur is None or i_vers is None or i_date is None:
            continue
        est_pret = i_fin is not None
        lignes = developper([l for l in tableau if not all(c[3] for c in l)])
        for cellules in lignes:
            if max(i_joueur, i_vers, i_date) >= len(cellules):
                continue
            joueur, club = nettoyer_nom(cellules[i_joueur]), nettoyer_nom(cellules[i_vers])
            jour = lire_date(cellules[i_date])
            if not joueur or club.lower() in SANS_CLUB or jour is None or jour.year != ANNEE:
                continue
            # Prêt déjà terminé : le joueur est revenu dans son club, on ne l'ajoute pas
            if est_pret and i_fin < len(cellules):
                fin = lire_date(cellules[i_fin])
                if fin is not None and fin < date.today():
                    continue
            transferts.append({"joueur": joueur, "club": club, "annee": jour.year, "date": jour.isoformat(),
                               "type": "prêt" if est_pret else "transfert", "source": titre_page})
    return transferts


# --- Téléchargement -----------------------------------------------------------------

def telecharger_page(titre):
    """Renvoie le HTML d'une page Wikipédia (API), ou None si la page n'existe pas."""
    url = ("https://en.wikipedia.org/w/api.php?action=parse&prop=text&format=json&formatversion=2&redirects=1&page="
           + urllib.parse.quote(titre))
    requete = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            donnees = json.loads(reponse.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as erreur:
        print(f"    Erreur réseau ou réponse illisible pour {titre} : {erreur}")
        return None
    # L'API répond par une clé "error" quand la page n'existe pas
    if "error" in donnees:
        return None
    return donnees["parse"]["text"]


def noms_de_la_base():
    """Ensemble des noms de joueurs normalisés présents dans joueurs_brut.json (vide si le fichier manque)."""
    if not os.path.exists(FICHIER_DONNEES):
        return set()
    with open(FICHIER_DONNEES, encoding="utf-8") as f:
        base = json.load(f)
    return {d.normaliser(fiche["nom"] or "") for fiche in base["joueurs"].values()}


# --- Programme principal ------------------------------------------------------------

def main():
    """Télécharge les pages, extrait les transferts et écrit transferts_importes.json."""
    base = noms_de_la_base() if FILTRER_SUR_BASE else set()
    if FILTRER_SUR_BASE and not base:
        print("joueurs_brut.json introuvable : lance d'abord telecharger_transfermarkt.py (ou mets FILTRER_SUR_BASE = False).")
        return
    tous = []
    for pays, titres in PAGES.items():
        print(f"{pays} :")
        html, titre_trouve = None, None
        for titre in titres:
            html = telecharger_page(titre)
            if html:
                titre_trouve = titre
                break
        if not html:
            print("    page introuvable sur Wikipédia (ignorée)")
            continue
        transferts = lire_tableaux(html, titre_trouve)
        gardes = [t for t in transferts if not FILTRER_SUR_BASE or d.normaliser(t["joueur"]) in base]
        print(f"    {len(transferts)} transferts lus en {ANNEE}, {len(gardes)} concernent des joueurs de ta base")
        tous += gardes
        time.sleep(1.0)
    # Chronologie, puis suppression des doublons (même joueur, même club)
    tous.sort(key=lambda t: t["date"])
    vus, uniques = set(), []
    for t in tous:
        cle = (d.normaliser(t["joueur"]), d.cle_club(t["club"]))
        if cle not in vus:
            vus.add(cle)
            uniques.append(t)
    with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
        json.dump(uniques, f, ensure_ascii=False, indent=1)
    print(f"\n{len(uniques)} transferts écrits dans {FICHIER_SORTIE}")
    print("Relance le jeu (ou verifier_joueurs.py) pour les appliquer.")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
