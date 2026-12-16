# -*- coding: utf-8 -*-
"""
Corrige les doublons de clubs à la source : remplace les clubs « wd:Q... » par leur numéro Transfermarkt.

Pourquoi : les carrières complétées avec Wikidata ont longtemps cherché le numéro Transfermarkt d'un club avec la
mauvaise propriété (P2450 au lieu de P7223). Résultat : chaque club vu par Wikidata restait un club à part ("wd:Q9616"),
en double du même club venu de Transfermarkt (numéro "631" pour Chelsea).

Ce script répare ta base EXISTANTE, sans tout retélécharger :
  1. il garde une copie de sécurité (joueurs_brut.avant_correction.json) ;
  2. il demande à Wikidata le numéro Transfermarkt de chaque club « wd:Q... » (par lots) ;
  3. il remplace partout cet identifiant par le numéro Transfermarkt, puis retire les passages devenus identiques.
Il peut être relancé sans risque. Il faut Internet. Seule la bibliothèque standard de Python est utilisée.
(Les scripts telecharger_transfermarkt.py, completer_carrieres.py et mise_a_jour_wikidata.py utilisent maintenant
la bonne propriété : une base reconstruite n'a plus ce problème.)
"""

# --- Importations -------------------------------------------------------------------

import json  # Lecture / écriture de joueurs_brut.json
import os  # Chemins de fichiers
import shutil  # Copie de sécurité
import time  # Pause entre deux lots de requêtes

import collecte_wikidata as wikidata  # Fonction d'interrogation de Wikidata déjà utilisée par les autres scripts

# --- Réglages -----------------------------------------------------------------------

TAILLE_LOT = 150  # Nombre de clubs interrogés par requête
PAUSE = 1.0  # Pause (en secondes) entre deux requêtes, par politesse envers Wikidata

DOSSIER = os.path.dirname(os.path.abspath(__file__))  # Dossier du script
FICHIER = os.path.join(DOSSIER, "joueurs_brut.json")  # La base à corriger
SAUVEGARDE = os.path.join(DOSSIER, "joueurs_brut.avant_correction.json")  # Copie de sécurité


def interroger_lot(identifiants):
    """Demande à Wikidata le numéro Transfermarkt (P7223) d'un lot de clubs "Q123..." ; renvoie {"Q123": ["631", ...]}."""
    valeurs = " ".join(f"wd:{q}" for q in identifiants)
    requete = f"SELECT ?club ?tm WHERE {{ VALUES ?club {{ {valeurs} }} ?club wdt:P7223 ?tm . }}"
    resultat = {}
    for ligne in wikidata.interroger(requete):
        # L'identifiant Wikidata est la fin de l'URL de l'entité ; le numéro Transfermarkt est un texte de chiffres
        qid = ligne["club"]["value"].rsplit("/", 1)[-1]
        numero = ligne["tm"]["value"].strip()
        if numero.isdigit():
            resultat.setdefault(qid, []).append(numero)
    return resultat


def choisir_numero(numeros, clubs):
    """Choisit le numéro Transfermarkt d'un club : celui déjà présent dans la base s'il n'y en a qu'un, sinon le premier."""
    connus = [n for n in numeros if n in clubs]
    return connus[0] if len(connus) == 1 else numeros[0]


def corriger(base, interroger=interroger_lot):
    """Remplace dans `base` les clubs "wd:Q..." par leur numéro Transfermarkt ; renvoie un bilan.

    interroger : fonction qui renvoie {"Q123": ["631"]} pour une liste de "Q123" (remplaçable pour les tests)."""
    clubs = base["clubs"]
    # Tous les clubs "wd:Q..." (dans la liste des clubs et dans les carrières)
    wd = {c for c in clubs if str(c).startswith("wd:")}
    for fiche in base["joueurs"].values():
        wd |= {p[0] for p in fiche["carriere"] if str(p[0]).startswith("wd:")}
    qids = sorted(c[3:] for c in wd)
    print(f"{len(wd)} clubs identifiés par Wikidata à vérifier.")
    # Interrogation de Wikidata par lots
    trouves = {}
    for debut in range(0, len(qids), TAILLE_LOT):
        lot = qids[debut:debut + TAILLE_LOT]
        trouves.update(interroger(lot))
        print(f"    {min(debut + TAILLE_LOT, len(qids))}/{len(qids)} clubs interrogés, {len(trouves)} avec un numéro Transfermarkt")
        time.sleep(PAUSE)
    # Table de remplacement : "wd:Q9616" -> "631"
    remplacement = {f"wd:{q}": choisir_numero(numeros, clubs) for q, numeros in trouves.items()}
    # Remplacement dans les carrières, puis suppression des passages devenus identiques
    modifies = supprimes = 0
    for fiche in base["joueurs"].values():
        vus, nouvelle = set(), []
        for passage in fiche["carriere"]:
            if passage[0] in remplacement:
                passage[0] = remplacement[passage[0]]
                modifies += 1
            cle = (passage[0], passage[1], passage[2])
            if cle in vus:
                supprimes += 1
                continue
            vus.add(cle)
            nouvelle.append(passage)
        fiche["carriere"] = nouvelle
    # Liste des clubs : le numéro Transfermarkt garde, si besoin, le nom Wikidata ; l'ancien identifiant disparaît
    for ancien, nouveau in remplacement.items():
        nom = clubs.pop(ancien, None)
        if nouveau not in clubs and nom:
            clubs[nouveau] = nom
    return {"clubs_corriges": len(remplacement), "clubs_sans_numero": len(wd) - len(remplacement),
            "passages_modifies": modifies, "passages_supprimes": supprimes}


def main():
    """Lit la base, la corrige (après copie de sécurité) et l'écrit."""
    if not os.path.exists(FICHIER):
        print("joueurs_brut.json introuvable : lance d'abord telecharger_transfermarkt.py.")
        return
    # Copie de sécurité, une seule fois (elle garde la toute première version)
    if not os.path.exists(SAUVEGARDE):
        shutil.copyfile(FICHIER, SAUVEGARDE)
        print(f"Copie de sécurité : {SAUVEGARDE}")
    with open(FICHIER, encoding="utf-8") as f:
        base = json.load(f)
    bilan = corriger(base)
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False)
    print("\nBilan :", bilan)
    print("Relance le jeu (accueil.py) : le premier lancement reconstruit le cache. "
          "Pour revenir en arrière, recopie joueurs_brut.avant_correction.json par-dessus joueurs_brut.json.")


# Point d'entrée : main() ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    main()
