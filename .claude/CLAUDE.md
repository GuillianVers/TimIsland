# Timisland — Contexte projet pour Claude Code

## Le jeu

RPG 2D vue du dessus, esthétique Game Boy Color, développé en Python/Pygame.

Une île générée procéduralement est peuplée d'habitants autonomes qui vivent leur vie année par année : ils travaillent, se marient, font des enfants, commercent, vieillissent et meurent. Le joueur incarne un personnage visible qui se déplace sur l'île. Il peut voyager dans le temps (avancer ou reculer d'une année), parler aux habitants et leur donner des conseils qui modifient leur trajectoire de vie.

## Stack technique

- Python 3.13 / Pygame 2.6
- Éditeur : VS Code

## Architecture actuelle (8 fichiers)

- `carte.py` — génération de l'île (Diamond Square + seed), grilles forets/eau/maisons/champs, rivières, propagation des forêts
- `habitant.py` — PNJ avec métier, âge, relations, RNG personnel déterministe, déplacements BFS, machine à états (travail/dejeuner/socialiser/nuit)
- `famille.py` — conteneur économique universel (chaque habitant appartient à exactement une famille, y compris les solos), logement, économie, naissances
- `maison.py` — position, valeur, vétusté, occupants
- `monde.py` — simulation globale, saisons (4 × 7 jours), snapshots par sérialisation plate (pas de deepcopy), système de retour en arrière
- `joueur.py` — personnage visible, déplacement case par case avec timer
- `temps.py` — façade sur Monde, gestion pause/vitesse, dispatch journalier vers habitants
- `main.py` — boucle principale Pygame, affichage des infos du PNJ proche

## Décisions d'architecture importantes (à ne pas remettre en question sans raison)

- `monde` est **passé en paramètre** aux méthodes — jamais stocké sur `Habitant` ou `Famille` (évite les références fantômes après rewind)
- Les **ressources** (nourriture, bois, monnaie) sont sur la **Famille**, pas sur l'habitant ni dans un stock global
- Les **snapshots** utilisent une sérialisation plate id→dict, pas `deepcopy` (deepcopy sur un graphe social dense provoquait des RecursionError et une explosion exponentielle du temps)
- `monde.habitants` est reconstruit depuis `famille.membres` au moment du rewind, pas stocké séparément dans les snapshots
- Les **relations** sont plafonnées dynamiquement par l'âge de l'habitant (`len(relations) > self.age`) pour éviter les graphes trop denses
- Le **métier** est une string avec dispatch `match` — pas de classe par métier
- Le **RNG** est déterministe et personnel à chaque habitant (`random.Random(seed)`) : revenir à la même année reproduit exactement les mêmes événements

## Métiers prévus

Le métier reste une string avec dispatch `match` — pas de classe par métier. Les métiers actuellement implémentés sont : Fermier, Bûcheron, Charpentier, Médecin.

Les métiers ci-dessous sont prévus mais pas encore implémentés. Ils sont groupés par domaine pour faciliter la priorisation.

**Ressources et production**
- **Chasseur** — traque les animaux sauvages en forêt, source de nourriture alternative (lié au système d'animaux sauvages)
- **Pêcheur** — pêche en bord de mer ou de rivière, nourriture sans dépendre des champs
- **Mineur** — extrait pierre et minerais en montagne, matériau de construction supérieur au bois
- **Herboriste** — cueille des plantes médicinales, produit des remèdes utilisables par les médecins
- **Éleveur** — s'occupe d'animaux domestiques, production lente mais régulière de nourriture

**Transformation**
- **Forgeron** — transforme le métal en outils qui augmentent l'efficacité des autres métiers
- **Meunier** — transforme le grain des fermiers en farine, étape intermédiaire dans la chaîne alimentaire
- **Boulanger** — transforme la farine en pain, nourriture qui se conserve mieux
- **Tailleur** — fabrique des vêtements qui protègent du froid, réduit la consommation de bois en hiver
- **Distillateur** — transforme les récoltes en alcool, produit de luxe et médicament de fortune
- **Tanneur** — travaille les peaux des animaux chassés en cuir, matériau pour outils et vêtements
- **Tisserand** — transforme les fibres végétales en tissu, matière première pour le tailleur
- **Ébéniste** — fabrique des meubles en bois travaillé, améliore la valeur des maisons

**Services**
- **Aubergiste** — accueille les habitants de passage, génère de la monnaie et favorise les rencontres sociales
- **Instituteur** — enseigne aux enfants, accélère leur développement et améliore leurs compétences adultes
- **Prêtre** — améliore l'humeur et la cohésion sociale, bénit les mariages et enterre les morts
- **Fossoyeur** — s'occupe des morts, maintient la mémoire des défunts et apaise le deuil des familles

**Commerce**
- **Marchand** — se déplace entre les villages pour acheter et revendre, crée des flux économiques

**Culture et mémoire**
- **Barde** — raconte des histoires, améliore durablement l'humeur d'un village, transmet les traditions oralement de génération en génération
- **Écrivain** — rédige soit des romans, soit des chroniques des événements importants de la communauté ; ses œuvres sont des objets persistants dans les snapshots
- **Peintre** — peint des paysages, des portraits d'habitants ou des scènes d'événements ; ses œuvres sont visibles sur la carte et persistent dans le temps
- **Sculpteur** — crée des monuments dans les villages, boost durable de réputation pour le commanditaire et de cohésion pour le village

## Ce qui reste à faire (du plus simple au plus complexe)

La priorité est de renforcer la simulation avant d'implémenter le dialogue joueur.

**1. Corrections immédiates (bugs connus)**
- `reculer_annee` dans `main.py` n'a pas de try/except
- `renover_maison` est un stub vide — les maisons vétustes ne sont jamais rénovées
- Les maisons en ruine (vétusté = 0) ne sont jamais démolies
- **L'herbe et les arbres poussent dans les rivières** — vérifier `carte_eau` lors de la génération et propagation de la flore

**2. Cycle jour/nuit visuel**
- Ajouter un cycle de couleur progressif à la carte en fonction de l'heure du jour
- Le rendu des terrains peut s'assombrir progressivement en fin d'après-midi et à la nuit, puis s'éclaircir le matin
- Améliore beaucoup l'immersion et rend le passage du temps visible

**3. Dijkstra généralisé**
- Remplacer tous les `calculer_chemin` et toutes les recherches de cible par une seule fonction `dijkstra` universelle
- Actuellement Dijkstra existe dans `habitant.py` mais `calculer_chemin` (BFS) est appelé en parallèle
- Généraliser garantit cohérence et coûts de pathfinding correctement pondérés partout

**4. Commerce amélioré**
- Quand un habitant a besoin d'une ressource, il se déplace pour l'acheter chez l'**ami le plus proche qui en a**
- Actuellement la recherche de vendeur est passive (attend les vendeurs en rayon de marché)
- Avec le Dijkstra généralisé, ce sera plus facile de chercher activement le meilleur vendeur

**5. Saisons comme paramètres continus**
- Les saisons ne doivent PAS déclencher des actions ponctuelles — elles modifient des paramètres ambiants consultés en continu par les habitants
- Exemples : rendement des récoltes (été > printemps > automne > hiver), consommation de bois (hiver élevée), horaires de socialisation (jours plus courts en hiver), vitesse de pousse des plantes
- Actuellement `_jour_suivant` déclenche des méthodes au changement de saison — ce pattern est à abandonner au profit de coefficients saisonniers

**6. Voyage dans le temps étendu**
- Déplacement de 1 jour, 1 an ou 10 ans en arrière et en avant (actuellement seulement 1 an en arrière)
- Les snapshots actuels sont annuels — il faudra aussi sauvegarder des états journaliers
- Attention : multiplier les snapshots a un coût mémoire, à surveiller

**7. Générateur de noms de familles**
- Système phonétique inspiré de la "machine à inventer des mots" de *Science Étonnante* (YouTube)
- Génération par chaînes de Markov ou tables de syllabes plutôt que pioche dans une liste fixe
- Autonome et facile à ajouter sans toucher au reste

**8. Héritage**
- Quand un habitant meurt, ses ressources et sa maison sont transmises en priorité à ses enfants
- Actuellement les ressources restent sur la famille mais la logique de transmission à la génération suivante n'est pas explicite

**9. Réputation**
- Un score global par habitant, visible de tous (distinct des relations bilatérales)
- Gagner de la réputation : vendre régulièrement, soigner, construire, aider
- En perdre : tricher, refuser de vendre, laisser mourir un voisin
- Influence les interactions sociales et commerciales

**10. Mémoire des lieux (en réserve)**
- Un habitant se souvient des endroits où il a trouvé de la nourriture ou du bois, et y retourne en priorité
- Utile surtout une fois les plantes devenues des objets avec états (meilleur champ, arbre mature connu)
- Pas prioritaire pour l'instant — à garder en tête pour ne pas fermer la porte architecturalement

**11. Plantes comme objets**
- Les arbres et les champs deviendront des objets avec un état (graine, pousse, mature, épuisé, etc.)
- La croissance s'étale sur plusieurs jours ou années, modulée par la saison
- Implique de remplacer `carte_forets` et `carte_champs` (grilles booléennes) par des grilles d'objets — changement architectural non trivial

**12. Animaux sauvages**
- Cerfs, sangliers, lapins dans les forêts — ils se reproduisent et peuvent être chassés
- Source de nourriture alternative, surtout utile en hiver ou en cas de mauvaise récolte
- Nécessite un nouveau type d'entité (ni habitant, ni famille) et un nouveau métier : chasseur

**13. Catastrophes naturelles**
- Incendies de forêt qui se propagent case par case, inondations liées aux rivières, sécheresses
- Rares mais mémorables — exactement le genre d'événement que le voyage dans le temps rend intéressant à observer ou prévenir
- L'incendie est le plus simple à implémenter (propagation similaire aux forêts existantes)

**14. Chemins naturels**
- Le passage répété des habitants sur l'herbe crée des sentiers (l'herbe ne repousse plus)
- Les sentiers ont un coût de déplacement réduit
- Le BFS actuel (coût uniforme) devra évoluer vers un BFS pondéré (Dijkstra ou A*) tenant compte du terrain : dénivelé, rivières, forêts, maisons, champs, sentiers

**15. Commerce maritime**
- Des bateaux de marchands arrivent périodiquement avec des ressources rares
- L'île est un vase clos — les habitants ne partent pas, mais des échanges ponctuels avec l'extérieur sont possibles
- Crée des opportunités économiques et des inégalités intéressantes entre familles proches ou loin du port

**16. Portraits génétiques**
- Chaque habitant a un portrait généré procéduralement selon ses gènes (couleur de peau, forme du visage, couleur des yeux, couleur des cheveux, etc.)
- Les traits sont hérités biologiquement des parents, avec des règles de dominance comme en génétique réelle
- Le portrait est affiché dans le panneau d'info à droite quand le joueur s'approche d'un habitant
- Les gènes doivent être sérialisés dans les snapshots et reconstruits au rewind

**17. Carnet du joueur**
- Interface persistante qui collecte les informations apprises par le joueur via les dialogues, les livres des écrivains, les chansons des bardes, etc.
- Fonctionne comme un Wikipedia de l'île qui se complète au fur et à mesure de l'exploration
- Le carnet **persiste à travers les voyages dans le temps** — c'est la mémoire du joueur, pas de la simulation
- Les informations qui ont changé suite à un voyage dans le temps apparaissent **barrées**
- Les informations qui sont peut-être devenues fausses (incertaines) apparaissent **en rouge**
- Lié au système de dialogue et aux œuvres des métiers culturels (Écrivain, Barde, Peintre)

**18. Lignées et arbre généalogique**
- Le jeu trace l'arbre généalogique de chaque famille sur plusieurs générations
- Visible par le joueur pour comprendre qui descend de qui
- Nécessite de conserver les habitants morts dans un historique (actuellement supprimés de `monde.habitants`)

**19. Choix de métier contextuel + ambitions**
- Le métier n'est plus choisi aléatoirement à 18 ans
- Chaque habitant naît avec des ambitions (s'enrichir, fonder une famille, devenir chef, explorer…)
- Le métier découle des ambitions, de la famille, et des besoins du village (manque de médecin, surpopulation de bûcherons…)
- Nécessite de bien définir comment les besoins du village sont calculés

**20. Conflits et tensions**
- Si les ressources manquent et les relations entre familles sont très négatives : vol, destruction de champs, expulsion
- Les conflits laissent des traces durables dans les relations et la réputation
- Rend le voyage dans le temps dramatiquement intéressant (prévenir une guerre, observer ses causes)

**21. Villages et villes**
- Les maisons regroupées forment des bourgs, puis des villages, puis des villes selon des seuils de population et de densité
- Les villages élisent un chef (lié aux ambitions et à la réputation)
- Implique une notion de territoire et de gouvernance

**22. Croyances et traditions**
- Chaque village développe organiquement des pratiques qui émergent des comportements répétés
- Exemples : un jour de repos fixe, un arbre sacré qu'on ne coupe jamais, un rituel de mariage propre au village
- Les traditions persistent de génération en génération et influencent les décisions des habitants
- Le système le plus complexe et le plus ambitieux — à envisager en dernier

**23. Graphisme pixel art**
- Passer à de vrais sprites rapprochés (style Stardew Valley / Pokémon)
- Guillan dessinera ses propres sprites — décision assumée
- À faire une fois la simulation stable

**24. Dialogue et influence du joueur**
- La pièce maîtresse du concept — pas encore implémentée
- Le joueur s'approche d'un habitant, lui parle, lui donne un conseil qui modifie sa trajectoire
- À implémenter une fois la simulation suffisamment riche pour que les conséquences soient intéressantes et lisibles

## Comment travailler avec moi

**Je suis en train d'apprendre Python à travers ce projet.**

- Procède **étape par étape**, une petite modification à la fois
- **Ne donne pas la solution directement** : pointe le problème avec une question, nomme le concept Python en jeu, et laisse-moi écrire le correctif moi-même
- Si tu repères un bug dans mon code, **indique-le sans le corriger** — pose une question qui m'aide à le trouver
- Explique le concept Python derrière chaque étape
- Ne propose jamais une refonte complète d'un coup
- Quand je t'envoie un fichier, c'est **le vrai fichier source**, pas une copie de test
- Si une suggestion entre en conflit avec mes choix de design, **demande-moi avant** de proposer une alternative — je défends mes décisions
- Préfère les solutions simples ; la complexité s'ajoute de façon incrémentale
- Je communique en français