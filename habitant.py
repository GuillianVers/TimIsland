from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Callable, Tuple, Any
from dataclasses import dataclass
import pygame
import random
import heapq

if TYPE_CHECKING:
    from famille import Famille
    from carte import Carte
    from monde import Monde

from flore import Arbre, Champ, Herbe
from maison import Maison, Chantier, Abri


PRENOMS_HOMMES : list[str] = ["Alain", "Bernard", "Claude", "David", "Emmanuel", "François", "Gérard", "Henri", "Ismaïl", "Jean", "Karim", "Luc", "Michel", "Nicolas", "Olivier", "Pascal", "Quentin", "Romain", "Stéphane", "Thierry", "Ugo", "Vincent", "William", "Xavier", "Yannick", "Zinedine"]
PRENOMS_FEMMES : list[str] = ["Alice", "Brigitte", "Caroline", "Delphine", "Élise", "Fanny", "Gaëlle", "Hélène", "Isabelle", "Julie", "Karine", "Laetitia", "Marie", "Nathalie", "Océane", "Pascale", "Sandrine", "Sophie", "Valérie", "Vanessa", "Virginie", "Yvonne", "Zoé"]
METIERS : list[str] = ["Fermier", "Fermier", "Fermier", "Bucheron", "Charpentier", "Medecin"]

RAYON_ACTION_BUCHERON : int = 5
TEMPS_DECOUPAGE_ARBRE : float = 7*60.0

RAYON_ACTION_CHARPENTIER : int = 10
TEMPS_CONSTRUCTION_MAISON : float = 7*7*60.0
TEMPS_RENOVATION_MAISON : float = 7*60.0

RAYON_ACTION_CEUILLETTE : int = 5
TEMPS_CULTIVER_CHAMPS : float = 60.0
TEMPS_PLANTER_CHAMPS : float = 2*60.0
TEMPS_CEUILLETTE : float= 4*60.0

RAYON_ACTION_MEDECINS : int = 20
TEMPS_SOINS : float = 60.0

RAYON_AMITIE : int = 10
TEMPS_SOCIALISATION : float = 60.0

TEMPS_DEJEUNER : float = 30.0
TEMPS_SOMMEIL : float = 7*60.0

class Besoin:

    def __init__(self, valeur : float, taux_augmentation : float, duree_alerte : float, duree_critique:float) -> None:
        self.valeur : float = valeur
        self.seuil_critique : float = 100.0
        self.taux_augmentation : float = taux_augmentation * 100 / duree_critique
        self.seuil_alerte : float = duree_alerte * 100 / duree_critique

class Habitant:

    _police : Optional[pygame.font.SysFont]= None

    @classmethod
    def police(cls) -> pygame.font.SysFont:
        if cls._police is None:
            cls._police = pygame.font.SysFont(None, 12)
        return cls._police

    _sprites : Optional[Dict[tuple[str, str], pygame.Surface]] = None

    @classmethod
    def charger_sprites(cls) -> None:
        if cls._sprites is not None:
            return
        feuille : pygame.Surface = pygame.image.load("sprite_habitant.png").convert_alpha()
        metiers : list[str] = ["Fermier", "Bucheron", "Charpentier", "Medecin", "enfant"]
        sexes : list[str] = ["Homme", "Femme"]
        cls._sprites = {}
        for row, sexe in enumerate(sexes):
            for col, metier in enumerate(metiers):
                rect = pygame.Rect(col * 8, row * 8, 8, 8)
                cls._sprites[(sexe, metier)] = feuille.subsurface(rect)

    @classmethod
    def get_sprite(cls, sexe : str, metier : str) -> pygame.surface:
        cls.charger_sprites()
        return cls._sprites.get((sexe, metier), cls._sprites[("Homme", "Fermier")])

    def __init__(self, famille: Famille, seed : int, position : tuple[int, int], age : int = 0, nom : str = None, arrivee : int = 0, sexe : str = None) -> None:       
        self.rng : random.Random = random.Random(seed)
        self.famille : Famille = famille
        
        self.nom : str = nom or ""
        self.sexe : str = self.rng.choice(["Homme", "Femme"]) if sexe is None else sexe
        if self.sexe == "Homme":
            self.prenom : str = self.rng.choice(PRENOMS_HOMMES)
        else:
            self.prenom : str = self.rng.choice(PRENOMS_FEMMES)
        self.age : int = age
        self.annee_arrivee : int = arrivee
        self.vivant : bool = True
        self.position : tuple[int, int] = position  # (x, y) sur la carte
        self.conjoint : Optional[Habitant] = None

        self.faim : Besoin = Besoin(0.0, 1.0, 12*60.0, 24*60.0)  # faim augmente de 1 par minute, alerte à 12h, critique à 24h
        self.fatigue : Besoin = Besoin(0.0, 1.0, 16*60.0, 24*60.0)  # fatigue augmente de 1 par minute, alerte à 16h, critique à 24h
        self.solitude : Besoin = Besoin(0.0, 1.0, 24*60.0, 7*24*60.0)  # solitude augmente de 1 par minute, alerte à 24h, critique à 7*24h

        self.humeur : str = "heureux"
        self.affame : bool = False
        self.malade : bool = False
        self.blessure : bool = False
        self.metier : str = self.rng.choice(METIERS) if age >= 18 else "enfant"  # les enfants n'ont pas de métier

        self.relations : dict[Habitant] = {}  # pour stocker les relations avec d'autres habitants (amis, ennemis, etc.)
        self.amour : Habitant = None

        self.action : str = "dormir"  # états: chercher_arbre, couper_arbre, chercher_champs, planter_champ, recolter_champ, chercher_cueillette, cueillir, chercher_chantier, construire, renover, chercher_patient, soigner, chercher_ami, socialiser, chercher_maison, dejeuner, chercher_abri, dormir, errer
        self.timer_recherche : float = 60.0
        self.timer_deplacement : float = 0.0
        self.chemin : list[Tuple[int, int]] = []
        self.cible: Optional[Tuple[int, int]] = None
        self.timer_action : float = 0.0
        self.client : Optional[Famille] = None

        self.commande_maison : Optional[int] = None

        self.couleur : Tuple[int, int, int] = (225,220,0)  # couleur par défaut pour les habitants
        
#-----------------------------------------------------------
    #Cycle Journalier
#-----------------------------------------------------------

    def activation(self, monde : Monde, dt_jeu : float) -> None :
        heure : int = monde.heure
        self.mettre_a_jour_besoin(monde, dt_jeu)
        if self.action is None:
            self.chercher_activite(monde, dt_jeu, heure)

         # Dispatch vers l'état actuel
        match self.action:
            case "chercher_champs": self.chercher_champs(monde, dt_jeu)
            case "cultiver_champs": self.cultiver_champs(monde, dt_jeu)
            case "chercher_terrain": self.chercher_terrain(monde, dt_jeu) 
            case "planter_champs" : self.planter_champs(monde, dt_jeu)
            case "chercher_cueillette" : self.chercher_ceuillette(monde, dt_jeu)
            case "cueillir": self.cueillir(monde, dt_jeu)

            case "chercher_arbre": self.chercher_arbre(monde, dt_jeu)
            case "couper_arbre": self.couper_bois(monde, dt_jeu)

            case "chercher_chantier_construction" : self.chercher_chantier_construction(monde, dt_jeu)
            case "construire_maison": self.construire_maison(monde, dt_jeu)
            case "chercher_chantier_renovation" : self.chercher_chantier_renovation(monde, dt_jeu)
            case "renover": self.renover_maison(monde, dt_jeu)

            case "chercher_patient": self.chercher_patient(monde, dt_jeu)
            case "soigner": self.soigner(monde, dt_jeu)

            case "chercher_ami" : self.chercher_amis(monde, dt_jeu)
            case "chercher_nouvel_ami" : self.chercher_nouvel_ami(monde, dt_jeu)
            case "socialiser": self.socialiser(monde, dt_jeu)

            case "pause_dejeuner" : self.pause_dejeuner(monde, dt_jeu)
            case "dejeuner": self.dejeuner(monde, dt_jeu)
            case "acheter_nourriture" : self.acheter_nourriture(monde, dt_jeu)

            case "chercher_domicile" : self.chercher_domicile(monde, dt_jeu)
            case "construire_abri" : self.construire_abri(monde, dt_jeu)
            case "acheter_bois" : self.acheter_bois(monde, dt_jeu)
            case "deplacer_abri" : self.deplacer_abri(monde, dt_jeu)
            case "dormir": self.dormir(monde, dt_jeu)
            case None : self.errer(monde, dt_jeu)

    def mettre_a_jour_besoin(self, monde : Monde, dt_jeu : float) -> None:
        self.faim.valeur += self.faim.taux_augmentation * dt_jeu
        self.fatigue.valeur += self.fatigue.taux_augmentation * dt_jeu
        self.solitude.valeur = min(100, self.solitude.valeur + self.solitude.taux_augmentation * dt_jeu)

        if self.faim.valeur >= self.faim.seuil_critique:
            self.mort(monde)
        elif self.fatigue.valeur >= self.fatigue.seuil_critique:
            self.cible = None
            self.chemin = []
            self.action = "dormir"
        elif self.solitude.valeur >= self.solitude.seuil_critique:
            self.cible = None
            self.chemin = []
            self.humeur = "triste"
            self.action = "chercher_ami"
        
        elif self.faim.valeur >= self.faim.seuil_alerte:
            if self.action != "pause_dejeuner" and self.action != "dejeuner" and self.action != "acheter_nourriture":
                self.cible = None
                self.chemin = []
                self.action = "pause_dejeuner"
        elif self.fatigue.valeur >= self.fatigue.seuil_alerte:
            if self.action != "chercher_domicile" and self.action != "dormir":
                self.cible = None
                self.chemin = []
                self.action = "chercher_domicile"
        elif self.solitude.valeur >= self.solitude.seuil_alerte:
            if self.action is None:
                self.cible = None
                self.chemin = []
                self.action = "chercher_ami"

    def chercher_activite(self, monde : Monde, dt_jeu : float, heure : int) -> None:
        if self.action is None:
            if 7 <= heure < 17:
                match self.metier:
                    case "Bucheron":
                        self.action = "chercher_arbre"
                    case "Fermier":
                        self.action = "chercher_champs"
                    case "Charpentier":
                        self.action = "chercher_chantier_construction"
                    case "Medecin":
                        self.action = "chercher_patient"
                    case "enfant":
                        self.action = "chercher_ami"
            elif 17 <= heure < 22:
                self.action = "chercher_ami"
            else:  # 22 <= heure or heure < 7
                self.action = "chercher_domicile"
#-----------------------------------------------------------
    #Deplacements
#-----------------------------------------------------------

    def cout_case(self, monde : Monde, sx : int, sy : int, dx : int, dy : int) -> Optional[float]:
        nx : int = sx + dx
        ny : int = sy + dy
        if not (0 <= nx < monde.carte.taille and 0 <= ny < monde.carte.taille):
            return None
        cout : Optional[float] = monde.carte.carte_couts[ny][nx]
        if cout is None:
            return None
        denivele : float = monde.carte.carte_hauteurs[ny][nx] - monde.carte.carte_hauteurs[sy][sx]
        if denivele > 0:
            return cout + denivele * 10
        return cout

    def dijkstra(self, monde : Monde, depart : Tuple[int, int], est_cible : Callable[[int, int], bool], cout_max = 50) -> Tuple[List[Tuple[int, int]], Optional[Tuple[int, int]]]:
        if est_cible(depart[0], depart[1]):
            return[], depart
        file : List[Tuple[float, Tuple[int, int]]] = [(0, depart)]
        venu_de : Dict[Tuple[int, int], Optional[Tuple[int, int]]] = {depart: None}
        cout : Dict[Tuple[int, int], float] = {depart : 0}
        while file:
            cout_actuel, (x, y) = heapq.heappop(file)
            if cout_actuel > cout_max:
                break
            if est_cible(x, y):
                cible : Tuple[int, int] = (x, y)
                chemin : List[tuple[int, int]] = []
                while (x, y) != depart:
                    chemin.append((x, y))
                    (x, y) = venu_de[(x, y)]
                chemin.reverse()
                return chemin, cible
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = self.cout_case(monde, x, y, dx, dy)
                if c is None:
                    continue
                voisin : Tuple[int, int] = (x+dx, y+dy)
                nouveau_cout : float = cout_actuel + c
                if monde.index_positions.get(voisin, []) and monde.carte.carte_maisons[voisin[1]][voisin[0]] is not None:
                    continue
                if voisin not in cout or nouveau_cout < cout[voisin]:
                    cout[voisin] = nouveau_cout
                    venu_de[voisin] = (x, y)
                    heapq.heappush(file, (nouveau_cout, voisin))
        return[], None

    def a_star(self, monde : Monde, depart, arrivee):
        if depart == arrivee:
            return[], depart
        heuristique = lambda x, y : abs(x - arrivee[0]) + abs(y - arrivee[1])
        file = [(0, depart)]
        venu_de = {depart: None}
        cout = {depart : 0}
        while file:
            _, (x, y) = heapq.heappop(file)
            cout_actuel = cout[(x, y)]
            if (x, y) == arrivee:
                chemin = []
                case = (x, y)
                while case != depart:
                    chemin.append(case)
                    case = venu_de[case]
                chemin.reverse()
                return chemin, (x, y)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c = self.cout_case(monde, x, y, dx, dy)
                if c is None:
                    continue
                voisin = (x+dx, y+dy)
                nouveau_cout = cout_actuel + c
                if monde.index_positions.get(voisin, []) and monde.carte.carte_maisons[voisin[1]][voisin[0]] is not None:
                    continue
                if voisin not in cout or nouveau_cout < cout[voisin]:
                    cout[voisin] = nouveau_cout
                    venu_de[voisin] = (x, y)
                    heapq.heappush(file, (nouveau_cout + heuristique(*voisin), voisin))
        return[], None

    def dans_la_carte(self, monde : Monde, position : Tuple[int, int]) -> bool :
        if 0 <= position[0] < monde.carte.taille and 0 <= position[1] < monde.carte.taille:
            return True
        else:
            return False

    def se_deplacer(self, monde : Monde, dt_jeu : float) -> None :
        self.timer_deplacement += dt_jeu
        while self.timer_deplacement >= 1.0 and self.chemin:
            self.timer_deplacement -= 1.0
            self.position = self.chemin.pop(0)
            if isinstance(monde.carte.carte_flore[self.position[1]][self.position[0]], Herbe):
                if monde.carte.carte_flore[self.position[1]][self.position[0]].niveau >1:
                    monde.carte.carte_flore[self.position[1]][self.position[0]].niveau -= 1
                else:
                    monde.carte.carte_flore[self.position[1]][self.position[0]] = None
       
#-----------------------------------------------------------
    #Travail
#-----------------------------------------------------------

# ------------------- Fermiers -----------------------------

    def chercher_champs(self, monde : Monde, dt_jeu : float) -> None :
        if self.cible is None:
            if isinstance(self.famille.maison, Maison) :
                # chercher un champ mur dont on est proprio
                est_cible : Callable[[int, int], bool] = lambda x, y: (
                    isinstance(monde.carte.carte_flore[y][x], Champ)
                    and monde.carte.carte_flore[y][x].proprietaire is self.famille                    
                    and monde.carte.carte_flore[y][x].jours_restants <= 0
                )
                self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
                if self.cible is None:
                    #Chercher un terrain pour planter près de la maison
                    self.action = "chercher_terrain"
            else:
                #Pas de Maison, Donc chercher ceuillette
                self.action = "chercher_ceuillette"
        elif self.chemin == [] and self.position == self.cible:
            # arrivé : passer à l'état d'action
            self.action = "cultiver_champs"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def cultiver_champs(self, monde : Monde, dt_jeu : float) -> None :
        if isinstance (self.famille.maison, Maison):
            champ = monde.carte.carte_flore[self.position[1]][self.position[0]]
            if isinstance(champ, Champ) and champ.jours_restants <= 0 :
                champ.progression_recolte += dt_jeu
                if champ.progression_recolte >= TEMPS_CULTIVER_CHAMPS:
                    habitant_present = monde.index_positions.get((self.position[0],self.position[1]),[])
                    for habitant in habitant_present:
                        if habitant.action == "cultiver_champs":
                            self.famille.nourriture += 5 // max(1, len(habitant_present))
                    self.famille.nourriture += 5 % max(1, len(habitant_present))
                    champ = None
                else:
                    return
        self.action = None
        self.cible = None

    def chercher_terrain(self, monde : Monde, dt_jeu : float) -> None :
        if self.cible is None:
            if isinstance(self.famille.maison, Maison) :
                #Chercher un terrain pour planter près de la maison
                est_cible_terrain : Callable[[int, int], bool] = lambda x, y: (
                    monde.carte.verif_plaine((x,y))
                    or (isinstance(monde.carte.carte_flore[y][x], Champ) 
                        and monde.carte.carte_flore[y][x].progression_semis < TEMPS_PLANTER_CHAMPS)
                )
                _, pos_terrain = self.dijkstra(monde, self.famille.maison.position, est_cible_terrain)
                if pos_terrain:
                    self.chemin, self.cible = self.a_star(monde, self.position, pos_terrain)
                if self.cible is None:
                    #Pas de terrains libre, ceuillette
                    self.action = "chercher_cueillette"
            else:
                #Pas de Maison, Donc chercher ceuillette
                self.action = "chercher_cueillette"
        elif self.chemin == [] and self.position == self.cible:
            # arrivé : passer à l'état d'action
            self.action = "planter_champs"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def planter_champs(self, monde : Monde, dt_jeu : float) -> None:
        if isinstance(self.famille.maison, Maison):
            terrain_choisi = monde.carte.carte_flore[self.position[1]][self.position[0]]
            if isinstance(terrain_choisi, Champ):
                if terrain_choisi.progression_semis < TEMPS_PLANTER_CHAMPS:
                    terrain_choisi.progression_semis += dt_jeu
                    return
            elif monde.carte.verif_plaine(self.position):
                monde.carte.carte_flore[self.position[1]][self.position[0]] = Champ(self.famille)
        self.action = None
        self.cible = None

    def chercher_ceuillette(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            est_cible : Callable[[int, int], bool] = lambda x, y: any(
                self.dans_la_carte(monde, (x + dx, y + dy))
                and isinstance(monde.carte.carte_flore[y + dy][x + dx], Arbre)
                and monde.carte.carte_flore[y + dy][x + dx].fruits >= 1
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
            if self.cible is None:
                self.action = None
        elif self.chemin == [] and self.position == self.cible:
            # arrivé : passer à l'état d'action
            self.action = "cueillir"
            self.timer_action = 0.0
        else: 
            self.se_deplacer(monde, dt_jeu)

    def cueillir(self, monde : Monde, dt_jeu : float) -> None:
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            (nx, ny) = (self.position[0] + dx, self.position[1] + dy)
            if self.dans_la_carte(monde, (nx, ny)):
                if isinstance(monde.carte.carte_flore[ny][nx], Arbre) and monde.carte.carte_flore[ny][nx].fruits >= 1 :
                    self.timer_action += dt_jeu
                    if self.timer_action >= TEMPS_CEUILLETTE:
                        self.famille.nourriture += 1
                        monde.carte.carte_flore[ny][nx].fruits -= 1
                        self.timer_action = 0.0
                        self.cible = None
                        self.action = None

# ------------------- Bucheron -----------------------------

    def chercher_arbre(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            # chercher une case adjacente à un arbre niveau >= 7
            est_cible : Callable[[int, int], bool] = lambda x, y: any(
                self.dans_la_carte(monde, (x + dx, y + dy))
                and isinstance(monde.carte.carte_flore[y + dy][x + dx], Arbre)
                and monde.carte.carte_flore[y + dy][x + dx].niveau >= 7
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
            if self.cible is None:
                self.action = None
        elif self.chemin == [] and self.position == self.cible:
            # arrivé : passer à l'état d'action
            self.action = "couper_arbre"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def couper_bois(self, monde : Monde, dt_jeu : float) -> None:
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            (nx, ny) = (self.position[0] + dx, self.position[1] + dy)
            if self.dans_la_carte(monde, (nx, ny)):
                if isinstance(monde.carte.carte_flore[ny][nx], Arbre) and monde.carte.carte_flore[ny][nx].niveau >= 7:
                    arbre = monde.carte.carte_flore[ny][nx]
                    arbre.coupe += dt_jeu
                    if  arbre.coupe >= arbre.niveau * 60 :
                        bucherons : List[Habitant] = []
                        for vx, vy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                            cx = nx + vx
                            cy = ny + vy
                            for h in monde.index_positions.get((cx, cy), []):
                                if h.action == "couper_arbre":
                                    bucherons.append(h)
                        for b in bucherons:
                            b.famille.bois += arbre.niveau // max (1, len(bucherons))
                            b.cible = None
                            b.action = None
                        self.famille.bois += arbre.niveau % max (1, len(bucherons))
                        monde.carte.carte_flore[ny][nx] = None
                    return
        self.cible = None
        self.action = None

# ------------------- Chantiers -----------------------------

    def chercher_chantier_construction(self, monde : Monde, dt_jeu : float) -> None:
        rayon_action = RAYON_ACTION_CHARPENTIER       
        chantiers_construction : list[Famille] = []
        if self.client:
            est_cible = lambda x, y : (
                isinstance(monde.carte.carte_maisons[y][x], Chantier)
                and monde.carte.carte_maisons[y][x].maitre_oeuvre == self
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
        if self.cible is None:
            # Touver un une famille qui projette de construire une maison
            for dx in range(-rayon_action, rayon_action):
                for dy in range(-rayon_action, rayon_action):
                    nx = self.position[0] + dx
                    ny = self.position[1] + dy
                    for habitant in monde.index_positions.get((nx, ny), []):
                        if habitant.famille.commande_maison is not None and habitant.famille not in chantiers_construction:
                            chantiers_construction.append(habitant.famille)
            if chantiers_construction:
                chantiers_construction = sorted(chantiers_construction, key=lambda h: (self.relations.get(h.chef_famille, 0), h.chef_famille.prenom, h.chef_famille.nom), reverse=True)
                self.client = chantiers_construction[0]
                est_cible_spot = lambda x, y: monde.carte.verif_plaine((x, y))
                _, pos_chantier = self.dijkstra(monde, self.client.chef_famille.position, est_cible_spot, cout_max= 200)
                if pos_chantier is None: 
                    self.action = "chercher_chantier_renovation"
                    return
                chantier = Chantier(pos_chantier, self.client.commande_maison, self.client, self)
                monde.carte.carte_maisons[pos_chantier[1]][pos_chantier[0]] = chantier
                self.client.commande_maison = None
                self.chemin, self.cible = self.a_star(monde, self.position, pos_chantier)
            else:
                # Pas de chantier de construction, recherche de chantiers de renovation
                self.action = "chercher_chantier_renovation"
        elif self.chemin == [] and self.position == self.cible:
            # arrivé, debut du chantier
            self.action = "construire_maison"
            self.timer_action = 0.0    
        self.se_deplacer(monde, dt_jeu)

    def construire_maison(self, monde : Monde, dt_jeu : float) -> None:
        #Récupérér le chantier via la cible
        chantier = monde.carte.carte_maisons[self.cible[1]][self.cible[0]]
        if not isinstance(chantier, Chantier):
            self.action = None
            self.cible = None
            return
        # Faire Progresser le chantier
        chantier.progression_construction += dt_jeu
        if chantier.progression_construction >= TEMPS_CONSTRUCTION_MAISON:
            #Remplacer chantier par une vrai maison
            maison = Maison(self.cible, chantier.valeur)
            self.famille.monnaie += chantier.valeur
            chantier.client.maison = maison
            chantier.client.emmenager(maison)
            monde.maisons.append(maison)
            monde.carte.carte_maisons[self.cible[1]][self.cible[0]] = maison
            self.client = None
            self.cible = None
            self.action = None
        
    def chercher_chantier_renovation(self, monde : Monde, dt_jeu : float) -> None :     
        if self.cible is None:
            # Touver une maison à renover
            est_cible = lambda x, y : (
                isinstance(monde.carte.carte_maisons[y][x], Maison)
                and monde.carte.carte_maisons[y][x].vetuste <= 0.5 
                and monde.carte.carte_maisons[y][x].occupants.monnaie >= 5
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
            if self.cible is None:
                self.action is None
                return
            self.client = monde.carte.carte_maisons[self.cible[1]][self.cible[0]].occupants
        elif self.chemin == [] and self.position == self.cible:
            # arrivé, debut du chantier
            self.action = "renover"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def renover_maison(self, monde : Monde, dt_jeu : float) -> None:
        if self.client is None:
            return
        if isinstance(monde.carte.carte_maisons[self.position[1]][self.position[0]], Maison):
            self.timer_action += dt_jeu
            if self.timer_action >= TEMPS_RENOVATION_MAISON:
                prix_renovation = self.client.maison.valeur //2
                self.client.monnaie -= prix_renovation
                self.famille.monnaie += prix_renovation
                self.client.maison.vetuste = min(1.0, self.client.maison.vetuste * 2)
            else:
                return
        self.client = None
        self.cible = None
        self.action = None


# ------------------- Medecins -----------------------------

    def chercher_patient(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            # Touver un habitant malade
            est_cible : Callable[[int, int], bool] = lambda x, y : any(
                h.malade
                for h in monde.index_positions.get((x, y), [])
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible, cout_max=RAYON_ACTION_MEDECINS * 3)
            if self.cible is None:
                self.action = "chercher_amis"
        elif self.chemin == [] and self.position == self.cible:
            self.action = "soigner"
            self.timer_action = 0.0
        else: 
            self.se_deplacer(monde, dt_jeu)

    def soigner(self, monde : Monde, dt_jeu : float) -> None:
        for h in monde.index_positions.get(self.position, []):
            if h.malade:
                self.timer_action += dt_jeu
                if self.timer_action >= TEMPS_SOINS:
                    for _ in range(5):
                        if h.famille.monnaie >=1:
                            self.famille.monnaie += 1
                            h.famille.monnaie -=1
                    h.malade = False
                    h.relations[self] = h.relations.get(self, 0) + 0.3
                    self.cible = None
                    self.action = None
                    return
                    
#-----------------------------------------------------------
    #Consommer
#-----------------------------------------------------------
    def pause_dejeuner(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            if isinstance(self.famille.maison, Maison) or isinstance(self.famille.maison, Abri) :
                arrivee = self.famille.maison.position
                self.chemin, self.cible = self.a_star(monde, self.position, arrivee)
            else:
                self.action = "construire_abri"
        elif self.chemin == [] and self.cible == self.position:
            self.action = "dejeuner"
            self.timer_action = 0.0
        else: 
            self.se_deplacer(monde, dt_jeu)

    def dejeuner (self, monde : Monde, dt_jeu : float) -> None:
        self.timer_action += dt_jeu
        if self.timer_action >= TEMPS_DEJEUNER:
            if self.famille.nourriture >= 1:
                self.famille.nourriture -= 1
                self.faim.valeur -= 40.0
                self.action = None
            else : 
                self.action = "acheter_nourriture"
            self.timer_action = 0.0
            self.cible = None

#-----------------------------------------------------------
    #Commerce
#-----------------------------------------------------------

    def acheter_nourriture(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            # Chercher un habitant qui vend de la nourriture
            arrivee = None
            for ami in self.relations:
                if ami.famille.nourriture >= len(ami.famille.membres) and ami.famille != self.famille:
                    arrivee = ami.famille.chef_famille.position
                    break
            if arrivee is None:
                self.action = "chercher_nouvel_ami"
            else:
                self.chemin, self.cible = self.a_star(monde, self.position, arrivee)
            if self.cible is None:
                self.action = "chercher_nouvel_ami"
        elif self.chemin == [] and self.cible == self.position:
            # arrivé : passer à l'état d'action
            if self.famille.monnaie >= 1:
                for voisin in monde.index_positions.get(self.position, []):
                    if voisin in self.relations and voisin.famille.nourriture >= len(voisin.famille.membres) and voisin.famille != self.famille:
                        voisin.famille.nourriture -= 1
                        self.famille.nourriture += 1
                        self.famille.monnaie -= 1
                        voisin.famille.monnaie += 1
                        self.relations[voisin] = self.relations.get(voisin, 0) + 0.1
                        self.action = "pause_dejeuner"
                        break
                if self.action != "pause_dejeuner":
                    self.action = None
            else:
                self.action = "chercher_ceuillette"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def acheter_bois(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            # Chercher un habitant qui vend de la nourriture
            arrivee = None
            for ami in self.relations:
                if ami.famille.bois >= 5 and ami.famille != self.famille:
                    arrivee = ami.famille.chef_famille.position
                    break
            if arrivee is None:
                self.action = "chercher_nouvel_ami"
            else:
                self.chemin, self.cible = self.a_star(monde, self.position, arrivee)
            if self.cible is None:
                self.action = "chercher_nouvel_ami"
        elif self.chemin == [] and self.cible == self.position:
            # arrivé : passer à l'état d'action
            if self.famille.monnaie >= 1:
                for voisin in monde.index_positions.get(self.position, []):
                    if voisin in self.relations and voisin.famille.bois >= 5 and voisin.famille != self.famille:
                        voisin.famille.bois -= 1
                        self.famille.bois += 1
                        self.famille.monnaie -= 1
                        voisin.famille.monnaie += 1
                        self.relations[voisin] = self.relations.get(voisin, 0) + 0.1
                        self.action = "chercher_domicile"
                        return
                if self.action != "chercher_domicile":
                    self.action = "chercher_arbre"
            else:
                self.action = "chercher_arbre"
        else: 
            self.se_deplacer(monde, dt_jeu)
        
#-----------------------------------------------------------
    #Domicile
#-----------------------------------------------------------

    def chercher_domicile(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            if isinstance(self.famille.maison, Maison) :
                arrivee = self.famille.maison.position
            elif isinstance(self.famille.maison, Abri) : 
                self.action = "deplacer_abri"
                return
            else:
                self.action = "construire_abri"
                return
            if arrivee is None:
                arrivee = self.position  # rester sur place
            self.chemin, self.cible = self.a_star(monde, self.position, arrivee)
        elif self.chemin == [] and self.cible == self.position:
            self.action = "dormir"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def deplacer_abri(self, monde : Monde, dt_jeu : float) -> None:
        if self.cible is None:
            if isinstance(self.famille.maison, Abri):
                self.cible = self.famille.maison.position
                self.chemin, self.cible = self.a_star(monde, self.position, self.cible)
            else:
                self.action = None
                return
        elif self.chemin == [] and self.position == self.cible:
            self.famille.detruire_abri(monde)
            self.action = "construire_abri"
            return
        else:
            self.se_deplacer(monde, dt_jeu)

    def construire_abri(self, monde: Monde, dt_jeu : float) -> None:
        # Si la famille a les moyens de commander une maison, elle en commande une.
        if self.famille.commande_maison is None and self.famille.monnaie >= 5 and self.famille.bois >= 5 and self.famille.chef_famille == self :
            self.famille.commander_maison(monde)
        # En attendant on construit un abri
        if self.famille.maison is None and self == self.famille.membres[0] :
            if self.cible is None:
                pos_abri = self.famille.position_abri(monde)
                self.chemin, self.cible = self.a_star(monde, self.position, pos_abri)
            elif self.chemin == [] and self.cible == self.position:
                abri = Abri(self.position, self.famille)
                monde.maisons.append(abri)
                monde.carte.carte_maisons[abri.position[1]][abri.position[0]] = abri
                self.famille.emmenager(abri)
                self.action = None
            return
    
    def dormir(self, monde : Monde, dt_jeu : float) -> None:
        if self.fatigue.valeur <= self.fatigue.seuil_alerte:
            self.action = "chercher_ami"
            return
        self.fatigue.valeur -= self.fatigue.taux_augmentation * dt_jeu * 2  # dormir réduit la fatigue plus rapidement
        if self.fatigue.valeur <= 0 :
            if self.famille.chef_famille == self:
                if self.famille.bois >= 1:
                    self.famille.bois -= 1
                    self.action = None
                elif self.famille.monnaie >= 1:
                    self.action = "acheter_bois"
                else:
                    self.famille.rng.choice(self.famille.membres).malade = True
                    self.action = None
            else:
                self.action = None
                
#-----------------------------------------------------------
    #Vieillir
#-----------------------------------------------------------

    def errer(self, monde : Monde, dt_jeu : float) -> None :
        if self.cible is None: 
            dx, dy = self.rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            arrivee = self.position[0] + dx, self.position[1] + dy
            if (self.dans_la_carte(monde, arrivee)
                    and monde.carte.carte_couts[arrivee[1]][arrivee[0]] is not None):
                self.chemin, self.cible = self.a_star(monde, self.position, arrivee)
        elif self.chemin == [] and self.position == self.cible:
            self.cible = None
        self.se_deplacer(monde, dt_jeu)

    def vieillir(self, monde : Monde) -> None :
        self.age +=1
        if self.malade: #consequence de maladie
            if self.rng.random() < 0.1:
                self.mort(monde)
                return
        if self.age > 80:
            self.mort(monde)
            return
        if self.rng.random() < 0.005:  # 0.5% de chance de mourir d'accident chaque année
            self.mort(monde)
            return
        if self.rng.random() < 0.2:
            self.humeur = self.rng.choice(["triste", "heureux"])
        if self.age == 18:
            self.metier = self.rng.choice(METIERS)  # choisir un métier à l'âge adulte
      
    def mort(self, monde : Monde) -> None :
        self.vivant = False
        monde.habitants.remove(self)
        if self.conjoint:
            self.conjoint.conjoint = None
        for h in monde.habitants:
            h.relations.pop(self, None)
        self.famille.retirer_membre(self, monde)

#-----------------------------------------------------------
    #Social
#-----------------------------------------------------------

    def chercher_amis(self, monde : Monde, dt_jeu : float) -> None :
        if self.cible is None:
            meilleurs_amis = sorted(self.relations, key=lambda h: (self.relations[h], h.prenom, h.nom), reverse=True)
            if meilleurs_amis:
                for ami in meilleurs_amis:
                    self.chemin, self.cible = self.a_star(monde, self.position, ami.position)
                    if self.cible:
                        break
                if self.cible is None:
                    self.action = "chercher_nouvel_ami"
            else:
                self.action = "chercher_nouvel_ami"
        elif self.chemin == [] and self.cible == self.position:
            # arrivé : passer à l'état d'action
            self.action = "socialiser"
        else: 
            self.se_deplacer(monde, dt_jeu)

    def socialiser(self, monde : Monde, dt_jeu : float) -> None :
        self.timer_action += dt_jeu
        self.solitude.valeur -= self.solitude.taux_augmentation * dt_jeu * 10
        if self.timer_action >= TEMPS_SOCIALISATION:
            for dx, dy in [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx = self.position[0] + dx
                ny = self.position[1] + dy
                for habitant in monde.index_positions.get((nx, ny), []):
                    if habitant not in self.famille.membres:
                        self.relations[habitant] = self.relations.get(habitant, 0) + self.rng.random() * 2 -1
            if len(self.relations) > self.age :
                meilleurs_amis = sorted(self.relations, key=lambda h: (self.relations[h], h.prenom, h.nom), reverse=True)
                self.relations = {h: self.relations[h] for h in meilleurs_amis[:self.age]}
            self.timer_action = 0.0
            self.cible = None
            self.action = None

    def chercher_nouvel_ami(self, monde : Monde, dt_jeu : float) -> None : 
        ecart_age = self.age//4
        if self.cible is None:
            est_cible = lambda x, y: any(
                self.age - ecart_age <= h.age <= self.age + ecart_age
                for h in monde.index_positions.get((x, y), [])
            )
            self.chemin, self.cible = self.dijkstra(monde, self.position, est_cible)
        elif self.chemin == [] and self.cible == self.position:
            # arrivé : passer à l'état d'action
            self.action = "socialiser"
        else: 
            self.se_deplacer(monde, dt_jeu)
        pass

    def chercher_amour(self, monde : Monde):
        if self.conjoint is not None or self.age < 18:
            return
        pretendants = {}
        for ami in self.relations:
            if ami.sexe != self.sexe:
                if max(18, self.age - 15) <= ami.age <= self.age +15:
                    if not ami.conjoint:
                        if ami.famille is not self.famille:
                           pretendants[ami] = self.relations[ami]
        if not pretendants:
            return
        pretendants = sorted(pretendants, key=lambda h: (pretendants[h], h.prenom, h.nom), reverse=True)
        self.amour = pretendants[0]
        if self.amour.conjoint is None and self.amour.relations.get(self, 0) > 0:
            self.mariage(monde, self.amour)
        else: 
            self.amour.relations[self] = self.amour.relations.get(self, 0) + 0.3 #Drague

    def mariage(self, monde : Monde, amour : Habitant) -> None :
        if self.sexe == "Homme":
            homme = self
            femme = amour
        else:
            homme = amour
            femme = self
        if homme.famille is femme.famille:
            return
        homme.conjoint = femme
        femme.conjoint = homme
        homme.amour = None
        femme.amour = None
        nouvelle_maison = None
        ancienne_famille = femme.famille
        if ancienne_famille.chef_famille == femme:
            famille_femme = []
            nouvelle_maison = ancienne_famille.maison
            for membre in list(ancienne_famille.membres):
                famille_femme.append(membre)
                ancienne_famille.retirer_membre(membre, monde)
        else: 
            famille_femme = [femme]
            ancienne_famille.retirer_membre(femme, monde)
        if homme.famille.chef_famille == homme:
            for membre in famille_femme:
                homme.famille.ajouter_membre(membre)
            if isinstance(homme.famille.maison, Maison):
                if nouvelle_maison and homme.famille.maison.valeur <= nouvelle_maison.valeur:
                    homme.famille.emmenager(nouvelle_maison)
        else:
            from famille import Famille
            homme.famille.retirer_membre(homme, monde)
            nouvelle_famille = Famille(homme, homme.rng.randint(0, 99999), homme.nom)
            monde.familles.append(nouvelle_famille)
            for membre in famille_femme:
                nouvelle_famille.ajouter_membre(membre)
            


#-----------------------------------------------------------
    #Rendu
#-----------------------------------------------------------


    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int):
        x, y = self.position
        vx : int = (x - cam_x) * taille_case
        vy : int = (y - cam_y) * taille_case
        surface.blit(Habitant.get_sprite(self.sexe, self.metier), (vx, vy))