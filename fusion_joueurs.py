# -*- coding: utf-8 -*-
"""
Fusion des joueurs en double (le même joueur présent deux fois dans la base, sous deux écritures).

Exemple : « Mohammed Kudus » et « Mohamed Kudus », nés le même jour, sont le même joueur.

Règles (décidées avec Paul) :
  1. Fusion AUTOMATIQUE seulement si les deux fiches ont la MÊME date de naissance ET un nom « très proche » :
       - mêmes mots une fois les accents retirés (Mbappé = Mbappe) ;
       - prénom écrit autrement (Mohammed = Mohamed = Muhammad, lettres doublées, « h » muet) ;
       - deuxième prénom ou deuxième nom en plus d'un côté (Ricardo Quaresma = Ricardo Andrade Quaresma).
  2. Les jumeaux ne sont JAMAIS fusionnés automatiquement : même nom de famille et même date de naissance, mais
     prénoms vraiment différents (Halil et Hamit Altintop, Jurriën et Quinten Timber).
  3. Les cas douteux (noms qui se ressemblent sans être « très proches ») ne sont pas fusionnés : ils sont listés
     pour que tu décides, avec rapport_doublons_joueurs.py.
  4. Tes décisions sont dans fusions_joueurs.json et l'emportent toujours :
       {"identifiant à supprimer": "identifiant à garder"}  -> fusionne les deux fiches ;
       {"identifiant": "identifiant"}                       -> ce joueur n'est jamais fusionné automatiquement.
  5. Fiche gardée : celle de Transfermarkt (identifiant sans « wd: »), sinon la plus célèbre. Son nom est conservé
     et les clubs des deux fiches sont réunis (Kudus récupère ainsi « Right to Dream »).

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -----------------------------------------------------------------

import difflib  # Mesure de ressemblance entre deux textes (pour repérer les cas douteux)
import json  # Lecture du fichier fusions_joueurs.json
import os  # Test d'existence du fichier
import unicodedata  # Suppression des accents

# --- Paramètres -------------------------------------------------------------------

# Version des règles : à changer à chaque modification de ce fichier, pour que le cache du jeu soit refait
VERSION_FUSION = "2026-12-18-a"

# Ressemblance minimale (0 à 1) de deux noms pour qu'une paire non fusionnée soit listée comme « douteuse »
SEUIL_DOUTEUX = 0.8

# Écritures connues d'un même prénom : chaque variante -> forme de référence
# (seulement des prénoms qui s'écrivent de plusieurs façons dans les bases de données de football)
PRENOMS_VARIANTES = {
    # Mohammed et toutes ses transcriptions
    "mohammed": "mohamed", "mohamed": "mohamed", "mohammad": "mohamed", "mohamad": "mohamed", "muhammad": "mohamed",
    "muhammed": "mohamed", "mouhamed": "mohamed", "mouhamadou": "mohamed", "mohamadou": "mohamed", "mamadou": "mamadou",
    # Ahmed
    "ahmed": "ahmed", "ahmad": "ahmed", "ahmet": "ahmed",
    # Youssef
    "youssef": "youssef", "yousef": "youssef", "yusuf": "youssef", "youssouf": "youssef", "yussuf": "youssef",
    # Abdel / Abdul
    "abdel": "abdel", "abdul": "abdel", "abdoul": "abdel",
    # Prénoms d'Europe de l'Est souvent transcrits de deux façons
    "aleksandr": "alexandre", "alexander": "alexandre", "aleksander": "alexandre", "oleksandr": "alexandre",
    "aleksey": "alexis", "alexey": "alexis", "aleksei": "alexis", "oleksiy": "alexis",
    "sergey": "serge", "sergei": "serge", "serhiy": "serge", "sergiy": "serge",
    "yuriy": "youri", "yuri": "youri", "yury": "youri",
    "dmitriy": "dmitri", "dmitri": "dmitri", "dmitry": "dmitri",
}


# --- Outils sur les noms ----------------------------------------------------------

def normaliser(texte):
    """Met un nom en minuscules, sans accents, sans tirets, points ni apostrophes (même idée que donnees.normaliser)."""
    # Décompose les lettres accentuées (é -> e + accent)
    decompose = unicodedata.normalize("NFD", texte or "")
    # Retire les accents (caractères de catégorie "Mn")
    sans_accents = "".join(c for c in decompose if unicodedata.category(c) != "Mn")
    # Minuscules ; ß devient ss ; tirets, points et apostrophes deviennent des espaces
    texte = sans_accents.lower().replace("ß", "ss")
    for signe in "-.'’":
        texte = texte.replace(signe, " ")
    # Espaces multiples réduits à un seul, espaces du début et de la fin retirés
    return " ".join(texte.split())


def forme_mot(mot):
    """Forme « de référence » d'un mot du nom, qui ignore les petites différences d'écriture.

    Ex. : mohammed -> mohamed ; muhammad -> mohamed ; mbappe -> mbape ; thierry -> tiery."""
    # Prénom connu : on prend directement sa forme de référence
    if mot in PRENOMS_VARIANTES:
        return PRENOMS_VARIANTES[mot]
    # Sinon : on retire les « h » (souvent muets : Mohamed / Moamed, Thierry / Tierry)
    sans_h = mot.replace("h", "") or mot
    # Puis on réduit les lettres doublées à une seule (Mohammed / Mohamed, Mbappe / Mbape)
    reduit = ""
    for lettre in sans_h:
        # On n'ajoute la lettre que si elle est différente de la précédente (les chiffres sont toujours gardés :
        # « 11 » ne doit pas devenir « 1 »)
        if not reduit or reduit[-1] != lettre or not lettre.isalpha():
            reduit += lettre
    # Mot transformé
    return reduit


def mots_du_nom(nom):
    """Liste des formes de référence des mots d'un nom (dans l'ordre)."""
    # Le nom normalisé est découpé en mots, puis chaque mot est transformé
    return [forme_mot(mot) for mot in normaliser(nom).split()]


def proches(mot_a, mot_b):
    """Vrai si deux mots s'écrivent presque pareil (une ou deux lettres de différence)."""
    # Ressemblance des deux mots, de 0 (rien à voir) à 1 (identiques)
    return difflib.SequenceMatcher(None, mot_a, mot_b).ratio() >= SEUIL_DOUTEUX


def comparer_noms(nom_a, nom_b):
    """Compare deux noms de joueurs nés le même jour.

    Renvoie "sur" (même joueur, fusion automatique), "jumeaux" (même famille, prénoms différents : jamais fusionnés
    automatiquement), "douteux" (ressemblance à vérifier à la main) ou None (deux joueurs différents)."""
    # Formes de référence des mots des deux noms
    mots_a = mots_du_nom(nom_a)
    mots_b = mots_du_nom(nom_b)
    # Nom vide d'un côté : impossible de conclure
    if not mots_a or not mots_b:
        return None
    # Cas 1 : exactement les mêmes mots (accents, lettres doublées, Mohammed/Mohamed...) -> même joueur
    if mots_a == mots_b:
        return "sur"
    # Cas 2 : mêmes premier et dernier mots, et tous les mots du nom court se retrouvent dans le nom long
    #         (Ricardo Quaresma / Ricardo Andrade Quaresma) -> même joueur
    # Mots du nom le plus court et du nom le plus long
    nom_court, nom_long = sorted((mots_a, mots_b), key=len)
    if (len(nom_court) >= 2 and nom_court[0] == nom_long[0] and nom_court[-1] == nom_long[-1]
            and set(nom_court) <= set(nom_long)):
        return "sur"
    # Ressemblance globale des deux noms normalisés (0 = rien à voir, 1 = identiques)
    ressemblance = difflib.SequenceMatcher(None, " ".join(mots_a), " ".join(mots_b)).ratio()
    # Même nom de famille et un prénom qui commence comme l'autre (Dani / Daniel : diminutif ?) : à vérifier à la main
    if (len(mots_a) >= 2 and len(mots_b) >= 2 and mots_a[-1] == mots_b[-1]
            and (mots_a[0].startswith(mots_b[0]) or mots_b[0].startswith(mots_a[0]))):
        return "douteux"
    # Même nom de famille (dernier mot) mais premiers prénoms différents : sans doute des frères jumeaux
    if len(mots_a) >= 2 and len(mots_b) >= 2 and mots_a[-1] == mots_b[-1] and mots_a[0] != mots_b[0]:
        # Listés seulement s'ils se ressemblent assez (sinon la liste serait encombrée de vrais jumeaux évidents)
        return "jumeaux" if ressemblance >= SEUIL_DOUTEUX else None
    # Tous les mots d'un nom se retrouvent dans l'autre (Ronaldinho / Ronaldinho Gaucho) : à vérifier à la main
    if set(nom_court) <= set(nom_long):
        return "douteux"
    # Prénoms proches ET noms de famille proches (faute de frappe probable) : à vérifier à la main.
    # Il faut les deux : « Isak Dahlqvist » et « Isaak Davies » ont des prénoms proches mais sont deux joueurs différents.
    if (proches(mots_a[0], mots_b[0]) and proches(mots_a[-1], mots_b[-1])
            and ressemblance >= SEUIL_DOUTEUX):
        return "douteux"
    # Sinon : deux joueurs différents
    return None


# --- Lecture de tes décisions -----------------------------------------------------

def lire_decisions(chemin):
    """Lit fusions_joueurs.json ; renvoie (fusions {à supprimer: à garder}, refus {identifiants jamais fusionnés})."""
    # Fichier absent : aucune décision
    if not chemin or not os.path.exists(chemin):
        return {}, set()
    try:
        # Lecture du fichier JSON
        with open(chemin, encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError):
        # Fichier illisible (faute de frappe dans le JSON...) : on fait comme s'il était vide
        return {}, set()
    # Le fichier doit contenir un dictionnaire ; sinon on l'ignore
    if not isinstance(brut, dict):
        return {}, set()
    fusions = {}  # identifiant à supprimer -> identifiant à garder
    refus = set()  # identifiants à ne jamais fusionner automatiquement
    # Parcours de chaque ligne du fichier
    for supprime, garde in brut.items():
        # Les identifiants sont toujours manipulés sous forme de texte (dans la base aussi)
        supprime, garde = str(supprime), str(garde)
        # Même identifiant des deux côtés : refus de fusion
        if supprime == garde:
            refus.add(supprime)
        else:
            # Sinon : fusion demandée
            fusions[supprime] = garde
    # Les deux résultats
    return fusions, refus


# --- Choix et fusion des fiches ----------------------------------------------------

def choisir_garde(joueurs, ids):
    """Parmi des identifiants du même joueur, renvoie celui dont on garde la fiche.

    Priorité : fiche Transfermarkt (identifiant sans « wd: »), puis la plus célèbre (champ "liens"),
    puis le plus petit identifiant (pour que le résultat soit toujours le même)."""
    return min(ids, key=lambda i: (i.startswith("wd:"), -(joueurs[i].get("liens") or 0), i))


def fusionner_fiches(garde, autre):
    """Ajoute à la fiche « garde » ce que la fiche « autre » a en plus (modifie « garde » sur place)."""
    # Date de naissance : celle de la fiche gardée, ou celle de l'autre si elle manque
    if not garde.get("naissance") and autre.get("naissance"):
        garde["naissance"] = autre["naissance"]
    # Notoriété : la plus grande des deux (le joueur reste aussi bien classé dans les suggestions)
    garde["liens"] = max(garde.get("liens") or 0, autre.get("liens") or 0)
    # Passages déjà présents dans la fiche gardée : (club, année de début)
    deja = {(passage[0], passage[1]) for passage in garde["carriere"]}
    # Clubs déjà présents dans la fiche gardée (pour les passages sans date)
    clubs_deja = {passage[0] for passage in garde["carriere"]}
    # Ajout des passages de l'autre fiche qui manquent
    for passage in autre.get("carriere", []):
        # Même club et même année de début : passage déjà connu
        if (passage[0], passage[1]) in deja:
            continue
        # Passage sans date dans un club déjà présent : il n'apporte rien
        if passage[1] is None and passage[0] in clubs_deja:
            continue
        # Nouveau passage (ex. « Right to Dream » pour Kudus) : copié dans la fiche gardée
        garde["carriere"].append(list(passage))
        # On le retient pour ne pas l'ajouter deux fois
        deja.add((passage[0], passage[1]))
        clubs_deja.add(passage[0])
    # Les éventuels doublons de séjours (même club sous deux identifiants) sont regroupés plus tard,
    # à l'affichage, par donnees.carriere_affichee


# --- Recherche des doublons ---------------------------------------------------------

def chercher_paires(joueurs):
    """Repère les paires de joueurs nés le même jour aux noms proches.

    Renvoie une liste de (verdict, identifiant 1, identifiant 2) où verdict vaut "sur", "jumeaux" ou "douteux"."""
    # Regroupement des joueurs par date de naissance complète (AAAA-MM-JJ) : on ne compare que les joueurs du
    # même groupe, ce qui évite de comparer les 50 000 joueurs deux à deux (beaucoup trop long)
    par_naissance = {}
    for qid, fiche in joueurs.items():
        # Date de naissance de la fiche
        date = fiche.get("naissance") or ""
        # Date inconnue ou incomplète (année seule) : pas de fusion automatique possible
        if len(date) != 10:
            continue
        # Ajout du joueur dans le groupe de sa date
        par_naissance.setdefault(date, []).append(qid)
    paires = []  # Résultat
    # Parcours de chaque groupe de joueurs nés le même jour (ordre trié : résultat toujours identique)
    for date in sorted(par_naissance):
        # Identifiants du groupe, triés
        ids = sorted(par_naissance[date])
        # Comparaison de chaque joueur avec les suivants du groupe
        for i, id_a in enumerate(ids):
            for id_b in ids[i + 1:]:
                # Verdict de la comparaison des deux noms
                verdict = comparer_noms(joueurs[id_a]["nom"], joueurs[id_b]["nom"])
                # Paire retenue si les noms se ressemblent
                if verdict:
                    paires.append((verdict, id_a, id_b))
    # Toutes les paires trouvées
    return paires


def _racine(parent, qid):
    """Remonte la chaîne des fusions jusqu'à l'identifiant gardé (structure « union-find »)."""
    # On suit les liens « fusionné dans » jusqu'à un identifiant qui n'est fusionné dans personne
    vus = set()  # Protection contre une boucle dans tes décisions (A -> B et B -> A)
    while parent.get(qid, qid) != qid and qid not in vus:
        vus.add(qid)
        qid = parent[qid]
    # Identifiant final
    return qid


def fusionner_doublons(joueurs, chemin_decisions=None):
    """Fusionne les joueurs en double dans le dictionnaire « joueurs » (modifié sur place).

    Renvoie un résumé : {"fusionnes": nombre, "details": [(gardé, nom gardé, supprimé, nom supprimé, raison)],
                         "douteux": [(verdict, id 1, nom 1, id 2, nom 2, naissance)]}."""
    # Tes décisions (fusions forcées et refus)
    fusions_manuelles, refus = lire_decisions(chemin_decisions)
    # Paires repérées automatiquement
    paires = chercher_paires(joueurs)

    # Groupes à fusionner : chaque identifiant pointe vers celui qui le remplace (union-find)
    parent = {}
    raisons = {}  # identifiant supprimé -> raison de la fusion (pour le rapport)

    def relier(id_a, id_b, raison):
        """Met les deux identifiants dans le même groupe ; la fiche gardée est choisie par choisir_garde."""
        # Identifiants gardés actuels des deux groupes
        racine_a, racine_b = _racine(parent, id_a), _racine(parent, id_b)
        # Déjà dans le même groupe : rien à faire
        if racine_a == racine_b:
            return
        # Fiche gardée pour le groupe réuni
        garde = choisir_garde(joueurs, [racine_a, racine_b])
        # L'autre racine est rattachée à la fiche gardée
        supprime = racine_b if garde == racine_a else racine_a
        parent[supprime] = garde
        # On note pourquoi (affiché dans le rapport)
        raisons[supprime] = raison

    # 1. Tes fusions manuelles d'abord (elles l'emportent toujours)
    for supprime, garde in fusions_manuelles.items():
        # Les deux identifiants doivent exister dans la base (sinon la ligne est ignorée)
        if supprime in joueurs and garde in joueurs:
            # Racines actuelles
            racine_s, racine_g = _racine(parent, supprime), _racine(parent, garde)
            # On force l'identifiant que TU as choisi de garder (pas de choisir_garde ici)
            if racine_s != racine_g:
                parent[racine_s] = racine_g
                raisons[racine_s] = "ta décision (fusions_joueurs.json)"

    douteux = []  # Paires à vérifier à la main
    # 2. Fusions automatiques sûres, sauf si l'un des deux joueurs est protégé par un refus
    for verdict, id_a, id_b in paires:
        # Paire déjà réunie par tes décisions : rien à signaler
        if _racine(parent, id_a) == _racine(parent, id_b):
            continue
        # Fusion sûre et aucun des deux joueurs refusé : fusion automatique
        if verdict == "sur" and id_a not in refus and id_b not in refus:
            relier(id_a, id_b, "même date de naissance et nom très proche")
        # Paire refusée par toi : on n'en parle plus
        elif id_a in refus or id_b in refus:
            continue
        else:
            # Cas douteux ou jumeaux : listé pour décision à la main
            douteux.append((verdict, id_a, joueurs[id_a]["nom"], id_b, joueurs[id_b]["nom"],
                            joueurs[id_a].get("naissance", "")))

    details = []  # Fusions réalisées (pour le rapport)
    # 3. Application : chaque fiche supprimée est versée dans sa fiche gardée, puis retirée de la base
    #    (tri : résultat toujours identique d'un lancement à l'autre)
    for supprime in sorted(parent):
        # Fiche gardée finale (au bout de la chaîne)
        garde = _racine(parent, supprime)
        # Sécurité : un identifiant ne peut pas être fusionné dans lui-même
        if garde == supprime or supprime not in joueurs:
            continue
        # Copie des clubs et informations manquantes
        fusionner_fiches(joueurs[garde], joueurs[supprime])
        # Mémorisation pour le rapport, AVANT de retirer la fiche
        details.append((garde, joueurs[garde]["nom"], supprime, joueurs[supprime]["nom"], raisons.get(supprime, "")))
    # Retrait des fiches supprimées (après coup, pour que les chaînes A -> B -> C fonctionnent)
    for garde, _, supprime, _, _ in details:
        joueurs.pop(supprime, None)

    # Résumé de l'étape
    return {"fusionnes": len(details), "details": details, "douteux": douteux}
