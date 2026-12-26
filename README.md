<!-- Page d'explication affichée par GitHub sous la liste des fichiers. Elle s'adresse aux joueurs. -->
<!-- Les images sont dans le dossier images/ : pour en changer une, remplace le fichier en gardant son nom. -->

# ⚽ Mercatrace

**Quatre jeux de football construits sur les carrières des joueurs.** Qui a joué avec qui ? Dans quel club ? À toi de retrouver les parcours, seul ou entre amis, sur le même ordinateur.

<!-- Lien direct vers le dernier Mercatrace.exe publié par le robot dans la release « data » -->
### [⬇️ Télécharger Mercatrace pour Windows](https://github.com/pauldubernard/Mercatrace-/releases/download/data/Mercatrace.exe)

![Page d'accueil de Mercatrace avec ses quatre jeux](images/accueil.png)

La base contient environ **68 000 joueurs**, d'hier et d'aujourd'hui, et elle est mise à jour automatiquement.

<!-- ===== Installation : étapes du premier lancement ===== -->
## Installer et lancer le jeu

1. Télécharge **Mercatrace.exe** avec le lien ci-dessus.
2. Range-le dans un dossier à lui, par exemple un dossier `Mercatrace` sur le Bureau : le jeu crée à côté un dossier `Mercatrace_donnees`.
3. Double-clique sur **Mercatrace.exe**. Au premier lancement, il télécharge la base de joueurs : il faut Internet et environ une minute.
4. Quand les boutons s'activent, choisis un jeu.

> **Windows affiche « Windows a protégé votre ordinateur » ?** Ce message apparaît parce que le programme n'est pas signé par un éditeur. Vérifie que tu l'as bien téléchargé depuis cette page, puis clique sur **Informations complémentaires** et **Exécuter quand même**.

Ensuite, le jeu récupère tout seul les nouvelles données à l'ouverture. Sans Internet, il utilise celles déjà téléchargées.

<!-- ===== Commandes communes aux quatre jeux ===== -->
## Répondre à une question

Tape le début d'un nom, **sélectionne** la bonne proposition dans la liste, puis clique sur **Valider**. Les accents et les petites fautes de frappe ne sont pas un problème.

<!-- ===== Règles : une partie par jeu, dans l'ordre de la page d'accueil ===== -->
## Les quatre jeux

### 1. La Chaîne des carrières

*De 1 à 10 joueurs.* Un joueur, un club, un joueur, un club… Chacun ajoute un maillon à la chaîne.

- Après un joueur, cite un club où il a joué. Après un club, cite un joueur qui y est passé.
- Interdit de citer deux fois le même joueur, ou de revenir tout de suite au club d'où l'on vient.
- Une erreur et tu es éliminé. Le dernier en jeu gagne. Seul, fais la chaîne la plus longue possible.

**Exemple :** Zinedine Zidane → Juventus → Cristiano Ronaldo → Manchester United → …

![Une partie de La Chaîne des carrières](images/chaine.png)

### 2. Relie les joueurs

*De 1 à 8 joueurs.* Deux joueurs célèbres sont tirés au hasard, ou choisis par vous. Relie le premier au second en passant par des clubs et des joueurs.

- Chacun construit sa liaison à son tour, sur le même duel.
- La liaison la plus courte gagne.
- Trois niveaux : Facile, Moyen et Difficile.

**Exemple :** de Zinedine Zidane à Bruno Fernandes, on peut passer par Juventus → Cristiano Ronaldo → Manchester United.

![Un duel de Relie les joueurs](images/relie.png)

### 3. Parcours mystère

*De 1 à 8 joueurs.* Un joueur célèbre est caché et sa carrière se dévoile club par club. Qui est-ce ?

- Chaque mauvaise réponse, ou chaque clic sur **Indice suivant**, dévoile un indice de plus.
- Le dernier indice est en général son année de naissance.
- Celui qui trouve avec le moins d'indices gagne. Trois niveaux : Facile, Moyen et Difficile.

![Une énigme de Parcours mystère](images/parcours.png)

### 4. Trait d'union

*De 1 à 8 joueurs.* À chaque manche, un participant fixe 2 à 4 clubs. Trouve un joueur passé par **tous** ces clubs.

- Bonne réponse : autant de points que de clubs.
- Mauvaise réponse ou **Passer** : 1 point en moins.
- Un joueur déjà cité dans la partie ne peut plus servir.

**Exemple :** pour Real Madrid et Manchester United, Cristiano Ronaldo rapporte 2 points.

![Une manche de Trait d'union](images/trait.png)

<!-- ===== Questions fréquentes ===== -->
## Un problème ?

- **Les boutons des jeux restent inactifs :** la base se charge encore, l'avancement est affiché en bas de la fenêtre. Si une erreur s'affiche, vérifie ta connexion Internet et relance le jeu.
- **Un club ou un transfert est faux :** les données viennent de bases ouvertes et peuvent contenir des erreurs. Signale-le dans l'onglet [Issues](https://github.com/pauldubernard/Mercatrace-/issues), avec le nom du joueur et du club.
- **Tu n'as pas Windows :** Mercatrace.exe ne fonctionne que sur Windows. Avec Python 3 et Tkinter, tu peux télécharger le code (**Code > Download ZIP**) et lancer `accueil.py`.

<!-- ===== Pour les curieux : résumé technique et sources ===== -->
## Comment c'est fait

Mercatrace est un projet étudiant écrit en **Python**, avec Tkinter pour les fenêtres. Un robot GitHub Actions reconstruit la base et le fichier `.exe` chaque nuit. Le détail du code est dans [LISEZMOI.txt](LISEZMOI.txt).

Les carrières viennent du jeu de données ouvert [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) et de [Wikidata](https://www.wikidata.org). Mercatrace n'est affilié à aucun club, à aucune ligue, ni à Transfermarkt.
