# -*- coding: utf-8 -*-
"""
Module de données partagé par le jeu (mercatrace.py) et l'interface de test (interface_joueurs.py).

Il s'occupe de :
  - la mise à jour automatique du fichier joueurs_brut.json depuis GitHub ;
  - le chargement du fichier et la construction des index de recherche (joueurs ET clubs) ;
  - la recherche avec suggestions (début de mot, puis tolérance aux fautes de frappe) ;

Seule la bibliothèque standard de Python est utilisée.
"""

# --- Importations -----------------------------------------------------------------

import collections  # Compteur (collections.Counter) : nombre de joueurs passés par chaque club
import difflib  # Mesure de ressemblance entre textes (tolérance aux fautes de frappe)
import functools  # Mémorisation des résultats des fonctions de normalisation (gain de temps)
import gzip  # Décompression du fichier joueurs.json.gz téléchargé
import hashlib  # Empreinte des fichiers pour savoir si le cache est encore valable
import html  # Décodage des entités HTML qui traînent dans certains noms (&amp;)
import json  # Lecture du fichier joueurs_brut.json
import os  # Construction des chemins de fichiers
import pickle  # Sauvegarde de l'index construit (cache de démarrage)
import re  # Expressions régulières (détection des équipes de jeunes)
import shutil  # Copie des fichiers modifiables au premier lancement du .exe
import sys  # Détecte si le jeu tourne en .exe (sys.frozen) ou en script Python
import unicodedata  # Suppression des accents pour comparer les noms
import urllib.error  # Erreurs de téléchargement (pas d'internet, serveur injoignable)
import urllib.request  # Téléchargement HTTP

import fusion_joueurs  # Fusion des joueurs en double (Mohammed Kudus / Mohamed Kudus)

# --- Paramètres -------------------------------------------------------------------

# Chemin du fichier de données : même dossier que ce script
# Deux dossiers :
#  - RESSOURCES : fichiers fournis avec le jeu, en lecture seule (alias_clubs.json, valeurs par défaut...) ;
#  - DOSSIER : fichiers créés ou modifiés (base, cache, tes fusions...), qui doivent survivre d'un lancement à l'autre.
# En script Python (Thonny), c'est le même dossier : celui de ce fichier, comme avant.
# En .exe (PyInstaller), les ressources sont décompressées dans un dossier temporaire effacé à la fermeture
# (sys._MEIPASS) : les données vont donc dans "Mercatrace_donnees", à côté du .exe.
if getattr(sys, "frozen", False):
    RESSOURCES = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    DOSSIER = os.path.join(os.path.dirname(sys.executable), "Mercatrace_donnees")
else:
    RESSOURCES = os.path.dirname(os.path.abspath(__file__))
    DOSSIER = RESSOURCES
# Crée le dossier des données s'il n'existe pas (premier lancement du .exe)
os.makedirs(DOSSIER, exist_ok=True)
# Premier lancement du .exe : copie les fichiers que tu peux modifier (fusions, transferts) depuis les ressources
for _nom in ("fusions_clubs.json", "fusions_joueurs.json", "transferts_recents.json"):
    if not os.path.exists(os.path.join(DOSSIER, _nom)) and os.path.exists(os.path.join(RESSOURCES, _nom)):
        shutil.copyfile(os.path.join(RESSOURCES, _nom), os.path.join(DOSSIER, _nom))

FICHIER_DONNEES = os.path.join(DOSSIER, "joueurs_brut.json")

# Adresse où le robot GitHub publie les données (remplace TON_PSEUDO et TON_DEPOT par ton
# pseudo GitHub et le nom de ton dépôt). Tant que TON_PSEUDO est présent, la mise à jour
# automatique est désactivée et seule la copie locale est utilisée.
URL_DONNEES = "https://github.com/TON_PSEUDO/TON_DEPOT/releases/download/data/"

# Fichier (facultatif) des fusions de clubs validées à la main : {"nom d'une variante": "nom retenu"}
FICHIER_FUSIONS = os.path.join(DOSSIER, "fusions_clubs.json")

# Fichier (facultatif) des transferts récents saisis à la main, pour les joueurs que les sources n'ont pas encore :
# [{"joueur": "Rodri", "club": "FC Barcelona", "annee": 2026}, ...] (champ facultatif : "naissance": "1996")
FICHIER_TRANSFERTS = os.path.join(DOSSIER, "transferts_recents.json")
# Liste des transferts récents FOURNIE AVEC LE JEU (celle du dépôt GitHub, rangée dans le .exe). En .exe, ta copie
# (FICHIER_TRANSFERTS, dans Mercatrace_donnees) n'est créée qu'au premier lancement et n'est plus jamais remplacée :
# sans cette liste fournie, les transferts ajoutés ensuite sur GitHub (Casemiro à l'Inter Miami...) n'arriveraient
# jamais dans le jeu. Dans Thonny, c'est le même fichier que FICHIER_TRANSFERTS (il n'est alors lu qu'une fois).
FICHIER_TRANSFERTS_FOURNIS = os.path.join(RESSOURCES, "transferts_recents.json")
# Tes décisions sur les joueurs en double (facultatif) : {"identifiant à supprimer": "identifiant à garder"}
# fusionne deux fiches ; {"identifiant": "identifiant"} empêche toute fusion automatique de ce joueur
FICHIER_FUSIONS_JOUEURS = os.path.join(DOSSIER, "fusions_joueurs.json")

# Fichier des transferts importés automatiquement depuis Wikipédia (écrit par importer_transferts_wikipedia.py) ;
# il est appliqué AVANT transferts_recents.json, qui garde le dernier mot.
FICHIER_TRANSFERTS_IMPORTES = os.path.join(DOSSIER, "transferts_importes.json")

# Fichier des fusions PROUVÉES, écrit par rapport_clubs.py (noms presque identiques dont plusieurs joueurs ont les
# mêmes années d'arrivée dans les deux). Il est appliqué d'abord ; tes fusions manuelles (fusions_clubs.json) ont
# toujours le dernier mot.
FICHIER_FUSIONS_AUTO = os.path.join(DOSSIER, "fusions_auto.json")

# Mots qu'on ignore pour reconnaître un même club (fusion automatique et sûre) : "FC" et "CF" sont de simples
# mentions "football club". Les autres mentions (AFC, AC, AS, SC...) ne sont PAS ignorées : elles peuvent
# désigner un autre club (FC Barcelona / Barcelona SC, Wimbledon / AFC Wimbledon). Elles figurent dans le rapport.
JETONS_GENERIQUES = {"fc", "cf"}

# True : une équipe de jeunes (U17, U19, Youth...) est rattachée à son club principal quand UN SEUL club
# principal correspond (Benfica U19 -> SL Benfica). Les cas ambigus ou sans club principal ne sont pas fusionnés.
FUSIONNER_EQUIPES_JEUNES = True

# Formules officielles longues ignorées pour reconnaître un club ("Real Madrid Club de Fútbol" = "Real Madrid").
# On n'ignore que ces formules complètes : "Athletic Club" garde son mot "club".
FORMULES_OFFICIELLES = [("club", "de", "futbol"), ("club", "de", "football"), ("football", "club"), ("futbol", "club"),
                        ("fussball", "club"), ("futebol", "clube", "do"), ("futebol", "clube"), ("de", "futbol"), ("fussball",)]

# Mentions juridiques et mots sans valeur pour reconnaître un club ("Eintracht Frankfurt e.V.", "Real Betis Balompié")
JETONS_JURIDIQUES = {"ev", "gmbh", "kgaa", "kg", "ag", "spa", "sad", "ltd", "plc", "srl", "sas", "nv", "bv", "balompie"}

# Mots de liaison retirés des noms de plus de deux mots ("Atlético de Madrid" = "Atlético Madrid")
MOTS_DE_LIAISON = {"de", "du", "da", "do", "di"}

# Sigles connus remplacés par le nom complet avant comparaison ("PSG Youth" = "Paris Saint-Germain Youth").
# Liste volontairement courte et sans ambiguïté ; complète-la au besoin.
SIGLES_CLUBS = {("psg",): ("paris", "saint", "germain"), ("paris", "sg"): ("paris", "saint", "germain"), ("man", "utd"): ("manchester", "united"),
                ("man", "united"): ("manchester", "united"), ("man", "city"): ("manchester", "city"),
                ("barca",): ("barcelona",), ("spurs",): ("tottenham", "hotspur"), ("wolves",): ("wolverhampton", "wanderers"),
                ("m", "gladbach"): ("monchengladbach",), ("mgladbach",): ("monchengladbach",),
                ("gladbach",): ("monchengladbach",),
                # Noms officiels (Wikidata) -> noms usuels (Transfermarkt)
                ("associazione", "calcio"): ("ac",), ("associazione", "sportiva"): ("as",), ("association", "sportive"): ("as",),
                ("societa", "sportiva", "calcio"): ("ssc",), ("internazionale", "milano"): ("inter", "milan"),
                ("sport", "lisboa", "e", "benfica"): ("sl", "benfica"), ("sport", "lisbon", "e", "benfica"): ("sl", "benfica"),
                ("sporting", "clube", "de", "portugal"): ("sporting", "cp"), ("sporting", "lisboa"): ("sporting", "cp"),
                ("sporting", "lisbon"): ("sporting", "cp"), ("real", "club", "deportivo"): ("rcd",),
                ("racing", "club", "de", "lens"): ("rc", "lens"), ("rasenballsport",): ("rb",), ("bvb",): ("borussia", "dortmund"),
                ("hsv",): ("hamburger", "sv"), ("s04",): ("schalke", "04")}

# Mots écrits de plusieurs façons pour un même club : ramenés à une seule forme (Bayern München = Bayern Munich)
SYNONYMES_MOTS = {"moskva": "moscow", "moskau": "moscow", "munchen": "munich", "muenchen": "munich", "koln": "cologne",
                  "nurnberg": "nuremberg", "nuernberg": "nuremberg", "lisboa": "lisbon", "praha": "prague", "wien": "vienna",
                  "beograd": "belgrade", "bucuresti": "bucharest", "kiev": "kyiv", "sankt": "saint", "st": "saint", "sint": "saint",
                  "dinamo": "dynamo", "olympiacos": "olympiakos", "nurn": "nuremberg", "nuern": "nuremberg", "munch": "munich",
                  "&": "and", "utd": "united", "athletico": "atletico", "lyonnais": "lyon"}

# Marqueurs d'une équipe de jeunes ou d'une équipe réserve, QUELLE QUE SOIT leur place dans le nom
# (U17, Youth, Juvenil, Primavera... ; Castilla, Jong, Reserves, Amateure, Mestalla, Promesas, Fabril...)
JETONS_JEUNES = re.compile(r"^(u\d{2}s?|sub\d{2}|o\d{2}|eds|futuro|beloften|iniciados|junioren|filial|youth|juvenil|juvenis|juvenile|juniores|primavera|academy|jeunes|cadete|"
                           r"cadetes|infantil|alevin|benjamin|giovanili|jugend|nachwuchs|espoirs|castilla|jong|reserves?|"
                           r"reserva|reservas|amateure|amateurs|mestalla|promesas|fabril)$")

# Marqueurs d'équipe réserve qui ne comptent QU'EN FIN de nom (II, B, C, 2... : "Dortmund II", "DORTM 2", "Real Madrid C")
# ("young", "youngs"... : "PSG Young" ; jamais en début de nom, donc "Young Boys" reste un club)
MARQUEURS_FINAUX = {"ii", "iii", "iv", "b", "c", "2", "3", "young", "youngs", "youngster", "youngsters",
                    # Abréviations de Transfermarkt : "Benfica Yth", "Arsenal Res.", "Valencia CF You", "Excelsior Jeugd"...
                    "yth", "yout", "yo", "you", "y", "yt", "jgd", "jg", "jug", "jeugd", "j", "jv", "cj", "gio", "res",
                    "acad", "acade", "aca", "form", "for", "fo", "and",
                    # Libellés de Wikidata (légendes) : "Anderlecht Futures" (réserve belge), "Galatasaray A2" (réserve turque)
                    "futures", "a2",
                    # "TNS Development" : réserve de The New Saints (pays de Galles)
                    "development",
                    # "Giorgione Jun.", "St. Pölten Jun." (Juniores, jeunes italiens et autrichiens), "Home Utd Reserv" (réserve)
                    "jun", "reserv"}

# Codes de catégorie d'âge en fin de nom : "Vizela Y17" (Youth 17), "Famalicão S15" (Sub 15)
MOTIF_CODE_JEUNES = re.compile(r"^[ys]\d{2}$")

# Mots qui suivent un marqueur et en font partie : "PSG Youth Team", "PSG Young Players"
# ("sector", "setor" : "Hellas Verona Youth Sector", secteur jeunes en anglais et en portugais)
COMPLEMENTS_MARQUEUR = {"team", "teams", "players", "squad", "side", "sector", "setor"}

# Mots qui suivent un "2" ou un "3" en milieu de nom SANS en faire une réserve : les dates ("Sportivo 2 de Mayo",
# "Club Atlético 3 de Febrero" : clubs paraguayens ; le "de" disparaît de la clé, d'où la liste des mois) et "3 Towns"
SUITES_DEUX_PAS_RESERVE = {"de", "of", "towns", "korriku", "mai",
                           # Mois en espagnol
                           "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                           "setiembre", "octubre", "noviembre", "diciembre",
                           # Mois en portugais
                           "janeiro", "fevereiro", "marco", "maio", "junho", "julho", "setembro", "outubro",
                           "novembro", "dezembro"}

# Clubs dont le "II" fait partie du VRAI nom : "Willem II Tilburg" (club néerlandais de 1re division, pas une réserve)
NOMS_AVEC_II = {"willem"}

# Équipes réserves connues dont le nom ne contient aucun marqueur : nom normalisé -> nom du club principal
ALIAS_EQUIPES_LIEES = {"barcelona atletic": "barcelona", "bilbao athletic": "athletic bilbao",
                       "atletico madrileno": "atletico madrid", "sevilla atletico": "sevilla", "celta fortuna": "celta vigo",
                       "betis deportivo": "real betis", "levante atletic": "levante", "elche ilicitano": "elche",
                       # "Atl." = Atlético (réserve) : trop ambigu comme marqueur seul ("Barrio Atl."), donc cité clé par clé
                       "barcelona atl": "barcelona", "las palmas atl": "las palmas", "sevilla atl": "sevilla",
                       # Écritures entre parenthèses des réserves danoises : "IfS (FCM II)" = réserve de FC Midtjylland
                       "ifs (fcm ii)": "midtjylland", "freja (rfc ii)": "randers", "kb (fck ii)": "københavn",
                       "fb (fcn ii)": "nordsjaelland",
                       # "AG U20" = équipe de jeunes de Rionegro Águilas (7 joueurs sur 8 y ont joué)
                       "u20": "rionegro aguilas",
                       # "Fabril" = club portugais (Fabril Barreiro) : ses équipes de jeunes sont regroupées sous "Fabril"
                       "fabril youth": "fabril", "fabril u17": "fabril", "fabril u15": "fabril",
                       # "Castilla CF" = ancien nom de la réserve du Real Madrid (libellé Wikidata des légendes des années 1970-80)
                       "castilla": "real madrid",
                       # Réserves russe et azerbaïdjanaise dont le club mère est écrit autrement ("AO FK Zenit Sankt-Peterburg",
                       # "Neftchi") : le nom seul ne permet pas de les retrouver
                       "zenit 2 s pb": "zenit saint peterburg", "neftchi 2 baku": "neftchi", "neft baku u19": "neftchi"}

# Même liste de marqueurs, pour retirer les mots d'un nom écrit normalement ("Rapid U19" -> "Rapid", "Dortmund II" -> "Dortmund")
MOTIF_JEUNES_TEXTE = re.compile(r"\b(?:[a-e][\s-](?=jugend|junioren)|u[\s-]?\d{2}s?|under[\s-]?\d{2}s?|onder[\s-]?\d{2}|o\d{2}|"
                                r"sub[\s-]?\d{2}|next gen|eds|futuro|beloften|iniciados|junioren|filial|youth|juvenil(?:\s+[abc]\b)?|"
                                r"juvenis|juvenile|juniores|primavera|academy|jeunes|cadetes?|infantil|alev[ií]n|benjamin|"
                                r"giovanili|jugend|nachwuchs|espoirs|castilla|jong|reserves?|reservas?|amateure|amateurs|"
                                r"mestalla|promesas|fabril|(?:elite\s+)?development\s+squad)\b", re.IGNORECASE)
MOTIF_FINAL_TEXTE = re.compile(r"(?:[\s-]+|(?<=\.)\s*)(?:(?:II|III|IV|B|C|2|3|Youngs?|Youngsters?|Yth|Yout|Yo|You|Y|Yt|Jgd|Jg|Jug|Jeugd|J|Jv|Cj|"
                               r"Gio|Res|Acad|Acade|Aca|Form|For|Fo|and|Futures|A2|Development|Jun|Reserv|Junior\s+Team|[YS]\d{2})\.?(?:\s+(?:Team|Teams|Players|Squad))?|Team|Teams|Sector|Setor)\s*$",
                               re.IGNORECASE)

# Réserve écrite au milieu du nom, avant la ville : "FC Spartak-2 Moscow", "FC Karpaty-3 Lviv" (tiret collé au nom),
# "FC Flora II Tallinn", "Astra II Giurgiu" (chiffre romain entre deux mots). Sert à retirer ce marqueur du nom affiché.
# (?<!Willem) : "Willem II Tilburg" est un vrai club, son "II" reste.
MOTIF_RESERVE_MILIEU = re.compile(
    # Forme 1, avec tiret : "Spartak-2 Moscow"
    r"(?<=\w)"  # juste après une lettre ou un chiffre du nom (sans la prendre dans le texte retiré)
    r"-(?:2|3|II|III)"  # le tiret puis 2, 3, II ou III (c'est ce morceau qui est retiré)
    r"(?=\s)"  # suivi d'un espace (la ville vient après) : "Club-2" seul en fin de nom est traité ailleurs
    r"|"  # OU
    # Forme 2, entre deux mots : "Flora II Tallinn", "KS 2 Samara"
    r"(?<!Willem)"  # pas après "Willem" (Willem II Tilburg)
    r"(?<=[^\W\d_])"  # juste après une lettre (pas un chiffre : "Paris 13 Atl." ne bouge pas)
    r" (?:2|3|II|III)"  # un espace puis 2, 3, II ou III (c'est ce morceau qui est retiré)
    r"(?= [^\W\d_])"  # suivi d'un espace et d'une lettre (un autre mot)
    r"(?! (?:de|of|towns|mai|mayo|maio|korriku)\b)",  # mais pas d'une date ou de "Towns" ("Sportivo 2 de Mayo")
    re.IGNORECASE)  # Majuscules et minuscules traitées pareil ("Ii", "iI"...)

# Version du module : affichée sur la page d'accueil, pour vérifier que c'est bien le bon fichier qui tourne
VERSION_DONNEES = "2026-12-26-a"

# Rapprochement des noms courts et des mentions (« Newcastle » = « Newcastle United », « Arsenal » = « AFC Arsenal ») :
# deux clubs sont fusionnés seulement si assez de joueurs ont le MÊME séjour dans les deux (arrivée et départ à 1 an près)
NOMS_MIN_SEJOURS = 3  # séjours identiques au moins ...
NOMS_MIN_PART = 0.3  # ... et au moins 30 % des joueurs du plus petit des deux clubs ;
NOMS_RATIO_CONFLITS = 2  # et deux fois plus de séjours identiques que de joueurs passés par les deux clubs à d'autres dates.

# Identification des clubs PAR LES JOUEURS (très prudente) : un club sans identifiant Transfermarkt est rattaché au club
# Transfermarkt dont il partage les mêmes séjours de joueurs (arrivée ET départ à 1 an près). Deux réglages au choix :
IDENT_MIN_SEJOURS = 5  # séjours identiques d'au moins 5 joueurs ...
IDENT_MIN_PART = 0.4  # ... qui représentent au moins 40 % des joueurs du club sans identifiant ;
IDENT_MIN_SEJOURS_FORT = 3  # ou, plus strict : au moins 3 séjours identiques ...
IDENT_MIN_PART_FORTE = 0.7  # ... qui représentent au moins 70 % de ses joueurs.
IDENT_RATIO_UNIQUE = 3  # Le meilleur candidat doit avoir au moins 3 fois plus de séjours communs que le suivant.

# Rapprochement par ORTHOGRAPHE PROCHE (dernier recours, pour les écritures très différentes qu'aucune règle de nom
# ne relie : ex. deux translittérations non prévues par SYNONYMES_MOTS). Seuil plus strict que pour les équipes de
# jeunes (SEUIL_RESSEMBLANCE_JEUNES) car il s'agit ici de deux clubs ADULTES, et la preuve exigée est plus forte que
# pour les noms courts (ORTHO_*) : une orthographe proche seule ne suffit JAMAIS, il faut aussi la preuve des joueurs.
ORTHO_SEUIL_RESSEMBLANCE = 0.88  # ressemblance minimale (0 à 1) des noms sans mentions
ORTHO_MIN_SEJOURS = 4  # séjours identiques d'au moins 4 joueurs ...
ORTHO_MIN_PART = 0.3  # ... et au moins 30 % des joueurs du plus petit des deux clubs ;
ORTHO_RATIO_CONFLITS = 3  # et 3 fois plus de séjours identiques que de joueurs passés par les deux clubs à d'autres dates.

# Mots qui désignent une équipe féminine (jamais rapprochée d'un club masculin)
MOTS_FEMININS = {"women", "womens", "woman", "frauen", "damen", "feminin", "feminine", "femenino", "femeni", "femminile",
                 "feminino", "ladies"}

# Nom court ambigu (« Inter » : Milan ou Miami) : il n'est PAS ambigu s'il est le nom d'un vrai club de Transfermarkt
# ayant au moins ce nombre de passages (« FC Barcelona » -> clé « barcelona », « Santos FC » -> clé « santos »)
NOMS_COURTS_VRAI_CLUB = 10

# Rattachement FORCÉ des équipes de jeunes et réserves restantes (choix de Paul : plus aucun club jeune ni réserve)
# Quand le nom ne suffit pas (« RM Castilla », « FCM Youth »), un club dont les initiales correspondent est aussi
# proposé, mais seulement s'il a au moins ce nombre de joueurs en commun avec l'équipe liée
JEUNES_PREUVE_INITIALES = 3

# Rattachement PAR LES JOUEURS d'une équipe liée que le nom seul ne relie à aucun club (« Din. Zagreb U19 »,
# « CABJ U20 », « Rennes B ») ou relie à un club sans aucun joueur en commun (« Hearts U18 » -> Hearts of Pine) :
# le club retenu doit avoir au moins JEUNES_PREUVE_MIN joueurs en commun avec l'équipe liée...
JEUNES_PREUVE_MIN = 4
# ... qui représentent au moins cette part des joueurs de l'équipe liée (0,2 = 20 %)...
JEUNES_PREUVE_PART = 0.2
# ... et son nom doit rester compatible (voir _nom_compatible) : sinon « Zeeburgia » (club formateur d'Amsterdam)
# serait rattaché à l'Ajax, où beaucoup de ses joueurs sont partis.

# Mots qui veulent dire « académie / école de foot » devant un nom (« AKA Salzb. », « Ak. Loko ») : ignorés quand on
# compare les noms, car ils ne disent rien du club mère
MOTS_ACADEMIE = {"aka", "ak", "akad", "akademie", "akademiya", "akademia", "sshor", "dyussh", "sdyushor"}

# Mots trop courants pour prouver un lien entre deux noms (« Bristol City » et « Bath City » n'ont rien à voir) :
# ignorés par le test « même début de mot » de _nom_compatible
MOTS_VAGUES_JEUNES = {"united", "utd", "city", "town", "athletic", "atletico", "atl", "real", "sporting", "sport", "club",
                      "union", "racing", "rovers", "wanderers", "rangers", "county", "royal", "stade", "deportivo",
                      "academica", "saint"}

# Ressemblance minimale (0 à 1) pour proposer un club principal dont l'orthographe diffère (Bayern München / Munich)
SEUIL_RESSEMBLANCE_JEUNES = 0.85

# Mentions officielles qui peuvent précéder ou suivre le nom d'un club (SL Benfica = Benfica) ; elles servent à
# retrouver le club principal d'une équipe de jeunes, jamais à fusionner deux clubs adultes
MENTIONS = {"afc", "sfc", "ac", "as", "sc", "cd", "ud", "sd", "ca", "ss", "us", "sk", "fk", "bk", "if", "ik", "sv", "sl",
            "vfl", "vfb", "tsg", "rcd", "rc", "ssc", "fsv", "kv", "rsc", "cs", "sp", "gd", "ssd", "asd",
            # "AO", "OAO", "ZAO", "PAO" : formes de société russes ("AO FK Zenit Sankt-Peterburg" = "Zenit")
            "ao", "oao", "zao", "pao"}

# Cache de démarrage : l'index construit est enregistré dans ce fichier, ce qui rend les lancements suivants presque
# instantanés. Il se refait tout seul dès qu'un fichier de données ou ce module change ; tu peux le supprimer sans risque.
FICHIER_CACHE = os.path.join(DOSSIER, "cache_index.pickle")

# Identification du programme lors des téléchargements
USER_AGENT = "MercatraceJeu/0.1 (projet etudiant BUT GEII; usage personnel)"

# Nombre maximum de suggestions affichées
NB_SUGGESTIONS = 15

# --- Données en mémoire (remplies au chargement) ----------------------------------
# On utilise des conteneurs "vides" qu'on remplit ensuite, ce qui évite le mot-clé global
# et permet à tous les modules de voir les mêmes données.

JOUEURS = {}  # Identifiant du joueur -> fiche {nom, naissance, liens, carriere}
CLUBS = {}  # Identifiant du club -> nom du club
INDEX = []  # Liste de (" nom normalisé", identifiant) triée du plus célèbre au moins célèbre
MOTS_PAR_LETTRE = {}  # Index des mots par première lettre (recherche tolérante)
ETAT_MAJ = {"texte": ""}  # Résultat de la dernière vérification de mise à jour
PROGRES = {"texte": ""}  # Étape en cours du chargement (affichée par l'interface pendant l'attente)
# Bilan de la résolution des noms courts ambigus : {"reaffectes": nombre de passages, "restants": {nom court: passages}}
RESUME_NOMS_COURTS = {"reaffectes": 0, "restants": {}, "candidats": {}}
# Équipes de jeunes ou réserves qu'on n'a pas pu rattacher à un club principal : retirées des jeux ("plus de clubs
# jeunes") ; clé de l'équipe -> nombre de joueurs concernés (listées par controle_doublons.py pour décision à la main)
PREMIERE_DIVISION = set()  # Identifiants des clubs de 1re division (5 grands championnats + Portugal), lus dans joueurs_brut.json
CLES_FACILES = set()  # Clés finales de ces clubs (après fusions) : clubs « faciles » du niveau Facile de Parcours mystère
JEUNES_MASQUES = {}
# Bilan du rattachement forcé : nombre d'équipes rattachées, et le détail (équipe, club mère, joueurs en commun, raison)
RESUME_JEUNES_FORCES = {"rattaches": 0, "details": []}
# Bilan de l'identification par les joueurs : {"fusionnes": nombre, "details": [(club sans identifiant, club retenu, séjours communs, joueurs)]}
RESUME_IDENTIFICATION = {"fusionnes": 0, "details": []}
# Bilan du rapprochement des noms courts et des mentions : {"fusionnes": nombre, "details": [(club retiré, club retenu, séjours identiques, joueurs communs)]}
RESUME_RACCOURCIS = {"fusionnes": 0, "details": []}
# Bilan du rapprochement par orthographe proche (dernier recours) : même forme que RESUME_RACCOURCIS
RESUME_ORTHOGRAPHE = {"fusionnes": 0, "details": []}
# Joueurs en double fusionnés au chargement (fusion_joueurs.py) et paires douteuses laissées à ta décision
RESUME_DOUBLONS_JOUEURS = {"fusionnes": 0, "details": [], "douteux": []}
RESUME_TRANSFERTS = {"appliques": 0, "deja_a_jour": 0, "introuvables": [],
                     "importes_appliques": 0, "importes_deja": 0}  # Bilan des transferts saisis et importés

# Index propres aux clubs. Un club est identifié par son nom normalisé (la "clé"), ce qui
# regroupe automatiquement les doublons d'identifiants venant de sources différentes.
NOMS_CLUBS = {}  # Clé du club -> nom à afficher
CLE_PAR_ID = {}  # Identifiant de club -> clé finale (après fusions et rattachements des équipes de jeunes)
CLUBS_PAR_JOUEUR = {}  # Identifiant du joueur -> ensemble des clés de ses clubs
JOUEURS_PAR_CLUB = {}  # Clé du club -> ensemble des identifiants de ses joueurs
INDEX_CLUBS = []  # Liste de (" clé", clé) triée du club le plus peuplé au moins peuplé


# --- Mise à jour automatique des données ------------------------------------------

def lire_texte_distant(url, delai):
    """Télécharge une petite adresse et renvoie son texte, sans espaces autour."""
    # Requête avec l'en-tête User-Agent
    requete = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # Ouvre l'adresse avec un délai maximum d'attente (en secondes)
    with urllib.request.urlopen(requete, timeout=delai) as reponse:
        # Lit la réponse et la décode en texte
        return reponse.read().decode("utf-8").strip()


def mettre_a_jour_donnees(url_base=URL_DONNEES, fichier=FICHIER_DONNEES):
    """Télécharge les données si une nouvelle version existe ; renvoie un court message d'état."""
    # Adresse non configurée : on ne tente rien
    if "TON_PSEUDO" in url_base:
        return "mise à jour automatique non configurée"
    # Fichier mémorisant la version des données déjà présentes sur ce PC
    fichier_version = fichier + ".version"
    try:
        # Étape 1 : lit la version publiée (petit fichier texte, téléchargement instantané)
        version_distante = lire_texte_distant(url_base + "version.txt", 15)
        # Version locale : contenu du fichier de version, ou vide s'il n'existe pas
        version_locale = ""
        if os.path.exists(fichier_version):
            with open(fichier_version, encoding="utf-8") as f:
                version_locale = f.read().strip()
        # Même version et fichier de données présent : rien à télécharger
        if version_distante == version_locale and os.path.exists(fichier):
            return "données à jour"
        # Étape 2 : télécharge les données compressées (délai maximum de 3 minutes)
        PROGRES["texte"] = "Téléchargement de la base à jour"
        requete = urllib.request.Request(url_base + "joueurs.json.gz", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(requete, timeout=180) as reponse:
            # Décompresse le contenu reçu
            contenu = gzip.decompress(reponse.read())
        # Écrit d'abord dans un fichier temporaire pour ne jamais abîmer l'ancien fichier
        with open(fichier + ".tmp", "wb") as f:
            f.write(contenu)
        # Remplace l'ancien fichier par le nouveau en une seule opération
        os.replace(fichier + ".tmp", fichier)
        # Étape 3 : index déjà construit par le robot (facultatif). S'il correspond à tes fichiers, le jeu s'ouvre
        # sans reconstruire l'index ; sinon il est simplement ignoré et l'index est reconstruit sur ton PC.
        PROGRES["texte"] = "Téléchargement de l'index prêt à l'emploi"
        try:
            requete = urllib.request.Request(url_base + "cache_index.pickle.gz", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(requete, timeout=180) as reponse:
                cache = gzip.decompress(reponse.read())
            with open(FICHIER_CACHE + ".tmp", "wb") as f:
                f.write(cache)
            os.replace(FICHIER_CACHE + ".tmp", FICHIER_CACHE)
        except (urllib.error.URLError, TimeoutError, OSError, EOFError):
            pass  # Pas d'index publié : il sera construit sur ce PC (environ 1 minute)
        # Mémorise la version téléchargée (en dernier : si quelque chose a échoué avant, on réessaiera)
        with open(fichier_version, "w", encoding="utf-8") as f:
            f.write(version_distante)
        return "données mises à jour"
    except (urllib.error.URLError, TimeoutError, OSError, EOFError):
        # Pas d'internet, serveur injoignable ou fichier invalide : on garde la copie locale
        return "hors ligne, copie locale utilisée"


def texte_statut():
    """Texte de la ligne de statut : nombre de joueurs et état de la mise à jour."""
    return f"{len(JOUEURS)} joueurs, {len(NOMS_CLUBS)} clubs ({ETAT_MAJ['texte']})"


# --- Normalisation et construction des index --------------------------------------

@functools.lru_cache(maxsize=400000)
def normaliser(texte):
    """Met un texte en minuscules, sans accents, sans tirets ni apostrophes."""
    # Décompose les lettres accentuées (é -> e + accent)
    decompose = unicodedata.normalize("NFD", texte)
    # Retire les accents (caractères de catégorie "Mn")
    sans_accents = "".join(c for c in decompose if unicodedata.category(c) != "Mn")
    # Minuscules ; tirets et apostrophes deviennent des espaces
    return sans_accents.lower().replace("ß", "ss").replace("-", " ").replace("'", " ").replace("’", " ").strip()


def _remplacer_suite(jetons, motif, remplacement):
    """Remplace dans la liste de jetons chaque suite identique à 'motif' par 'remplacement' (liste ou tuple)."""
    resultat = []
    i = 0
    n = len(motif)
    while i < len(jetons):
        # Suite trouvée à cet endroit : on la remplace
        if tuple(jetons[i:i + n]) == motif:
            resultat.extend(remplacement)
            i += n
        else:
            resultat.append(jetons[i])
            i += 1
    return resultat


@functools.lru_cache(maxsize=400000)
def _cle_base(nom):
    """Clé de base d'un club : nom normalisé, sans ponctuation, sans formules génériques, sigles développés.

    "Paris Saint-Germain", "Paris Saint Germain FC" et "PSG" donnent la même clé ;
    "Real Madrid" et "Real Madrid Club de Fútbol" aussi."""
    # Normalisation puis retrait de la ponctuation (F.C. devient FC)
    texte = normaliser(nom or "")
    # "1.FC Köln" et "1. FSV Mainz 05" : le "1." devant FC, FSV... est retiré (comme dans "FC Cologne")
    texte = re.sub(r"\b1\.\s*(fc|fsv|fk|sc|ffc)\b", r"\1", texte)
    # "GmbH & Co. KGaA" : forme juridique allemande retirée avant de découper en mots
    texte = re.sub(r"&\s*co\b\.?(\s*kgaa|\s*kg)?", " ", texte)
    # Marqueur d'équipe de jeunes collé après un point ("Utd.U21", "Kamen.Yth.") : on le sépare avant de retirer les points
    texte = re.sub(r"\.(?=(?:u\d{2}|yth|jgd|res|youth)\b)", " ", texte)
    texte = texte.replace(".", "").replace(",", " ")
    jetons = texte.split()
    # Sigles connus remplacés par le nom complet (PSG -> Paris Saint-Germain)
    for sigle, complet in SIGLES_CLUBS.items():
        jetons = _remplacer_suite(jetons, sigle, complet)
    # Mots écrits de plusieurs façons ramenés à une seule forme (München -> munich, St -> saint...)
    jetons = [SYNONYMES_MOTS.get(jeton, jeton) for jeton in jetons]
    # Formules officielles longues retirées (Club de Fútbol, Football Club...), sans jamais vider le nom
    for formule in FORMULES_OFFICIELLES:
        sans = _remplacer_suite(jetons, formule, ())
        if sans:
            jetons = sans
    # Mentions juridiques (e.V., GmbH, SAD...) retirées, sans jamais vider le nom
    jetons = [jeton for jeton in jetons if jeton not in JETONS_JURIDIQUES] or jetons
    # Mots de liaison (de, du, da...) retirés des noms de plus de deux mots
    if len(jetons) > 2:
        jetons = [jeton for jeton in jetons if jeton not in MOTS_DE_LIAISON] or jetons
    # "Club" en tête d'un nom ("Club Atlético de Madrid", "Club Brugge") retiré, sans jamais vider le nom
    if len(jetons) >= 2 and jetons[0] == "club":
        jetons = jetons[1:]
    # Mentions génériques FC et CF retirées
    jetons = [jeton for jeton in jetons if jeton not in JETONS_GENERIQUES]
    return " ".join(jetons) or texte


# Fichier des variantes de noms de clubs (fabriqué par construire_alias_clubs.py à partir de la base libre openfootball/clubs)
FICHIER_ALIAS = os.path.join(RESSOURCES, "alias_clubs.json")  # Fourni avec le jeu (lecture seule)

# Mots seuls trop courants pour servir de variante sûre (« United » seul n'est pas un club précis)
MOTS_TROP_COURANTS = {"united", "utd", "city", "town", "athletic", "atletico", "sporting", "real", "inter", "union",
                      "olympique", "dynamo", "spartak", "lokomotiv", "racing", "sport", "club", "borussia", "rapid",
                      "fortuna", "hertha", "rovers", "wanderers", "rangers", "albion", "county", "royal", "royale",
                      "stade", "deportivo", "sporting", "esporte", "juventude", "academica", "olimpia"}

ALIAS_CLE = {}  # Clé d'une variante connue -> clé du nom officiel ("man utd", "spurs"... -> "manchester united", "tottenham hotspur")


def _charger_alias():
    """Lit alias_clubs.json et remplit ALIAS_CLE, en écartant toute variante ambiguë.

    Une variante est écartée si elle désigne plusieurs clubs, si c'est le nom officiel d'un autre club, ou si c'est un
    mot seul trop courant. Sans le fichier, le jeu fonctionne comme avant (sans ce dictionnaire)."""
    ALIAS_CLE.clear()
    try:
        with open(FICHIER_ALIAS, encoding="utf-8") as f:
            clubs = json.load(f)
    except (OSError, ValueError):
        cle_club.cache_clear()
        return
    # Noms nettoyés : sans préfixe « ii) » ni étiquette de langue « [en] » ; les équipes de jeunes ou réserves sont écartées
    # (elles sont rattachées à leur club principal par ailleurs : un « Barcelona B » ne doit pas devenir une cible)
    propre = lambda texte: re.sub(r"\s*\[[a-z]{2,3}\]", "", re.sub(r"^\s*[ivx]+\)\s*", "", texte)).strip()
    clubs = [(propre(nom), [propre(v) for v in variantes]) for nom, variantes in clubs]
    clubs = [(nom, variantes) for nom, variantes in clubs if not est_equipe_jeunes_cle(_cle_base(nom))]
    # Clé de chaque nom officiel
    officiels = {_cle_base(nom) for nom, _ in clubs}
    # Pour chaque variante : le ou les clubs officiels qu'elle pourrait désigner
    propositions = {}
    for nom, variantes in clubs:
        cle_officielle = _cle_base(nom)
        for variante in variantes:
            cle_variante = _cle_base(variante)
            # Une variante qui est elle-même une équipe de jeunes ou une réserve est ignorée
            if est_equipe_jeunes_cle(cle_variante):
                continue
            mots = cle_variante.split()
            # Variante vide, identique au nom officiel, ou mot seul trop court ou trop courant : ignorée
            if not mots or cle_variante == cle_officielle or (len(mots) == 1 and (mots[0] in MOTS_TROP_COURANTS or len(mots[0]) < 4)):
                continue
            propositions.setdefault(cle_variante, set()).add(cle_officielle)
    for cle_variante, candidats in propositions.items():
        # Gardée seulement si elle ne désigne qu'un seul club et n'est pas le nom officiel d'un autre
        if len(candidats) == 1 and cle_variante not in officiels:
            ALIAS_CLE[cle_variante] = next(iter(candidats))
    # Les clés déjà calculées doivent être recalculées avec le dictionnaire
    cle_club.cache_clear()


@functools.lru_cache(maxsize=400000)
def cle_club(nom):
    """Clé d'un club : clé de base, puis variante connue ramenée au nom officiel (Man Utd, Spurs, Tottenham...).

    "Tottenham", "Spurs" et "Tottenham Hotspur Football Club" donnent la même clé ; sans variante connue, c'est la clé de base."""
    cle = _cle_base(nom)
    return ALIAS_CLE.get(cle, cle)



@functools.lru_cache(maxsize=400000)
def signature(cle):
    """Signature d'une clé : ses mots triés ("pumas unam" et "unam pumas" ont la même signature)."""
    return " ".join(sorted(cle.split()))


def calculer_equivalences(cles):
    """Fusionne les clés qui ont exactement les mêmes mots dans un ordre différent (UNAM Pumas / Pumas UNAM).

    Renvoie {clé: clé représentative} pour les clés concernées."""
    groupes = {}
    for cle in cles:
        groupes.setdefault(signature(cle), []).append(cle)
    equivalences = {}
    for groupe in groupes.values():
        if len(groupe) >= 2:
            # Représentant : la clé la plus courte (à égalité, l'ordre alphabétique)
            representant = min(groupe, key=lambda c: (len(c), c))
            for cle in groupe:
                equivalences[cle] = representant
    return equivalences


def regrouper_cles(cles, proteges=(), joueurs_par_cle=None, regrouper_orphelins=True):
    """Regroupe les clés de clubs : mots dans un autre ordre, puis équipes de jeunes rattachées au club principal.

    Renvoie (correspondance, ambigus, orphelins) ; correspondance = {clé d'origine: clé finale}."""
    cles = set(cles)
    equivalences = calculer_equivalences(cles)
    finales = {equivalences.get(c, c) for c in cles}
    # Joueurs de chaque clé finale (les clés fusionnées par l'ordre des mots mettent leurs joueurs en commun)
    joueurs_finaux = {}
    for cle in cles:
        joueurs_finaux.setdefault(equivalences.get(cle, cle), set()).update((joueurs_par_cle or {}).get(cle, ()))
    # Rattachement des équipes de jeunes (désactivable)
    if FUSIONNER_EQUIPES_JEUNES:
        rattaches, ambigus, orphelins = calculer_rattachements(finales, proteges, joueurs_finaux, regrouper_orphelins)
    else:
        rattaches, ambigus, orphelins = {}, {}, []
    correspondance = {}
    for cle in cles:
        finale = equivalences.get(cle, cle)
        correspondance[cle] = rattaches.get(finale, finale)
    return correspondance, ambigus, orphelins


@functools.lru_cache(maxsize=400000)
def retirer_jeunes(cle):
    """Retire d'une clé de club les marqueurs d'équipe de jeunes ou de réserve ("benfica u19" -> "benfica",
    "dortm 2" -> "dortm", "jong ajax" -> "ajax")."""
    # Équipes réserves connues dont le nom ne contient aucun marqueur
    if cle in ALIAS_EQUIPES_LIEES:
        return ALIAS_EQUIPES_LIEES[cle]
    jetons = cle.split()
    gardes = []
    a_retire = False  # Un marqueur a déjà été retiré du nom
    i = 0
    while i < len(jetons):
        jeton = jetons[i]
        retire = True
        # Marqueur simple (u19, youth, juvenil, primavera, castilla, jong...)
        if JETONS_JEUNES.match(jeton):
            i += 1
        # Marqueur en deux mots : "u 19", "under 21", "sub 20"
        elif jeton in ("u", "under", "sub", "onder") and i + 1 < len(jetons) and re.fullmatch(r"\d{2}s?", jetons[i + 1]):
            i += 2
        # Lettre de catégorie devant "Jugend" : "A-Jugend", "B-Jugend" (jeunes allemands)
        elif len(jeton) == 1 and jeton in "abcde" and i + 1 < len(jetons) and jetons[i + 1] in ("jugend", "junioren", "juniores"):
            i += 1
            retire = False
        # "Next Gen" (Juventus Next Gen)
        elif jeton == "next" and i + 1 < len(jetons) and jetons[i + 1] == "gen":
            i += 2
        # "Development Squad" ou "Development Team" (Manchester City Elite Development Squad, réserve anglaise)
        elif jeton == "development" and i + 1 < len(jetons) and jetons[i + 1] in ("squad", "team"):
            # Le mot "elite" juste avant fait partie du marqueur : on le retire de ce qui a déjà été gardé
            if gardes and gardes[-1] == "elite":
                gardes.pop()
            # On saute les deux mots "development squad"
            i += 2
        # "2", "3", "II" ou "III" au MILIEU du nom, après un mot et avant un autre : "spartak 2 moscow" (FC Spartak-2 Moscow),
        # "flora ii tallinn" (FC Flora II Tallinn). Pas avant "de", "mayo"... ("Sportivo 2 de Mayo" est un vrai club),
        # ni après "willem" ("Willem II Tilburg" est un vrai club)
        elif (jeton in ("2", "3", "ii", "iii") and gardes and gardes[-1].isalpha() and gardes[-1] not in NOMS_AVEC_II
              and i + 1 < len(jetons) and jetons[i + 1] not in SUITES_DEUX_PAS_RESERVE):
            i += 1
        else:
            gardes.append(jeton)
            i += 1
            retire = False
        # Lettre isolée qui suit un marqueur ("barcelona juvenil a") : elle fait partie du marqueur
        if retire and i < len(jetons) and jetons[i] in ("a", "b", "c"):
            i += 1
        a_retire = a_retire or retire
    # Marqueurs de réserve en FIN de nom : II, III, B, C, 2, 3, Young... (jamais si le nom se réduirait à ce marqueur),
    # et le mot qui les complète ("Youth Team", "Young Players")
    while len(gardes) > 1:
        dernier = gardes[-1]
        # "Bayern Munich Junior Team" : « Junior Team » (deux mots) est un marqueur
        if dernier == "team" and len(gardes) > 2 and gardes[-2] in ("junior", "juniors"):
            gardes.pop()
            gardes.pop()
            a_retire = True
        # "willem ii" : le "II" fait partie du vrai nom (Willem II Tilburg), on ne le retire pas
        elif dernier == "ii" and gardes[-2] in NOMS_AVEC_II:
            break
        # "al jun" : "Jun." est ici le début d'un nom arabe ("Masafi Al-Jun." = Al-Junoob), pas « Juniores »
        elif dernier == "jun" and gardes[-2] == "al":
            break
        elif dernier in MARQUEURS_FINAUX or MOTIF_CODE_JEUNES.match(dernier):
            gardes.pop()
            a_retire = True
        elif dernier in COMPLEMENTS_MARQUEUR and len(gardes) > 2 and (a_retire or gardes[-2] in MARQUEURS_FINAUX):
            gardes.pop()
        else:
            break
    return " ".join(gardes)


def nom_sans_jeunes(nom):
    """Nom d'une équipe liée sans ses marqueurs, en gardant accents et majuscules ("Rapid U19" -> "Rapid")."""
    # "FC Spartak-2 Moscow" -> "FC Spartak Moscow" : on retire le "-2" collé au nom (réserve à la russe)
    sans = MOTIF_RESERVE_MILIEU.sub("", nom or "")
    # Marqueurs placés n'importe où (U19, Youth, Primavera, Reserves...) remplacés par un espace
    sans = MOTIF_JEUNES_TEXTE.sub(" ", sans)
    sans = re.sub(r"\s+", " ", sans).strip(" -")
    # Nom entièrement fait de marqueurs ("Fabril Youth" : Fabril est ici un vrai club) : on garde le premier mot
    mots_nom = (nom or "").split()
    if not sans and len(mots_nom) >= 2 and not re.sub(r"\s+", " ", MOTIF_JEUNES_TEXTE.sub(" ", " ".join(mots_nom[1:]))).strip(" -"):
        return mots_nom[0]
    # Marqueur final (II, B, 2...) retiré une fois, sans vider le nom
    reduit = MOTIF_FINAL_TEXTE.sub("", sans).strip(" -")
    # Garde-fou 1 : le "C" de "F.C." n'est pas un marqueur d'équipe C ("Arsenal F.C." ne doit pas devenir "Arsenal F.")
    # Cas repéré : le nom avant cette étape finit par un sigle à points ("F.C.", "A.C") ET le nom réduit finit par
    # une lettre seule suivie d'un point ("Arsenal F.") : c'est le sigle qui a été coupé, on revient au nom d'avant.
    # (\s? : le sigle peut aussi être écrit avec une espace, "Al-Ittifaq F. C.")
    if re.search(r"\b[A-Za-z]\.$", reduit) and re.search(r"\b[A-Za-z]\.\s?[A-Za-z]\.?$", sans):
        reduit = sans
    # Garde-fou 2 : "Willem II U19" -> "Willem II" et pas "Willem" (le "II" fait partie du vrai nom du club)
    if re.search(r"\bWillem$", reduit, re.IGNORECASE):
        reduit = sans
    # Garde-fou 3 : "Masafi Al-Jun." garde son nom ("Al-Jun." est un nom arabe abrégé, pas « Juniores »)
    if re.search(r"\bAl$", reduit, re.IGNORECASE):
        reduit = sans
    return reduit or sans or (nom or "")


@functools.lru_cache(maxsize=400000)
def est_equipe_jeunes_cle(cle):
    """Vrai si la clé désigne une équipe de jeunes ou une équipe réserve (et pas un club dont le nom ne serait que
    des marqueurs)."""
    base = retirer_jeunes(cle)
    return base != cle and base != ""


@functools.lru_cache(maxsize=400000)
def cle_sans_mentions(cle):
    """Clé sans les mentions officielles (SL, AC, AS, SC...) : "sl benfica" -> "benfica"."""
    return " ".join(j for j in cle.split() if j not in MENTIONS) or cle


def _choisir_par_preuves(jeune, candidats, joueurs_par_cle):
    """Choisit, parmi des clubs principaux possibles, celui que les joueurs de l'équipe liée ont rejoint.

    Renvoie (choix ou None, candidats triés du plus au moins probable).
    Règle : un seul candidat avec au moins 1 joueur en commun ; sinon, le meilleur candidat doit avoir au moins
    2 joueurs en commun et 3 fois plus que le suivant."""
    if not candidats:
        return None, []
    joueurs_jeunes = (joueurs_par_cle or {}).get(jeune, set())
    partages = sorted(((len(joueurs_jeunes & (joueurs_par_cle or {}).get(a, set())), a) for a in candidats),
                      key=lambda couple: (-couple[0], couple[1]))
    tries = [a for _, a in partages]
    meilleur = partages[0][0]
    suivant = partages[1][0] if len(partages) > 1 else 0
    if len(partages) == 1:
        return (partages[0][1] if meilleur >= 1 else None), tries
    return (partages[0][1] if meilleur >= 2 and meilleur >= 3 * suivant else None), tries


def _orthographe_proche(texte_a, texte_b, modele=None):
    """Vrai si deux noms ont une ressemblance d'au moins SEUIL_RESSEMBLANCE_JEUNES.

    Deux calculs rapides écartent d'abord les noms trop différents ; la mesure exacte n'est faite que pour les autres.
    modele : SequenceMatcher déjà préparé avec texte_a (évite de le recalculer pour chaque comparaison)."""
    if modele is None:
        modele = difflib.SequenceMatcher(None, "", texte_a)
    modele.set_seq1(texte_b)
    # Bornes supérieures de la ressemblance : si elles sont déjà trop basses, inutile d'aller plus loin
    if modele.real_quick_ratio() < SEUIL_RESSEMBLANCE_JEUNES or modele.quick_ratio() < SEUIL_RESSEMBLANCE_JEUNES:
        return False
    return difflib.SequenceMatcher(None, texte_a, texte_b).ratio() >= SEUIL_RESSEMBLANCE_JEUNES


def _correspond_abrege(mots_base, mots_club):
    """Vrai si chaque mot de la base est le DÉBUT d'un mot du club, dans l'ordre ("dortm" -> "borussia dortmund").

    Un mot abrégé seul doit avoir au moins 3 lettres ; dans un nom de deux mots ou plus, les initiales et débuts courts
    sont admis ("B. Dortmund" -> "borussia dortmund", "R. Madrid" -> "real madrid") : la preuve par les joueurs
    décide ensuite."""
    i = 0
    minimum = 1 if len(mots_base) >= 2 else 3
    for mot in mots_base:
        while i < len(mots_club) and not (mots_club[i] == mot or (len(mot) >= minimum and mots_club[i].startswith(mot))):
            i += 1
        if i >= len(mots_club):
            return False
        i += 1
    return True


def _preparer_adultes(adultes):
    """Classe les clubs principaux dans des "tiroirs" (par premier mot, signature...) pour des recherches rapides."""
    sm_adulte = {a: cle_sans_mentions(a) for a in adultes}  # clé sans mentions de chaque club principal
    tiroirs = {"sm": sm_adulte, "signature": {}, "sans_mentions": {}, "premier_sm": {}, "premier": {}, "dernier": {},
               "prefixe3": {}, "lettre": {}}
    for a in adultes:
        sm = sm_adulte[a]
        mots = sm.split()
        tiroirs["signature"].setdefault(signature(a), []).append(a)
        tiroirs["sans_mentions"].setdefault(signature(sm), []).append(a)
        tiroirs["premier_sm"].setdefault(mots[0], []).append(a)
        tiroirs["premier"].setdefault(mots[0], []).append(a)
        tiroirs["dernier"].setdefault(mots[-1], []).append(a)
        # Pour les noms abrégés : clubs classés par les 3 premières lettres de chacun de leurs mots
        for mot in set(mots):
            tiroirs["prefixe3"].setdefault(mot[:3], set()).add(a)
            tiroirs["lettre"].setdefault(mot[0], set()).add(a)
    return tiroirs


def _candidats_abreges(sm_base, tiroirs):
    """Clubs principaux dont les mots COMMENCENT par les mots abrégés de la base (dortm -> Borussia Dortmund)."""
    mots_base = sm_base.split()
    if not mots_base:
        return []
    sm_adulte = tiroirs["sm"]
    # Premier mot de 3 lettres ou plus : tiroir des 3 premières lettres ; sinon (initiale), tiroir de la première lettre
    if len(mots_base[0]) >= 3:
        pistes = tiroirs["prefixe3"].get(mots_base[0][:3], ())
    elif len(mots_base) >= 2:
        pistes = tiroirs["lettre"].get(mots_base[0][0], ())
    else:
        return []
    return sorted(a for a in pistes if _correspond_abrege(mots_base, sm_adulte[a].split()))


def candidats_parents(cle_jeune, adultes, tiroirs=None):
    """Clubs principaux POSSIBLES d'une équipe liée, sans exiger de preuve (pour proposer à la main) :
    nom identique, à une mention près, nom abrégé ou orthographe proche. Renvoie une liste de clés."""
    tiroirs = tiroirs or _preparer_adultes(adultes)
    base = retirer_jeunes(cle_jeune)
    sm_base = cle_sans_mentions(base)
    trouves = list(tiroirs["signature"].get(signature(base), []))
    trouves += tiroirs["sans_mentions"].get(signature(sm_base), [])
    trouves += _candidats_abreges(sm_base, tiroirs)
    mots = sm_base.split() or [""]
    modele = difflib.SequenceMatcher(None, "", sm_base)
    trouves += [a for a in tiroirs["premier"].get(mots[0], []) + tiroirs["dernier"].get(mots[-1], [])
                if _orthographe_proche(sm_base, tiroirs["sm"][a], modele)]
    return list(dict.fromkeys(trouves))


def calculer_rattachements(cles, proteges=(), joueurs_par_cle=None, regrouper_orphelins=True):
    """Cherche le club principal de chaque équipe de jeunes ou réserve.

    Renvoie (rattaches, ambigus, orphelins) :
      rattaches : {clé de l'équipe liée: clé du club principal} quand un club principal est TRÈS SÛR
                  (nom identique, nom à une mention près, ou preuve par les joueurs en commun) ;
      ambigus   : {clé de l'équipe liée: [clés des clubs principaux possibles]} (rien n'est fusionné) ;
      orphelins : clés des équipes liées sans club principal trouvé.
    joueurs_par_cle : {clé: ensemble de joueurs}, pour la preuve (Inter U19 -> Inter Milan et pas Inter Miami).
    regrouper_orphelins : si Faux, les équipes sans club principal sont laissées telles quelles (c'est ensuite
                  rattacher_au_plus_probable qui décide, avec la preuve des joueurs et des initiales).

    Les clubs principaux sont classés une seule fois dans des "tiroirs" : chaque équipe liée ne consulte que son
    tiroir au lieu de reparcourir tous les clubs.
    """
    cles = set(cles)
    adultes = {c for c in cles if not est_equipe_jeunes_cle(c)}
    tiroirs = _preparer_adultes(adultes)
    sm_adulte = tiroirs["sm"]
    # Pour chaque joueur, les clubs où il a joué : permet de trouver vite les clubs qui partagent des joueurs
    cles_par_joueur = {}
    for cle_j, joueurs in (joueurs_par_cle or {}).items():
        for qid in joueurs:
            cles_par_joueur.setdefault(qid, set()).add(cle_j)
    rattaches, ambigus, orphelins = {}, {}, []
    for c in sorted(cles - adultes):
        # Rattachement refusé par l'utilisateur (fusions_clubs.json)
        if c in proteges:
            continue
        base = retirer_jeunes(c)
        # 1) Un club principal dont le nom est exactement la base (mots dans le même ordre ou non)
        exacts = tiroirs["signature"].get(signature(base), [])
        if len(exacts) == 1:
            rattaches[c] = exacts[0]
            continue
        # 2) Sinon, un club principal dont le nom ne diffère que par une mention (SL Benfica pour Benfica)
        sm_base = cle_sans_mentions(base)
        candidats = exacts or tiroirs["sans_mentions"].get(signature(sm_base), [])
        if len(candidats) == 1:
            rattaches[c] = candidats[0]
            continue
        # 3) Sinon, les clubs principaux dont le nom COMMENCE par la base (Inter U19 -> Inter Milan, Inter Miami)
        #    ou dont les mots commencent par la base abrégée (DORTM 2 -> Borussia Dortmund) :
        #    on départage par les joueurs qui ont joué dans l'équipe liée puis dans le club principal
        sans_base = sm_base + " "
        mots_base = sans_base.split()
        larges = candidats or [a for a in tiroirs["premier_sm"].get(mots_base[0], [])
                               if (sm_adulte[a] + " ").startswith(sans_base)]
        abreges = _candidats_abreges(sm_base, tiroirs)
        larges = list(dict.fromkeys(list(larges) + abreges))
        choix, tries = _choisir_par_preuves(c, larges, joueurs_par_cle)
        if choix:
            rattaches[c] = choix
            continue
        if larges:
            ambigus[c] = tries[:8]
            continue
        # 4) Sinon, un club principal dont l'orthographe est proche (Bayern München U19 -> Bayern Munich),
        #    retenu seulement avec la preuve des joueurs. On ne compare d'abord qu'aux clubs principaux qui
        #    ont au moins un joueur en commun avec l'équipe liée (seuls ceux-là peuvent être retenus).
        voisins = set()
        for qid in (joueurs_par_cle or {}).get(c, ()):
            voisins |= cles_par_joueur.get(qid, set())
        proches = sorted(a for a in voisins & adultes if _orthographe_proche(sm_base, sm_adulte[a]))
        # Un seul club avec preuve : on vérifie qu'aucun AUTRE club principal ne lui ressemble autant (sinon c'est
        # ambigu, comme si tous les clubs ressemblants avaient été comparés)
        if len(proches) == 1:
            modele = difflib.SequenceMatcher(None, "", sm_base)
            autre = next((a for a in tiroirs["premier"].get(mots_base[0], []) + tiroirs["dernier"].get(mots_base[-1], [])
                          if a != proches[0] and _orthographe_proche(sm_base, sm_adulte[a], modele)), None)
            if autre:
                proches.append(autre)
        choix, tries = _choisir_par_preuves(c, proches, joueurs_par_cle)
        if choix:
            rattaches[c] = choix
            continue
        if proches:
            ambigus[c] = tries[:8]
            continue
        # Sans preuve : existe-t-il au moins un club principal d'orthographe proche ? (arrêt au premier trouvé)
        modele = difflib.SequenceMatcher(None, "", sm_base)
        trouve = next((a for a in tiroirs["premier"].get(mots_base[0], []) + tiroirs["dernier"].get(mots_base[-1], [])
                       if _orthographe_proche(sm_base, sm_adulte[a], modele)), None)
        if trouve:
            ambigus[c] = [trouve]
        else:
            orphelins.append(c)
    # 5) Équipes liées sans aucun club principal : celles de même base sont regroupées entre elles
    #    (Rapid U17 et Rapid II deviennent un seul club "Rapid"), au lieu de rester éparpillées
    if regrouper_orphelins:
        for c in orphelins:
            rattaches[c] = retirer_jeunes(c)
    return rattaches, ambigus, orphelins


def cles_protegees():
    """Clés des équipes que l'utilisateur ne veut PAS rattacher (lignes {"X": "X"} de fusions_clubs.json)."""
    if not os.path.exists(FICHIER_FUSIONS):
        return set()
    try:
        with open(FICHIER_FUSIONS, encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError):
        return set()
    # Une ligne dont le nom retenu est le nom lui-même = refus de rattachement
    return {cle_club(v) for v, retenu in brut.items() if isinstance(retenu, str) and cle_club(retenu) == cle_club(v)}


def lire_fusions(chemin):
    """Lit un fichier de fusions et renvoie {clé de la variante: nom retenu} (vide si absent ou illisible)."""
    if not os.path.exists(chemin):
        return {}
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError):
        return {}
    # On ignore les lignes mal formées
    return {cle_club(variante): retenu for variante, retenu in brut.items() if isinstance(retenu, str)}


def table_fusions():
    """Table complète des fusions : automatiques d'abord, puis manuelles (qui l'emportent), chaînes résolues."""
    table = lire_fusions(FICHIER_FUSIONS_AUTO)
    table.update(lire_fusions(FICHIER_FUSIONS))
    # Résolution des chaînes : A -> B et B -> C devient A -> C (avec protection contre les boucles)
    for cle, retenu in list(table.items()):
        vus = {cle}
        while cle_club(retenu) in table and cle_club(retenu) not in vus and table[cle_club(retenu)] != retenu:
            vus.add(cle_club(retenu))
            retenu = table[cle_club(retenu)]
        table[cle] = retenu
    return table


def appliquer_fusions():
    """Renomme les clubs listés dans les fichiers de fusions ; renvoie le nombre de clubs renommés."""
    fusions = table_fusions()
    if not fusions:
        return 0
    renommes = 0
    # Renomme chaque club concerné (les clubs renommés auront ensuite la même clé que le nom retenu)
    for club_id, nom in list(CLUBS.items()):
        retenu = fusions.get(cle_club(nom))
        if retenu and retenu != nom:
            CLUBS[club_id] = retenu
            renommes += 1
    return renommes


def _lire_liste_json(chemin):
    """Lit un fichier JSON qui contient une liste ; renvoie [] s'il est absent ou illisible."""
    if not os.path.exists(chemin):
        return []
    try:
        with open(chemin, encoding="utf-8") as f:
            liste = json.load(f)
    except (OSError, ValueError):
        return []
    return liste if isinstance(liste, list) else []


def _compter_joueurs_par_cle():
    """Nombre de joueurs passés par chaque club, compté par clé de club (un joueur compte une fois par club).

    Sert à départager plusieurs clubs possibles pour un nom saisi à la main : le club le plus peuplé est le plus connu."""
    # Compteur {clé du club: nombre de joueurs}
    compte = collections.Counter()
    # Parcours de toutes les fiches de joueurs
    for fiche in JOUEURS.values():
        # Ensemble des clés des clubs de ce joueur (un ensemble : un retour au même club ne compte pas deux fois)
        cles = {cle_club(CLUBS.get(passage[0], "")) for passage in fiche["carriere"]}
        # Chaque club de ce joueur gagne un joueur
        compte.update(cles)
    return compte


def _club_par_abreviation(cle, clubs_par_cle, joueurs_par_cle):
    """Club EXISTANT désigné par un nom court ou abrégé saisi à la main ; renvoie son identifiant, ou None.

    Exemple : "Inter Miami CF" (clé "inter miami") désigne "Club Internacional de Fútbol Miami" (clé
    "internacional miami") : chaque mot saisi est le DÉBUT d'un mot du club, dans l'ordre ("inter" -> "internacional").
    Les équipes de jeunes / réserves et les clubs déjà créés à la main ne sont jamais choisis.
    Si plusieurs clubs conviennent, le plus peuplé n'est gardé que s'il a au moins 5 joueurs et 3 fois plus que le
    suivant ; sinon aucun club n'est choisi (un nouveau club sera créé, comme avant)."""
    # Mots saisis, sans les mentions officielles (FC, CF, AC...)
    mots = cle_sans_mentions(cle).split()
    # Nom vide : rien à chercher
    if not mots:
        return None
    # Liste des clubs possibles : (nombre de joueurs, identifiant du club)
    candidats = []
    # Parcours de tous les clubs connus (une entrée par clé)
    for cle_existante, club_id in clubs_par_cle.items():
        # Équipe de jeunes / réserve ou club créé à la main : jamais retenu
        if est_equipe_jeunes_cle(cle_existante) or str(club_id).startswith("manuel:"):
            continue
        # Chaque mot saisi doit être le début d'un mot du club, dans le même ordre
        if _correspond_abrege(mots, cle_sans_mentions(cle_existante).split()):
            candidats.append((joueurs_par_cle.get(cle_existante, 0), club_id))
    # Aucun club ne correspond : None
    if not candidats:
        return None
    # Tri du plus peuplé au moins peuplé
    candidats.sort(key=lambda couple: -couple[0])
    # Nombre de joueurs du meilleur club et du suivant (0 s'il n'y a qu'un candidat)
    meilleur = candidats[0][0]
    suivant = candidats[1][0] if len(candidats) > 1 else 0
    # Un seul candidat, ou un candidat nettement plus peuplé que les autres : c'est lui
    if len(candidats) == 1 or (meilleur >= 5 and meilleur >= 3 * suivant):
        return candidats[0][1]
    # Cas douteux : aucun club choisi
    return None


def _appliquer_liste_transferts(liste, importe):
    """Ajoute à chaque joueur de la liste son nouveau club (sans doublon) ; importe=True pour la liste automatique.

    Pour la liste saisie à la main, les joueurs non retrouvés sont signalés ; pour la liste importée, on les ignore."""
    # Joueurs retrouvés par nom normalisé
    par_nom = {}
    for qid, fiche in JOUEURS.items():
        par_nom.setdefault(normaliser(fiche["nom"] or ""), []).append(qid)
    # Clubs existants retrouvés par clé exacte, puis par clé sans mentions si un seul club correspond
    clubs_par_cle = {}
    clubs_sans_mentions = {}
    for club_id, nom in CLUBS.items():
        cle = cle_club(nom)
        if cle not in clubs_par_cle:
            clubs_par_cle[cle] = club_id
            clubs_sans_mentions.setdefault(signature(cle_sans_mentions(cle)), []).append(club_id)
    # Nombre de joueurs par club, calculé seulement si un nom de club n'est pas reconnu directement (c'est rare)
    joueurs_par_cle = None
    cle_resultat = "importes_appliques" if importe else "appliques"
    cle_deja = "importes_deja" if importe else "deja_a_jour"
    for entree in liste:
        nom, club, annee = entree.get("joueur", ""), entree.get("club", ""), str(entree.get("annee", ""))
        candidats = par_nom.get(normaliser(nom), [])
        # Année de naissance facultative pour départager des homonymes
        if entree.get("naissance"):
            candidats = [q for q in candidats if JOUEURS[q]["naissance"].startswith(str(entree["naissance"]))]
        if not candidats or not club:
            if not importe:
                RESUME_TRANSFERTS["introuvables"].append(nom)
            continue
        # Le joueur le plus coté si plusieurs portent ce nom
        qid = max(candidats, key=lambda q: JOUEURS[q]["liens"])
        carriere = JOUEURS[qid]["carriere"]
        cle = cle_club(club)
        # Déjà à jour : le dernier passage est dans ce club
        if carriere and cle_club(CLUBS.get(carriere[-1][0], "")) == cle:
            RESUME_TRANSFERTS[cle_deja] += 1
            continue
        # Club connu (nom exact, ou à une mention près comme AFC/SFC), sinon nouveau club créé
        club_id = clubs_par_cle.get(cle)
        if club_id is None:
            proches = clubs_sans_mentions.get(signature(cle_sans_mentions(cle)), [])
            club_id = proches[0] if len(proches) == 1 else None
        # Nom court ou abrégé ("Inter Miami CF" -> "Club Internacional de Fútbol Miami") : club existant le plus probable.
        # Sans cette étape, un club « Inter Miami CF » à part était créé, avec Casemiro tout seul dedans : taper
        # « Inter Miami » proposait d'abord le vrai club (celui de Messi), où Casemiro n'était pas.
        if club_id is None:
            # Comptage des joueurs par club, fait une seule fois pour toute la liste
            if joueurs_par_cle is None:
                joueurs_par_cle = _compter_joueurs_par_cle()
            club_id = _club_par_abreviation(cle, clubs_par_cle, joueurs_par_cle)
        if club_id is None:
            club_id = "manuel:" + cle
            CLUBS[club_id] = club
            clubs_par_cle[cle] = club_id
            clubs_sans_mentions.setdefault(signature(cle_sans_mentions(cle)), []).append(club_id)
        # Le passage encore ouvert se termine l'année du transfert, puis on ajoute le nouveau club
        if carriere and carriere[-1][2] is None:
            carriere[-1][2] = annee or None
        carriere.append([club_id, annee or None, None])
        RESUME_TRANSFERTS[cle_resultat] += 1


def appliquer_transferts_manuels():
    """Applique les transferts importés (Wikipédia) puis ceux saisis à la main (qui ont le dernier mot)."""
    # Remise à zéro du bilan
    RESUME_TRANSFERTS.update({"appliques": 0, "deja_a_jour": 0, "introuvables": [],
                              "importes_appliques": 0, "importes_deja": 0})
    _appliquer_liste_transferts(_lire_liste_json(FICHIER_TRANSFERTS_IMPORTES), importe=True)
    # Liste saisie à la main : d'abord celle fournie avec le jeu (dépôt GitHub), puis ta copie locale, qui a donc le
    # dernier mot. Les lignes présentes dans les deux ne s'appliquent qu'une fois (la 2e est vue « déjà à jour »).
    liste = []
    # Liste fournie, seulement si c'est un autre fichier que ta copie (cas du .exe ; dans Thonny, c'est le même)
    if os.path.abspath(FICHIER_TRANSFERTS_FOURNIS) != os.path.abspath(FICHIER_TRANSFERTS):
        liste.extend(_lire_liste_json(FICHIER_TRANSFERTS_FOURNIS))
    # Ta copie locale, ajoutée en dernier
    liste.extend(_lire_liste_json(FICHIER_TRANSFERTS))
    _appliquer_liste_transferts(liste, importe=False)


def _empreinte_fichier(chemin):
    """Empreinte du CONTENU d'un fichier (None s'il est absent). Les retours chariot (\\r) sont ignorés, pour que
    le même fichier donne la même empreinte sous Windows et sous Linux (le robot GitHub)."""
    try:
        empreinte = hashlib.sha1()
        with open(chemin, "rb") as f:
            # Lecture par blocs de 1 Mo : pas besoin de tout charger en mémoire
            for bloc in iter(lambda: f.read(1 << 20), b""):
                empreinte.update(bloc.replace(b"\r", b""))
        return empreinte.hexdigest()
    except OSError:
        # Fichier absent : on le note aussi (sa création invalidera le cache)
        return None


def _empreinte_entrees(fichier):
    """Empreinte des fichiers dont dépend l'index ; si elle change, le cache est refait.

    Elle porte sur le CONTENU des fichiers (pas leur date ni leur emplacement) : un cache construit par le robot
    GitHub reste donc valable sur ton PC tant que tes fichiers sont identiques aux siens. C'est ce qui rend le
    premier lancement rapide (le cache téléchargé est utilisé directement, sans reconstruire l'index)."""
    elements = []
    for chemin in (fichier, FICHIER_FUSIONS, FICHIER_FUSIONS_AUTO, FICHIER_TRANSFERTS, FICHIER_TRANSFERTS_FOURNIS,
                   FICHIER_TRANSFERTS_IMPORTES,
                   FICHIER_FUSIONS_JOUEURS, FICHIER_ALIAS, os.path.join(RESSOURCES, "donnees.py")):
        elements.append((os.path.basename(chemin), _empreinte_fichier(chemin)))
    # Version des règles (utile en .exe si le code source n'est pas joint) et réglage des équipes de jeunes
    elements.append(("version", VERSION_DONNEES))
    elements.append(("jeunes", FUSIONNER_EQUIPES_JEUNES))
    # Version des règles de fusion des joueurs en double (fusion_joueurs.py n'est pas joint au .exe)
    elements.append(("fusion_joueurs", fusion_joueurs.VERSION_FUSION))
    return hashlib.sha1(repr(elements).encode("utf-8")).hexdigest()


# Conteneurs enregistrés dans le cache : (nom, conteneur)
def _conteneurs_cache():
    return [("JOUEURS", JOUEURS), ("CLUBS", CLUBS), ("INDEX", INDEX), ("NOMS_CLUBS", NOMS_CLUBS),
            ("CLUBS_PAR_JOUEUR", CLUBS_PAR_JOUEUR), ("JOUEURS_PAR_CLUB", JOUEURS_PAR_CLUB), ("INDEX_CLUBS", INDEX_CLUBS),
            ("CLE_PAR_ID", CLE_PAR_ID), ("RESUME_NOMS_COURTS", RESUME_NOMS_COURTS),
            ("RESUME_IDENTIFICATION", RESUME_IDENTIFICATION), ("JEUNES_MASQUES", JEUNES_MASQUES),
            ("RESUME_RACCOURCIS", RESUME_RACCOURCIS), ("RESUME_ORTHOGRAPHE", RESUME_ORTHOGRAPHE),
            ("RESUME_JEUNES_FORCES", RESUME_JEUNES_FORCES), ("CLES_FACILES", CLES_FACILES),
            ("RESUME_DOUBLONS_JOUEURS", RESUME_DOUBLONS_JOUEURS)]


def _charger_cache(empreinte):
    """Recharge l'index enregistré si le cache est valable ; renvoie True en cas de succès."""
    if not os.path.exists(FICHIER_CACHE):
        return False
    try:
        with open(FICHIER_CACHE, "rb") as f:
            contenu = pickle.load(f)
        if contenu.get("empreinte") != empreinte:
            return False
        # Remplit les conteneurs (listes ou dictionnaires) avec le contenu du cache
        for nom, conteneur in _conteneurs_cache():
            donnees = contenu[nom]
            conteneur.clear()
            if isinstance(conteneur, list):
                conteneur.extend(donnees)
            else:
                conteneur.update(donnees)
        RESUME_TRANSFERTS.update(contenu["RESUME_TRANSFERTS"])
    except (OSError, EOFError, KeyError, AttributeError, ImportError, IndexError, ValueError, pickle.UnpicklingError):
        # Cache illisible ou d'une autre version : on le refera
        return False
    MOTS_PAR_LETTRE.clear()
    return True


def _sauver_cache(empreinte):
    """Enregistre l'index construit pour accélérer les prochains lancements (sans jamais bloquer le jeu)."""
    contenu = {"empreinte": empreinte, "RESUME_TRANSFERTS": dict(RESUME_TRANSFERTS)}
    for nom, conteneur in _conteneurs_cache():
        contenu[nom] = conteneur
    try:
        # Écriture dans un fichier temporaire puis remplacement, pour ne jamais laisser un cache à moitié écrit
        with open(FICHIER_CACHE + ".tmp", "wb") as f:
            pickle.dump(contenu, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(FICHIER_CACHE + ".tmp", FICHIER_CACHE)
    except (OSError, pickle.PicklingError):
        # Disque plein ou dossier en lecture seule : tant pis, le jeu fonctionne sans cache
        pass


def charger_fichier(fichier=FICHIER_DONNEES):
    """Charge joueurs_brut.json en mémoire et construit les index ; renvoie False si absent."""
    # Fichier absent : rien à charger
    if not os.path.exists(fichier):
        return False
    # Cache valable : l'index est rechargé directement (quelques secondes au lieu de plusieurs minutes)
    empreinte = _empreinte_entrees(fichier)
    PROGRES["texte"] = "Lecture du cache de démarrage"
    if _charger_cache(empreinte):
        return True
    # Lecture du fichier JSON (peut prendre quelques secondes si le fichier est gros)
    PROGRES["texte"] = "Lecture de joueurs_brut.json (première fois, ou données modifiées)"
    with open(fichier, encoding="utf-8") as f:
        base = json.load(f)
    # Vide les anciennes données puis remplit avec les nouvelles
    JOUEURS.clear()
    CLUBS.clear()
    JOUEURS.update(base["joueurs"])
    CLUBS.update(base["clubs"])
    # Clubs de 1re division (absent des anciens fichiers : alors aucun club n'est « facile » et le niveau Facile ne filtre rien)
    PREMIERE_DIVISION.clear()
    PREMIERE_DIVISION.update(str(x) for x in base.get("premiere_division", []))
    # Joueurs en double (même date de naissance, nom très proche, ou tes décisions) : une seule fiche par joueur
    PROGRES["texte"] = "Fusion des joueurs en double"
    RESUME_DOUBLONS_JOUEURS.clear()
    RESUME_DOUBLONS_JOUEURS.update(fusion_joueurs.fusionner_doublons(JOUEURS, FICHIER_FUSIONS_JOUEURS))
    # Fusions de clubs validées à la main (facultatif)
    PROGRES["texte"] = "Fusions de clubs et transferts récents"
    appliquer_fusions()
    # Transferts récents saisis à la main (facultatif)
    appliquer_transferts_manuels()
    # Construction des index de recherche
    construire_index()
    # Enregistrement du cache pour les prochains lancements
    PROGRES["texte"] = "Enregistrement du cache de démarrage"
    _sauver_cache(empreinte)
    return True


def _est_abrege_de(court, long):
    """Vrai si le nom `court` est une forme abrégée du nom `long` ("Inter" -> "Inter Milan", "Man City" -> "Manchester City")."""
    mots_court = cle_sans_mentions(_cle_base(court)).split()
    mots_long = cle_sans_mentions(_cle_base(long)).split()
    # Même nom, ou rien à abréger : ce n'est pas une abréviation
    if mots_court == mots_long or not mots_court:
        return False
    return _correspond_abrege(mots_court, mots_long)


# Sigles de plus de trois lettres qui restent en majuscules quand un nom entier est écrit en majuscules
ACRONYMES_CLUBS = {"CSKA", "PSV", "PSG", "AFC", "BSC", "TSV", "SSC", "FSV", "VFB", "VFL", "RCD", "AEK", "OFI", "PAOK",
                   "KRC", "KAA", "KVC", "RSC", "OGC", "LOSC", "FCSB", "AIK", "HJK"}

# Sigle écrit avec des points : F.C. / A.F.C. / S.S.C. / F.C (une lettre, puis des points entre lettres)
MOTIF_SIGLE_POINTE = re.compile(r"\b[A-Za-z](?:\.[A-Za-z])+\.?")


def nettoyer_nom_club(nom):
    """Écriture propre d'un nom de club pour l'affichage.

    - entités HTML décodées (&amp; -> &) et espaces normalisés ;
    - points des sigles retirés : "F.C. United of Manchester" -> "FC United of Manchester", "A.S. Roma" -> "AS Roma" ;
    - nom entièrement en majuscules ramené à une écriture normale : "PARIS SG" -> "Paris SG" (les sigles de trois
      lettres ou moins, ceux de ACRONYMES_CLUBS et les mots avec chiffres restent en majuscules)."""
    texte = re.sub(r"\s+", " ", html.unescape(nom or "")).strip()
    # Points des sigles (la fin "F.C." perd aussi son point)
    texte = MOTIF_SIGLE_POINTE.sub(lambda m: m.group(0).replace(".", ""), texte)
    lettres = [c for c in texte if c.isalpha()]
    # Tout en majuscules : on garde les sigles, on met les autres mots en minuscules avec une majuscule initiale
    if len(lettres) >= 5 and all(c.isupper() for c in lettres):
        mots = [m if (len(m) <= 3 or m in ACRONYMES_CLUBS or any(c.isdigit() for c in m)) else m.capitalize()
                for m in texte.split(" ")]
        texte = " ".join(mots)
    return texte


def _utilise_sigle(nom):
    """Vrai si le nom contient un sigle développé par cle_club (PSG, Man Utd, Man City...)."""
    jetons = normaliser(nom or "").replace(".", "").replace(",", " ").split()
    return any(_remplacer_suite(jetons, sigle, complet) != jetons for sigle, complet in SIGLES_CLUBS.items())


def meilleur_nom(variantes):
    """Nom à afficher parmi les variantes d'un club {nom: usage} : la plus utilisée, mais jamais une forme
    abrégée d'une autre variante (on affiche "Inter Milan" même si "Inter" est plus fréquent dans les données)."""
    # Variantes d'abord nettoyées (points des sigles, majuscules) : celles qui deviennent identiques s'additionnent
    propres = {}
    for nom, usage in variantes.items():
        propre = nettoyer_nom_club(nom) or nom
        propres[propre] = propres.get(propre, 0) + usage
    variantes = propres
    complets = [n for n in variantes if not any(autre != n and _est_abrege_de(n, autre) for autre in variantes)]
    # Puis, si possible, une variante sans sigle ("Manchester City" plutôt que "Man City")
    sans_sigle = [n for n in (complets or list(variantes)) if not _utilise_sigle(n)]
    retenues = {n: variantes[n] for n in (sans_sigle or complets or list(variantes))}
    # Plus utilisée d'abord ; à égalité, la plus courte puis l'ordre alphabétique
    return min(retenues, key=lambda n: (-retenues[n], len(n), n))


def resoudre_noms_courts(cle_par_id, ambigus_jeunes=None):
    """Réaffecte, JOUEUR PAR JOUEUR, les passages d'un nom court ambigu à l'un des clubs possibles.

    Exemple : un passage dans "Inter" peut être Inter Milan ou Inter Miami. Pour chaque passage, dans l'ordre :
      1. le joueur a aussi joué dans UN SEUL des clubs possibles : c'est celui-là ;
      2. un club possible n'existait pas encore à cette date (Inter Miami avant 2019) : on l'écarte ;
      3. un club est nettement plus peuplé que les autres (10 fois plus, au moins 100 joueurs) : c'est lui ;
      4. sinon le passage reste tel quel (il est listé par controle_doublons.py pour décision à la main).
    Un nom qui est celui d'un vrai club de Transfermarkt ("FC Barcelona" -> "barcelona") n'est jamais traité comme court.
    Les équipes de jeunes ou réserves AMBIGUËS (Inter U19 : Milan ou Miami) sont traitées de la même façon.
    Modifie les carrières en mémoire et renvoie le bilan."""
    bilan = {"reaffectes": 0, "restants": {}, "candidats": {}, "vrais_clubs": []}
    # Clés finales, leurs mots, et un identifiant de club représentatif de chaque clé
    id_de_cle = {}
    for club_id, cle in cle_par_id.items():
        if cle:
            id_de_cle.setdefault(cle, club_id)
    finales = [c for c in id_de_cle if not est_equipe_jeunes_cle(c)]
    mots = {c: cle_sans_mentions(c).split() for c in finales}
    # Pour chaque début de nom (suite de mots), les clubs plus longs qui commencent ainsi ("inter" -> Milan, Miami)
    par_debut = {}
    for a in finales:
        for k in range(1, len(mots[a])):
            par_debut.setdefault(tuple(mots[a][:k]), []).append(a)
    # Noms courts : clés dont les mots sont le DÉBUT d'au moins deux autres clubs plus longs
    candidats_de = {c: par_debut[tuple(mots[c])] for c in finales if len(par_debut.get(tuple(mots[c]), ())) >= 2}
    # Un nom « court » qui est en fait le nom d'un VRAI club de Transfermarkt n'est pas ambigu : "FC Barcelona" donne la
    # clé "barcelona" (le FC est retiré), "Santos Futebol Clube" la clé "santos". Depuis l'ajout des légendes de Wikidata,
    # de petits clubs comme "Barcelona EC" ou "Santos Tartu" faisaient croire que "barcelona" était un nom court, et les
    # passages de Messi partaient au Barcelona SC de Guayaquil. Un identifiant Transfermarkt (que des chiffres) désigne
    # toujours UN club précis : si une clé contient un tel club adulte assez peuplé, écrit avec son nom COMPLET
    # ("FC Barcelona", "Paris FC" : le nom contient plus que la clé), elle n'est plus traitée ici. Un club écrit seulement
    # "Dinamo" ou "Racing" reste ambigu (on ne sait pas lequel c'est) et continue d'être départagé joueur par joueur.
    passages_par_id = {}
    for fiche in JOUEURS.values():
        for passage in fiche["carriere"]:
            # Nombre de passages de chaque identifiant de club
            passages_par_id[passage[0]] = passages_par_id.get(passage[0], 0) + 1
    vrais_clubs = set()
    for club_id, cle in cle_par_id.items():
        # Clé courte candidate, identifiant Transfermarkt (chiffres seulement), au moins NOMS_COURTS_VRAI_CLUB passages,
        # nom d'équipe adulte (pas « Inter U19 », dont le club mère est justement inconnu), et nom complet : le nom
        # normalisé a plus de mots que la clé ("fc barcelona" : 2 mots, clé "barcelona" : 1 mot ; mais "Dinamo" : 1 mot,
        # clé "dynamo" : 1 mot, donc ambigu)
        nom_club = CLUBS.get(club_id, "")
        if (cle in candidats_de and str(club_id).isdigit() and passages_par_id.get(club_id, 0) >= NOMS_COURTS_VRAI_CLUB
                and not est_equipe_jeunes_cle(cle_club(nom_club)) and len(normaliser(nom_club).split()) > len(cle.split())):
            vrais_clubs.add(cle)
    for cle in vrais_clubs:
        # Ce nom désigne un vrai club : ses passages restent où ils sont
        del candidats_de[cle]
    bilan["vrais_clubs"] = sorted(vrais_clubs)
    # Équipes de jeunes ou réserves dont le club principal est ambigu : leurs candidats sont déjà connus
    for jeune, possibles in (ambigus_jeunes or {}).items():
        if len(possibles) >= 2 and jeune in id_de_cle:
            candidats_de[jeune] = [a for a in possibles if a in id_de_cle]
    if not candidats_de:
        return bilan
    # Nombre de joueurs et première année connue de chaque club possible
    joueurs_de = {}
    premiere_annee = {}
    for qid, fiche in JOUEURS.items():
        for club_id, debut, _ in fiche["carriere"]:
            cle = cle_par_id.get(club_id)
            joueurs_de.setdefault(cle, set()).add(qid)
            annee = _annee_entiere(debut)
            if annee is not None and (cle not in premiere_annee or annee < premiere_annee[cle]):
                premiere_annee[cle] = annee
    # Résolution de chaque passage
    for qid, fiche in JOUEURS.items():
        cles_du_joueur = {cle_par_id.get(p[0]) for p in fiche["carriere"]}
        for passage in fiche["carriere"]:
            court = cle_par_id.get(passage[0])
            if court not in candidats_de:
                continue
            possibles = candidats_de[court]
            # 1) Le joueur a aussi joué dans un seul des clubs possibles : c'est celui-là
            deja = [a for a in possibles if a in cles_du_joueur]
            choix = deja[0] if len(deja) == 1 else None
            if choix is None:
                # 2) On écarte les clubs qui n'existaient pas encore à la date du passage (1 an de marge) ;
                #    si le joueur a joué dans plusieurs des clubs possibles, on ne départage qu'entre eux
                annee = _annee_entiere(passage[1])
                groupe = deja or possibles
                # (la date de première apparition n'est fiable que pour un club assez peuplé : au moins 30 joueurs)
                restants = [a for a in groupe if annee is None or premiere_annee.get(a) is None
                            or len(joueurs_de.get(a, ())) < 30 or annee >= premiere_annee[a] - 1]
                if len(restants) == 1:
                    choix = restants[0]
                elif restants and not deja:
                    # 3) Aucun indice sur le joueur : un club nettement plus peuplé que tous les autres
                    tailles = sorted(((len(joueurs_de.get(a, ())), a) for a in restants), reverse=True)
                    if tailles[0][0] >= 100 and (len(tailles) == 1 or tailles[0][0] >= 10 * tailles[1][0]):
                        choix = tailles[0][1]
            if choix is None:
                bilan["restants"][court] = bilan["restants"].get(court, 0) + 1
                bilan["candidats"][court] = possibles
                continue
            passage[0] = id_de_cle[choix]
            bilan["reaffectes"] += 1
    return bilan


def _fins_compatibles(fin_a, fin_b):
    """Vrai si deux années de départ décrivent le même séjour : à 1 an près, ou toutes deux « en cours »."""
    if fin_a is None and fin_b is None:
        return True
    return fin_a is not None and fin_b is not None and abs(fin_a - fin_b) <= 1


def identifier_clubs_par_joueurs(cle_par_id, proteges=()):
    """Rattache chaque club SANS identifiant Transfermarkt au club Transfermarkt qui a les mêmes séjours de joueurs.

    Un séjour est identique quand le même joueur a une arrivée ET un départ à 1 an près dans les deux clubs : c'est
    la même période décrite par deux sources (Transfermarkt et Wikidata). Le nom du club n'intervient pas.
    Conditions de fusion (voir IDENT_*) : assez de séjours identiques, une part importante des joueurs du club, un
    candidat nettement en tête, pas d'équipe féminine contre masculine, et jamais un club protégé par l'utilisateur
    ({"Nom": "Nom"} dans fusions_clubs.json). Modifie cle_par_id et renvoie le bilan."""
    bilan = {"fusionnes": 0, "details": []}
    # Clés dont AUCUN identifiant n'est un numéro Transfermarkt (identifiants "wd:Q..." ou "manuel:...")
    ids_par_cle = {}
    for club_id, cle in cle_par_id.items():
        if cle:
            ids_par_cle.setdefault(cle, []).append(club_id)
    sans_id = {cle for cle, ids in ids_par_cle.items() if not any(str(i).isdigit() for i in ids)}
    if not sans_id:
        return bilan
    avec_id = set(ids_par_cle) - sans_id
    # Pour chaque joueur : séjours identiques entre un club sans identifiant et un club Transfermarkt
    communs = {}  # (club sans identifiant, club Transfermarkt) -> nombre de joueurs
    effectif = {}  # club sans identifiant -> nombre de joueurs
    for fiche in JOUEURS.values():
        sejours = [(cle_par_id.get(p[0]), _annee_entiere(p[1]), _annee_entiere(p[2])) for p in fiche["carriere"]]
        du_wd = [sejour for sejour in sejours if sejour[0] in sans_id]
        if not du_wd:
            continue
        for cle in {sejour[0] for sejour in du_wd}:
            effectif[cle] = effectif.get(cle, 0) + 1
        paires = set()
        for cle_w, debut_w, fin_w in du_wd:
            if debut_w is None:
                continue
            for cle_t, debut_t, fin_t in sejours:
                if cle_t in avec_id and debut_t is not None and abs(debut_w - debut_t) <= 1 and _fins_compatibles(fin_w, fin_t):
                    paires.add((cle_w, cle_t))
        for paire in paires:
            communs[paire] = communs.get(paire, 0) + 1
    # Décision pour chaque club sans identifiant
    candidats = {}
    for (cle_w, cle_t), nombre in communs.items():
        candidats.setdefault(cle_w, []).append((nombre, cle_t))
    for cle_w, liste in candidats.items():
        if cle_w in proteges:
            continue
        liste.sort(reverse=True)
        meilleur, cle_t = liste[0]
        suivant = liste[1][0] if len(liste) > 1 else 0
        part = meilleur / effectif[cle_w]
        assez = (meilleur >= IDENT_MIN_SEJOURS and part >= IDENT_MIN_PART) or (meilleur >= IDENT_MIN_SEJOURS_FORT and part >= IDENT_MIN_PART_FORTE)
        if not assez or meilleur < IDENT_RATIO_UNIQUE * suivant:
            continue
        # Équipe féminine et équipe masculine : jamais rapprochées
        if bool(MOTS_FEMININS & set(cle_w.split())) != bool(MOTS_FEMININS & set(cle_t.split())):
            continue
        for club_id in ids_par_cle[cle_w]:
            cle_par_id[club_id] = cle_t
        bilan["fusionnes"] += 1
        bilan["details"].append((cle_w, cle_t, meilleur, effectif[cle_w]))
    return bilan


def _sejours_identiques(a, b):
    """Vrai si deux séjours (début, fin) décrivent la même période : arrivée et départ à 1 an près."""
    return a[0] is not None and b[0] is not None and abs(a[0] - b[0]) <= 1 and _fins_compatibles(a[1], b[1])


def rapprocher_noms_courts(cle_par_id, proteges=()):
    """Fusionne un club avec le club dont il n'est qu'une écriture plus courte ou avec une mention en moins.

    Exemples : « Newcastle » et « Newcastle United » (nom court), « Dortmund » et « Borussia Dortmund », « Arsenal » et
    « AFC Arsenal » (mention). Condition de départ : UN SEUL autre club peut correspondre (si plusieurs, c'est « Inter » :
    Milan ou Miami, traité plus loin joueur par joueur). Puis la preuve par les joueurs : assez de joueurs ont le même
    séjour dans les deux clubs (voir NOMS_*). Deux clubs réellement différents (Wimbledon et AFC Wimbledon) n'ont presque
    pas de séjours identiques et restent séparés. Jamais pour une équipe féminine contre masculine, ni pour un club
    protégé ({"Nom": "Nom"}). Modifie cle_par_id et renvoie le bilan."""
    bilan = {"fusionnes": 0, "details": []}
    ids_par_cle = {}
    for club_id, cle in cle_par_id.items():
        if cle:
            ids_par_cle.setdefault(cle, []).append(club_id)
    finales = [c for c in ids_par_cle if not est_equipe_jeunes_cle(c)]
    if len(finales) < 2:
        return bilan
    mots = {c: cle_sans_mentions(c).split() for c in finales}  # Mots de chaque club, sans les mentions
    # Index : début, fin et signature (mêmes mots) de chaque nom, pour trouver les candidats sans comparer tous les clubs
    par_debut, par_fin, par_signature = {}, {}, {}
    for c in finales:
        m = mots[c]
        for k in range(1, len(m)):
            par_debut.setdefault(tuple(m[:k]), []).append(c)  # "newcastle" est le début de "newcastle united"
            par_fin.setdefault(tuple(m[-k:]), []).append(c)  # "dortmund" est la fin de "borussia dortmund"
        par_signature.setdefault(signature(" ".join(m)), []).append(c)  # mêmes mots à une mention près
    # Un seul candidat par club (les équipes féminines sont écartées d'abord)
    paires = {}
    for cle_c in finales:
        if cle_c in proteges:
            continue
        m = tuple(mots[cle_c])
        feminin = bool(MOTS_FEMININS & set(cle_c.split()))
        bruts = par_debut.get(m, []) + par_fin.get(m, []) + [a for a in par_signature.get(signature(" ".join(m)), []) if a != cle_c]
        candidats = [a for a in dict.fromkeys(bruts) if a != cle_c and bool(MOTS_FEMININS & set(a.split())) == feminin]
        if len(candidats) == 1 and candidats[0] not in proteges:
            paires[cle_c] = candidats[0]
    if not paires:
        return bilan
    # Séjours des joueurs, seulement pour les clubs concernés par une paire
    utiles = set(paires) | set(paires.values())
    sejours = {}
    for qid, fiche in JOUEURS.items():
        for club_id, debut, fin in fiche["carriere"]:
            cle = cle_par_id.get(club_id)
            if cle in utiles:
                sejours.setdefault(cle, {}).setdefault(qid, []).append((_annee_entiere(debut), _annee_entiere(fin)))
    fusionnes = set()  # clubs déjà retirés (pour ne pas suivre une chaîne de fusions)
    for cle_c in sorted(paires):
        cle_l = paires[cle_c]
        if cle_c in fusionnes or cle_l in fusionnes:
            continue
        # Preuve par les joueurs : séjours identiques et séjours à d'autres dates
        joueurs_c, joueurs_l = sejours.get(cle_c, {}), sejours.get(cle_l, {})
        communs = set(joueurs_c) & set(joueurs_l)
        identiques = sum(1 for q in communs if any(_sejours_identiques(a, b) for a in joueurs_c[q] for b in joueurs_l[q]))
        autres_dates = len(communs) - identiques
        plus_petit = min(len(joueurs_c), len(joueurs_l))
        if (identiques < NOMS_MIN_SEJOURS or not plus_petit or identiques < NOMS_MIN_PART * plus_petit
                or identiques < NOMS_RATIO_CONFLITS * autres_dates):
            continue
        # Fusion : le club retiré rejoint le club retenu
        for club_id in ids_par_cle[cle_c]:
            cle_par_id[club_id] = cle_l
        fusionnes.add(cle_c)
        bilan["fusionnes"] += 1
        bilan["details"].append((cle_c, cle_l, identiques, len(communs)))
    return bilan


def fusionner_orthographe_proche(cle_par_id, proteges=()):
    """Dernier recours : fusionne deux clubs adultes dont l'écriture est très proche (ressemblance >= 0,88) et dont
    assez de joueurs ont le même séjour dans les deux (mêmes règles de preuve que rapprocher_noms_courts).

    Pour les écritures qu'aucune règle de nom ne relie (un mot entièrement différent qu'aucune entrée de
    SYNONYMES_MOTS ni d'alias_clubs.json ne couvre). Comme pour les autres fusions automatiques : un seul candidat
    par club (sinon ambigu, on ne touche à rien), jamais entre une équipe féminine et une équipe masculine, jamais
    pour un club protégé ({"Nom": "Nom"} dans fusions_clubs.json). Modifie cle_par_id et renvoie le bilan."""
    bilan = {"fusionnes": 0, "details": []}
    ids_par_cle = {}
    for club_id, cle in cle_par_id.items():
        if cle:
            ids_par_cle.setdefault(cle, []).append(club_id)
    finales = [c for c in ids_par_cle if not est_equipe_jeunes_cle(c)]
    if len(finales) < 2:
        return bilan
    sm = {c: cle_sans_mentions(c) for c in finales}  # Nom sans mentions (SL, AC, AS, SC...) de chaque club
    # Tiroirs par premier et dernier mot (on ne compare qu'au sein d'un même tiroir, comme controle_doublons.py)
    par_premier, par_dernier = {}, {}
    for c in finales:
        mots = sm[c].split() or [""]
        par_premier.setdefault(mots[0], []).append(c)
        par_dernier.setdefault(mots[-1], []).append(c)
    # Un seul candidat par club, de ressemblance suffisante (les équipes féminines sont écartées d'abord)
    paires = {}
    for cle_c in finales:
        if cle_c in proteges:
            continue
        feminin = bool(MOTS_FEMININS & set(cle_c.split()))
        mots = sm[cle_c].split() or [""]
        groupe = dict.fromkeys(par_premier.get(mots[0], []) + par_dernier.get(mots[-1], []))
        modele = difflib.SequenceMatcher(None, "", sm[cle_c])
        candidats = [a for a in groupe if a != cle_c and bool(MOTS_FEMININS & set(a.split())) == feminin
                     and _orthographe_proche(sm[cle_c], sm[a], modele)]
        # Seuil propre à cette fonction (différent de SEUIL_RESSEMBLANCE_JEUNES utilisé par _orthographe_proche
        # pour les équipes de jeunes) : on revérifie avec le seuil ORTHO_SEUIL_RESSEMBLANCE
        candidats = [a for a in candidats if difflib.SequenceMatcher(None, sm[cle_c], sm[a]).ratio() >= ORTHO_SEUIL_RESSEMBLANCE]
        if len(candidats) == 1 and candidats[0] not in proteges:
            paires[cle_c] = candidats[0]
    if not paires:
        return bilan
    # Séjours des joueurs, seulement pour les clubs concernés par une paire
    utiles = set(paires) | set(paires.values())
    sejours = {}
    for qid, fiche in JOUEURS.items():
        for club_id, debut, fin in fiche["carriere"]:
            cle = cle_par_id.get(club_id)
            if cle in utiles:
                sejours.setdefault(cle, {}).setdefault(qid, []).append((_annee_entiere(debut), _annee_entiere(fin)))
    fusionnes = set()
    for cle_c in sorted(paires):
        cle_l = paires[cle_c]
        if cle_c in fusionnes or cle_l in fusionnes:
            continue
        joueurs_c, joueurs_l = sejours.get(cle_c, {}), sejours.get(cle_l, {})
        communs = set(joueurs_c) & set(joueurs_l)
        identiques = sum(1 for q in communs if any(_sejours_identiques(a, b) for a in joueurs_c[q] for b in joueurs_l[q]))
        autres_dates = len(communs) - identiques
        plus_petit = min(len(joueurs_c), len(joueurs_l))
        if (identiques < ORTHO_MIN_SEJOURS or not plus_petit or identiques < ORTHO_MIN_PART * plus_petit
                or identiques < ORTHO_RATIO_CONFLITS * autres_dates):
            continue
        for club_id in ids_par_cle[cle_c]:
            cle_par_id[club_id] = cle_l
        fusionnes.add(cle_c)
        bilan["fusionnes"] += 1
        bilan["details"].append((cle_c, cle_l, identiques, len(communs)))
    return bilan


def _initiales_compatibles(base, cle_club_adulte):
    """Vrai si les lettres de la base se retrouvent, dans l'ordre, dans le nom du club, en commençant par la même lettre.

    Exemples : "rm" -> "real madrid" (r...m), "fcm" -> "fc midtjylland", "tfc" -> "toronto fc".
    Ce test est très large : il ne sert JAMAIS seul, il faut toujours la preuve des joueurs en commun."""
    lettres_base = "".join(ch for ch in base if ch.isalnum())
    # Au moins 2 lettres
    if len(lettres_base) < 2:
        return False
    # Le sigle peut contenir le "FC" que la clé du club a perdu ("fcm" -> "fc midtjylland", "tfc" -> "toronto fc") :
    # on essaie donc le nom seul, puis avec "fc" devant, puis avec "fc" derrière
    nom = cle_sans_mentions(cle_club_adulte)
    for variante in (nom, "fc " + nom, nom + " fc"):
        lettres_club = "".join(ch for ch in variante if ch.isalnum())
        # La première lettre doit être la même
        if not lettres_club or lettres_base[0] != lettres_club[0]:
            continue
        # Sous-suite : chaque lettre de la base doit apparaître après la précédente dans le nom du club
        reste = iter(lettres_club)
        if all(lettre in reste for lettre in lettres_base):
            return True
    return False


def _nom_solide(sm_base, cle_club_adulte, noms_exacts):
    """Vrai si le NOM seul suffit à désigner ce club (sans preuve par les joueurs). Quatre cas sûrs :
      A. nom identique, à une mention près ("benfica" -> "sl benfica") ;
      B. le club commence par la base ("inter" -> "inter milan") ;
      C. la base est le début abrégé des mots du club, en partant du PREMIER mot ("dortm" -> "borussia dortmund") ;
      D. la base est le nom du club privé d'un petit préfixe de 4 lettres au plus ("hollandia" -> "hvv hollandia").
    Une simple ressemblance d'orthographe ("jeju united" ~ "jef united") ne suffit PAS."""
    if cle_club_adulte in noms_exacts:
        return True
    mots_base = sm_base.split()
    mots_club = cle_sans_mentions(cle_club_adulte).split()
    if not mots_base or not mots_club:
        return False
    # B. le club commence par les mots de la base
    if mots_club[:len(mots_base)] == mots_base and len(mots_club) > len(mots_base):
        return True
    # C. début abrégé en partant du premier mot du club
    if mots_club[0].startswith(mots_base[0]) and len(mots_base[0]) >= (1 if len(mots_base) >= 2 else 3) \
            and _correspond_abrege(mots_base, mots_club):
        return True
    # D. même nom après un petit préfixe (CSM Alexandria, HVV Hollandia)
    return len(mots_club) > len(mots_base) and len(mots_club[0]) <= 4 and mots_club[1:] == mots_base


def _nom_compatible(sm_base, cle_club_adulte, noms_du_club):
    """Vrai si le nom de l'équipe liée PEUT désigner ce club (test large, toujours accompagné de la preuve des joueurs).

    sm_base         : clé de l'équipe liée, sans marqueurs ni mentions ("din zagreb", "cabj", "rennes")
    cle_club_adulte : clé du club candidat ("gnk dinamo zagreb")
    noms_du_club    : noms d'origine (normalisés) de ce club, pour les sigles ("club atletico boca juniors")
    Deux façons d'être compatible :
      1. un mot de la base et un mot du club commencent pareil (4 lettres, ou les 3 lettres d'un mot court) :
         "din" -> "dinamo", "rennes" -> "rennais", "salzb" -> "salzburg", "vit" -> "vitesse" ;
      2. le premier mot de la base est un sigle (3 à 5 lettres) formé des initiales d'un nom du club, dans l'ordre ou non :
         "cabj" -> Club Atlético Boca Juniors, "aek" -> Athlitiki Enosi Konstantinoupoleos, "nyrb" -> Red Bull New York."""
    # Mots de la base, coupés aussi aux "/" et apostrophes ("vit/agovv" -> "vit", "agovv"), sans les mots « académie »
    mots_base = [m for m in re.split(r"[^0-9a-z]+", sm_base) if m and m not in MOTS_ACADEMIE]
    # Mots du club candidat : ceux de sa clé (sans mentions FC, SL...) ET ceux de ses noms d'origine
    # ("fc copenhagen" en plus de la clé "kobenhavn")
    mots_club = set(cle_sans_mentions(cle_club_adulte).split())
    for nom in noms_du_club:
        mots_club.update(m for m in re.split(r"[^0-9a-z]+", nom) if m)
    # 1. Même début de mot
    for mot in mots_base:
        # Les mots de 1 ou 2 lettres ("b", "fc") et les mots trop courants ("city", "united") ne prouvent rien : ignorés
        if len(mot) < 3 or mot in MOTS_VAGUES_JEUNES:
            continue
        # Longueur comparée : 4 lettres, ou tout le mot s'il n'en a que 3
        debut = mot[:4]
        # Un mot du club qui commence par ce début suffit
        if any(m.startswith(debut) for m in mots_club if m not in MOTS_VAGUES_JEUNES):
            return True
    # 2. Sigle : le PREMIER mot de la base, de 3 à 5 lettres uniquement ("cabj", "aek" de "aek athens", "agf" de "agf/viby")
    if mots_base and 3 <= len(mots_base[0]) <= 5 and mots_base[0].isalpha():
        sigle = mots_base[0]
        for nom in noms_du_club:
            # Initiales de chaque mot du nom d'origine ("club atletico boca juniors" -> "cabj")
            initiales = "".join(m[0] for m in nom.split() if m[0].isalpha())
            # Mêmes initiales dans l'ordre (début du nom), ou les mêmes lettres dans un autre ordre (NYRB / RBNY)
            if initiales.startswith(sigle) or sorted(initiales) == sorted(sigle):
                return True
    # Aucun lien de nom : pas compatible
    return False


def rattacher_au_plus_probable(cle_par_id, proteges=()):
    """Rattache TOUTES les équipes de jeunes et réserves restantes au club mère le plus probable.

    Appelée après les autres règles (qui ne rattachent que lorsqu'elles sont sûres) : il ne doit plus rester aucun
    club « U19 », « Youth », « II », « Réserve », « 2 », « 3 »... dans le jeu. Pour chaque équipe liée :
      1. on cherche les clubs principaux possibles d'après le nom (identique, à une mention près, abrégé, orthographe proche) ;
      2. on y ajoute les clubs dont les initiales correspondent ET qui ont au moins JEUNES_PREUVE_INITIALES joueurs
         en commun avec l'équipe liée (« RM Castilla » -> Real Madrid) ;
      3. on choisit le plus probable : d'abord celui qui a le plus de joueurs en commun, puis celui dont le nom est
         identique, puis le plus peuplé ;
      4. si le nom ne mène à aucun club, ou à un club sans aucun joueur en commun, on cherche le club qui partage le
         plus de joueurs avec l'équipe liée (au moins JEUNES_PREUVE_MIN et JEUNES_PREUVE_PART de ses joueurs) et dont le
         nom reste compatible (_nom_compatible) : « Din. Zagreb U19 » -> GNK Dinamo Zagreb, « CABJ U20 » -> Boca Juniors ;
      5. sinon, l'équipe est regroupée sous son nom sans marqueur (« Rapid U17 » + « Rapid II » = « Rapid »).
    Une équipe refusée par Paul dans fusions_clubs.json ({"X": "X"}) n'est pas touchée.
    Modifie cle_par_id et renvoie le bilan {"rattaches": nombre, "details": [(équipe, club, joueurs en commun, raison)]}."""
    bilan = {"rattaches": 0, "details": []}
    toutes = {c for c in cle_par_id.values() if c}
    # Équipes liées restantes (hors refus de Paul) et clubs principaux
    jeunes = sorted(c for c in toutes if est_equipe_jeunes_cle(c) and c not in proteges)
    adultes = {c for c in toutes if not est_equipe_jeunes_cle(c)}
    # Joueurs de chaque club (clé finale actuelle) et clubs principaux de chaque joueur
    joueurs_de = {}
    adultes_du_joueur = {}
    for qid, fiche in JOUEURS.items():
        for passage in fiche["carriere"]:
            cle = cle_par_id.get(passage[0])
            if not cle:
                continue
            joueurs_de.setdefault(cle, set()).add(qid)
            if cle in adultes:
                adultes_du_joueur.setdefault(qid, set()).add(cle)
    tiroirs = _preparer_adultes(adultes)
    # Noms d'origine (normalisés) de chaque club principal : servent au test des sigles ("cabj" -> Club Atlético Boca Juniors)
    noms_par_cle = {}
    for club_id, cle in cle_par_id.items():
        # Seuls les clubs principaux nous intéressent, et seulement ceux dont on connaît le nom
        if cle in adultes and club_id in CLUBS:
            noms_par_cle.setdefault(cle, set()).add(normaliser(CLUBS[club_id]))

    def choisir_par_joueurs(jeune, sm_base, communs):
        """Club principal qui partage le plus de joueurs avec l'équipe liée, avec assez de preuves et un nom
        compatible ; None s'il n'y en a pas."""
        # Seuil : au moins JEUNES_PREUVE_MIN joueurs ET au moins JEUNES_PREUVE_PART des joueurs de l'équipe liée
        seuil = max(JEUNES_PREUVE_MIN, JEUNES_PREUVE_PART * len(joueurs_de.get(jeune, ())))
        # Clubs qui passent le seuil et dont le nom est compatible
        possibles = [a for a, n in communs.items()
                     if n >= seuil and _nom_compatible(sm_base, a, noms_par_cle.get(a, ()))]
        # Aucun : on ne rattache pas par les joueurs
        if not possibles:
            return None
        # Le plus de joueurs en commun ; à égalité, ordre alphabétique (résultat identique à chaque lancement)
        return min(possibles, key=lambda a: (-communs[a], a))

    # Destination de chaque équipe liée : {clé de l'équipe: clé du club mère}
    destination = {}
    # Numéro romain AU MILIEU du nom ("Astra II Giurgiu", "FC Flora II Tallinn") : équipe réserve du club sans ce numéro,
    # SEULEMENT si ce club existe (Willem II Tilburg reste un vrai club, car "Willem Tilburg" n'existe pas)
    for a in sorted(adultes):
        mots = a.split()
        if a not in proteges and any(m in ("ii", "iii") for m in mots[:-1]):
            sans_numero = [m for m in mots if m not in ("ii", "iii")]
            meres = [b for b in tiroirs["sans_mentions"].get(signature(cle_sans_mentions(" ".join(sans_numero))), []) if b != a]
            if len(meres) == 1:
                destination[a] = meres[0]
                bilan["details"].append((a, meres[0], 0, "numéro romain au milieu du nom"))
    for jeune in jeunes:
        base = retirer_jeunes(jeune)
        sm_base = cle_sans_mentions(base)
        # Joueurs en commun avec chaque club principal (la preuve)
        communs = {}
        for qid in joueurs_de.get(jeune, ()):
            for a in adultes_du_joueur.get(qid, ()):
                communs[a] = communs.get(a, 0) + 1
        # 1) Candidats d'après le nom
        candidats = candidats_parents(jeune, adultes, tiroirs)
        noms_exacts = set(tiroirs["signature"].get(signature(base), [])) | set(tiroirs["sans_mentions"].get(signature(sm_base), []))
        raison = "nom"
        # 2) Candidats d'après les initiales, avec preuve des joueurs
        for a, n in communs.items():
            if n >= JEUNES_PREUVE_INITIALES and a not in candidats and _initiales_compatibles(sm_base, a):
                candidats.append(a)
        if not candidats:
            # 4) Aucun candidat d'après le nom : on essaie la preuve des joueurs (« Din. Zagreb U19 » -> GNK Dinamo Zagreb)
            par_joueurs = choisir_par_joueurs(jeune, sm_base, communs)
            if par_joueurs:
                destination[jeune] = par_joueurs
                bilan["details"].append((jeune, par_joueurs, communs[par_joueurs], "joueurs en commun + nom compatible"))
                continue
            # 5) Toujours rien : regroupement sous le nom sans marqueur
            destination[jeune] = base or jeune
            bilan["details"].append((jeune, destination[jeune], 0, "aucun club mère trouvé : regroupée sous son nom"))
            continue
        # Un candidat n'est retenu que s'il a au moins un joueur en commun OU si son nom suffit (_nom_solide) :
        # une orthographe seulement proche, sans aucun joueur en commun, n'est pas une preuve
        candidats = [a for a in candidats if communs.get(a, 0) >= 1 or _nom_solide(sm_base, a, noms_exacts)]
        if not candidats:
            # 4) Aucun candidat sûr d'après le nom : on essaie la preuve des joueurs (« Rennes B » -> Stade Rennais)
            par_joueurs = choisir_par_joueurs(jeune, sm_base, communs)
            if par_joueurs:
                destination[jeune] = par_joueurs
                bilan["details"].append((jeune, par_joueurs, communs[par_joueurs], "joueurs en commun + nom compatible"))
                continue
            # 5) Toujours rien : regroupement sous le nom sans marqueur
            destination[jeune] = base or jeune
            bilan["details"].append((jeune, destination[jeune], 0, "aucun club mère sûr : regroupée sous son nom"))
            continue
        # 3) Le plus probable : plus de joueurs en commun, puis nom identique, puis club le plus peuplé, puis ordre alphabétique
        choix = min(candidats, key=lambda a: (-communs.get(a, 0), a not in noms_exacts, -len(joueurs_de.get(a, ())), a))
        if communs.get(choix, 0) == 0:
            # Le nom désigne un club sans AUCUN joueur en commun (« Hearts U18 » -> Hearts of Pine) : si un autre club au nom
            # compatible a, lui, de vraies preuves par les joueurs (Heart of Midlothian), c'est lui qu'on garde
            par_joueurs = choisir_par_joueurs(jeune, sm_base, communs)
            if par_joueurs:
                destination[jeune] = par_joueurs
                bilan["details"].append((jeune, par_joueurs, communs[par_joueurs], "joueurs en commun + nom compatible"))
                continue
            raison = "nom seul (aucun joueur en commun)"
        elif len(candidats) > 1:
            raison = "plusieurs possibles, départagés par les joueurs"
        else:
            raison = "nom + joueurs"
        destination[jeune] = choix
        bilan["details"].append((jeune, choix, communs.get(choix, 0), raison))
    # Application : tous les identifiants d'une équipe liée prennent la clé de leur club mère
    for club_id, cle in cle_par_id.items():
        if cle in destination:
            cle_par_id[club_id] = destination[cle]
    bilan["rattaches"] = len(destination)
    return bilan


def construire_index():
    """Prépare les index de recherche des joueurs et des clubs."""
    # Réinitialise les index (utile si on recharge les données)
    MOTS_PAR_LETTRE.clear()
    NOMS_CLUBS.clear()
    CLE_PAR_ID.clear()
    CLUBS_PAR_JOUEUR.clear()
    JOUEURS_PAR_CLUB.clear()
    JEUNES_MASQUES.clear()

    # --- Joueurs : triés du plus grand nombre de pages Wikipédia / valeur marchande au plus petit
    tries = sorted(JOUEURS.items(), key=lambda element: -element[1]["liens"])
    # Pour chaque joueur : (" " + nom normalisé, identifiant). L'espace devant permet de
    # chercher "début de mot" avec un simple test " mes" in " lionel messi"
    INDEX.clear()
    INDEX.extend((" " + normaliser(fiche["nom"] or ""), qid) for qid, fiche in tries)

    # --- Clubs : on calcule la clé de chaque identifiant de club une seule fois
    cle_par_id = {}
    for club_id, nom in CLUBS.items():
        cle_par_id[club_id] = cle_club(nom)
    # Mots dans un autre ordre fusionnés, puis équipes de jeunes rattachées à leur club principal (quand il est unique)
    PROGRES["texte"] = "Regroupement des clubs et des équipes de jeunes"
    # Seuls les clubs réellement utilisés par des joueurs comptent (comme dans rapport_clubs.py)
    cles_utilisees = {cle_par_id[p[0]] for fiche in JOUEURS.values() for p in fiche["carriere"] if cle_par_id.get(p[0])}
    # Joueurs de chaque clé avant rattachement : preuve pour rattacher les équipes de jeunes
    joueurs_par_cle0 = {}
    for qid, fiche in JOUEURS.items():
        for passage in fiche["carriere"]:
            cle = cle_par_id.get(passage[0])
            if cle:
                joueurs_par_cle0.setdefault(cle, set()).add(qid)
    correspondance, ambigus_jeunes, _ = regrouper_cles(cles_utilisees, cles_protegees(), joueurs_par_cle0, regrouper_orphelins=False)
    for club_id, cle in cle_par_id.items():
        cle_par_id[club_id] = correspondance.get(cle, cle)
    # Clubs sans identifiant Transfermarkt rattachés au club qui a les mêmes séjours de joueurs (indépendamment du nom)
    PROGRES["texte"] = "Identification des clubs par les joueurs"
    RESUME_IDENTIFICATION.clear()
    RESUME_IDENTIFICATION.update(identifier_clubs_par_joueurs(cle_par_id, cles_protegees()))
    # Noms courts et mentions (Newcastle = Newcastle United, Arsenal = AFC Arsenal) : fusionnés avec preuve par les joueurs
    PROGRES["texte"] = "Rapprochement des noms courts et des mentions"
    RESUME_RACCOURCIS.clear()
    RESUME_RACCOURCIS.update(rapprocher_noms_courts(cle_par_id, cles_protegees()))
    # Dernier recours : écritures très différentes qu'aucune règle de nom ne relie, fusionnées seulement avec la
    # preuve des joueurs (plus aucun besoin de lancer rapport_clubs.py et de recopier fusions_auto.json à la main)
    PROGRES["texte"] = "Rapprochement par orthographe proche"
    RESUME_ORTHOGRAPHE.clear()
    RESUME_ORTHOGRAPHE.update(fusionner_orthographe_proche(cle_par_id, cles_protegees()))
    # Noms courts ambigus (Inter : Milan ou Miami) : passages réaffectés joueur par joueur
    PROGRES["texte"] = "Noms courts ambigus (Inter Milan ou Inter Miami)"
    RESUME_NOMS_COURTS.clear()
    RESUME_NOMS_COURTS.update(resoudre_noms_courts(cle_par_id, ambigus_jeunes))
    # Toutes les équipes de jeunes et réserves restantes sont rattachées au club mère le plus probable
    PROGRES["texte"] = "Rattachement des équipes de jeunes et réserves au club mère"
    RESUME_JEUNES_FORCES.clear()
    RESUME_JEUNES_FORCES.update(rattacher_au_plus_probable(cle_par_id, cles_protegees()))
    # Mémorisée pour l'affichage des carrières (noms retenus, passages regroupés)
    CLE_PAR_ID.clear()
    CLE_PAR_ID.update(cle_par_id)
    # Clubs « faciles » : clés finales des clubs de 1re division (une équipe de jeunes rattachée compte avec son club mère)
    CLES_FACILES.clear()
    CLES_FACILES.update(cle_par_id[i] for i in PREMIERE_DIVISION if cle_par_id.get(i))

    # --- Liens joueur <-> club dans les deux sens ; on compte aussi l'usage de chaque variante de nom
    usage_noms = {}  # clé -> {nom: nombre de passages}
    for qid, fiche in JOUEURS.items():
        # Ensemble des clés des clubs de ce joueur (les doublons disparaissent grâce à l'ensemble)
        cles = {cle_par_id[p[0]] for p in fiche["carriere"] if cle_par_id.get(p[0])}
        # Équipe de jeunes ou réserve sans club principal sûr : retirée du jeu (aucun club "jeunes" proposé ni accepté)
        jeunes = {cle for cle in cles if est_equipe_jeunes_cle(cle)}
        for cle in jeunes:
            JEUNES_MASQUES[cle] = JEUNES_MASQUES.get(cle, 0) + 1
        cles -= jeunes
        CLUBS_PAR_JOUEUR[qid] = cles
        # Pour chaque club, on ajoute ce joueur à sa liste de joueurs
        for cle in cles:
            JOUEURS_PAR_CLUB.setdefault(cle, set()).add(qid)
        # Usage des variantes de nom
        for passage in fiche["carriere"]:
            cle = cle_par_id.get(passage[0])
            if cle:
                noms = usage_noms.setdefault(cle, {})
                noms[CLUBS[passage[0]]] = noms.get(CLUBS[passage[0]], 0) + 1
    # Clubs sans aucun joueur : on garde au moins leur nom
    for club_id, cle in cle_par_id.items():
        if cle:
            usage_noms.setdefault(cle, {}).setdefault(CLUBS[club_id], 0)

    PROGRES["texte"] = "Index de recherche"
    # --- Nom affiché de chaque club : la variante la plus utilisée (à égalité, la plus courte)
    texte_recherche = {}  # clé -> toutes les variantes normalisées, pour que la recherche les reconnaisse toutes
    for cle, noms in usage_noms.items():
        # On n'affiche jamais un nom d'équipe de jeunes si le club principal a un nom
        adultes = {n: v for n, v in noms.items() if not est_equipe_jeunes_cle(cle_club(n))}
        candidats = adultes or noms
        affiche = meilleur_nom(candidats)
        # Club formé uniquement d'équipes de jeunes regroupées : nom sans marqueurs ("Rapid U19" -> "Rapid")
        # (une équipe de jeunes ambiguë garde son nom complet : "Inter U19", jamais "Inter")
        NOMS_CLUBS[cle] = affiche if (adultes or est_equipe_jeunes_cle(cle)) else nom_sans_jeunes(affiche)
        texte_recherche[cle] = " " + " ".join(sorted({normaliser(n).replace(".", "") for n in noms}))

    # Un joueur dont tous les clubs sont des équipes de jeunes non rattachées n'est plus proposé (il serait sans réponse)
    INDEX[:] = [(nom, qid) for nom, qid in INDEX if CLUBS_PAR_JOUEUR.get(qid)]

    # --- Index de recherche des clubs : du plus peuplé au moins peuplé
    populaires = sorted(JOUEURS_PAR_CLUB.items(), key=lambda element: -len(element[1]))
    INDEX_CLUBS.clear()
    INDEX_CLUBS.extend((texte_recherche[cle], cle) for cle, _ in populaires)


# --- Recherche ---------------------------------------------------------------------

def _chercher_dans(index, requete):
    """Cherche dans un index : chaque mot tapé doit être le début d'un mot du nom."""
    # Découpe la saisie normalisée en mots
    mots = normaliser(requete).split()
    # Rien tapé : aucune suggestion
    if not mots:
        return []
    # Chaque mot est précédé d'un espace pour ne matcher qu'un début de mot
    cibles = [" " + mot for mot in mots]
    # Liste des résultats
    resultats = []
    # Parcours de l'index (déjà trié par notoriété : on s'arrête dès qu'on en a assez)
    for nom, identifiant in index:
        # Tous les mots tapés doivent être présents comme début de mot dans le nom
        if all(cible in nom for cible in cibles):
            resultats.append(identifiant)
            # Assez de suggestions : on arrête de chercher
            if len(resultats) >= NB_SUGGESTIONS:
                break
    # Renvoie la liste des identifiants trouvés
    return resultats


def chercher(requete):
    """Identifiants des joueurs correspondant à la saisie (début de mot)."""
    return _chercher_dans(INDEX, requete)


def chercher_clubs(requete):
    """Clés des clubs correspondant à la saisie (début de mot)."""
    return _chercher_dans(INDEX_CLUBS, requete)


def chercher_tolerant(requete):
    """Recherche de joueurs tolérante aux fautes de frappe, sur le mot le plus long de la saisie."""
    # Mots de la saisie normalisée
    mots = normaliser(requete).split()
    # Rien tapé : aucun résultat
    if not mots:
        return []
    # Première utilisation : on construit l'index des mots par première lettre
    if not MOTS_PAR_LETTRE:
        # INDEX est trié par notoriété : setdefault garde le joueur le plus célèbre pour un mot
        for nom, qid in INDEX:
            for mot in nom.split():
                MOTS_PAR_LETTRE.setdefault(mot[0], {}).setdefault(mot, qid)
    # On travaille sur le mot le plus long (le plus discriminant)
    mot = max(mots, key=len)
    # Candidats : mots commençant par la même lettre et de longueur proche (±2)
    candidats = [m for m in MOTS_PAR_LETTRE.get(mot[0], {}) if abs(len(m) - len(mot)) <= 2]
    # Les 5 mots les plus ressemblants (ressemblance minimale 0,75 sur 1)
    proches = difflib.get_close_matches(mot, candidats, n=5, cutoff=0.75)
    # Identifiants des joueurs associés à ces mots
    return [MOTS_PAR_LETTRE[mot[0]][m] for m in proches]


def chercher_clubs_tolerant(requete):
    """Recherche de clubs tolérante aux fautes de frappe (sur le nom entier)."""
    # Saisie normalisée
    texte = normaliser(requete)
    # Rien tapé : aucun résultat
    if not texte:
        return []
    # Les 5 clubs dont le nom ressemble le plus à la saisie
    return difflib.get_close_matches(texte, list(JOUEURS_PAR_CLUB), n=5, cutoff=0.6)


def suggestions_joueurs(requete):
    """Suggestions de joueurs : début de mot, sinon tolérance aux fautes (si 4 lettres au moins)."""
    # Recherche normale
    trouves = chercher(requete)
    # Si rien et saisie assez longue : recherche tolérante
    if not trouves and len(normaliser(requete)) >= 4:
        trouves = chercher_tolerant(requete)
    return trouves


def suggestions_clubs(requete):
    """Suggestions de clubs : début de mot, sinon tolérance aux fautes (si 4 lettres au moins)."""
    # Recherche normale
    trouves = chercher_clubs(requete)
    # Si rien et saisie assez longue : recherche tolérante
    if not trouves and len(normaliser(requete)) >= 4:
        trouves = chercher_clubs_tolerant(requete)
    return trouves


# --- Affichage ---------------------------------------------------------------------

def resume_joueur(qid):
    """Texte d'une ligne de suggestion : nom et année de naissance (pas de club)."""
    # Fiche du joueur
    fiche = JOUEURS[qid]
    # Année de naissance (4 premiers caractères de la date) ou "?"
    annee = fiche["naissance"][:4] or "?"
    # Assemblage du texte affiché
    return f"{fiche['nom']} ({annee})"


def _annee_entiere(valeur):
    """Convertit une année en entier ; renvoie None si elle est inconnue."""
    return int(valeur) if valeur is not None and str(valeur).isdigit() else None


def _meme_passage(ancien, nouveau, consecutif):
    """Vrai si deux passages dans le MÊME club décrivent le même séjour (doublon) ou deux séjours qui se suivent.

    ancien, nouveau : [début, fin] en années (None si inconnue). consecutif : aucun autre club entre les deux."""
    debut_a, fin_a = ancien
    debut_n, fin_n = nouveau
    if consecutif:
        # Deux passages qui se suivent dans le même club : un seul séjour (écart de 2 ans au plus, ou année inconnue)
        return debut_n is None or fin_a is None or debut_n <= fin_a + 2
    # Passages séparés par un autre club : ce n'est un doublon que si les dates se confondent
    if debut_a is not None and debut_n is not None:
        # Même année d'arrivée (à 1 an près) ou chevauchement net : même séjour enregistré deux fois
        return abs(debut_a - debut_n) <= 1 or (fin_a is not None and debut_n < fin_a)
    # Année d'arrivée inconnue d'un côté : on compare les années de départ
    return fin_a is not None and fin_n is not None and abs(fin_a - fin_n) <= 1


def carriere_affichee(qid, avec_cle=False):
    """Carrière d'un joueur pour l'affichage : (début, fin, nom du club retenu).

    Les clubs fusionnés apparaissent sous un seul nom (équipes de jeunes et réserves sous le club principal) et les
    passages qui décrivent le même séjour sont regroupés en un seul :
      - passages qui se suivent dans le même club (U17, U19, équipe première) ;
      - doublons de sources différentes (mêmes années, ou années qui se chevauchent) même s'ils ne se suivent pas.
    Un vrai retour dans un club après un passage ailleurs reste une ligne séparée.
    avec_cle : si Vrai, chaque ligne a un quatrième élément, la clé du club (pour savoir s'il est dans CLES_FACILES)."""
    passages = []  # [début, fin, nom, clé]
    for club_id, debut, fin in JOUEURS[qid]["carriere"]:
        cle = CLE_PAR_ID.get(club_id)
        nom = NOMS_CLUBS.get(cle) or CLUBS.get(club_id, club_id)
        passages.append([_annee_entiere(debut), _annee_entiere(fin), nom, cle if cle else "id:" + str(club_id)])
    # Ordre chronologique (années d'arrivée inconnues d'abord, ordre d'origine conservé à égalité)
    passages.sort(key=lambda p: (p[0] is not None, p[0] or 0))
    lignes = []
    for passage in passages:
        cible = None
        # Seul le dernier passage déjà retenu dans ce même club peut être fusionné avec le nouveau
        for i in range(len(lignes) - 1, -1, -1):
            if lignes[i][3] == passage[3]:
                if _meme_passage(lignes[i][:2], passage[:2], consecutif=(i == len(lignes) - 1)):
                    cible = lignes[i]
                break
        if cible is None:
            lignes.append(passage)
            continue
        # Fusion : début le plus ancien connu ; fin la plus récente connue (une fin connue l'emporte sur "en cours")
        debuts = [x for x in (cible[0], passage[0]) if x is not None]
        fins = [x for x in (cible[1], passage[1]) if x is not None]
        cible[0] = min(debuts) if debuts else None
        cible[1] = max(fins) if fins else None
    if avec_cle:
        return [(str(debut) if debut is not None else None, str(fin) if fin is not None else None, nom, cle)
                for debut, fin, nom, cle in lignes]
    return [(str(debut) if debut is not None else None, str(fin) if fin is not None else None, nom)
            for debut, fin, nom, _ in lignes]


def formater_carriere(qid, avec_id=True):
    """Construit le texte de la carrière complète d'un joueur."""
    # Fiche du joueur
    fiche = JOUEURS[qid]
    # Ligne de titre : nom, puis naissance (et identifiant si demandé), puis ligne vide
    naissance = f"Naissance : {fiche['naissance'] or 'inconnue'}"
    if avec_id:
        naissance += f"   |   Identifiant : {qid}"
    lignes = [fiche["nom"], naissance, ""]
    # Un passage en club par ligne (noms retenus, jeunes regroupés avec le club principal)
    for debut, fin, nom in carriere_affichee(qid):
        # Année inconnue : "?"
        lignes.append(f"{debut or '?'} - {fin or '?'} : {nom}")
    # Assemble les lignes
    return "\n".join(lignes)


# Chargement du dictionnaire de variantes de clubs dès l'importation du module (toutes les fonctions existent maintenant)
_charger_alias()
