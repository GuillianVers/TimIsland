from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Callable, Tuple, Any
from enum import Enum, auto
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

RAYON_AMITIE : int = 10
TEMPS_SOCIALISATION : float = 60.0

TEMPS_DEJEUNER : float = 30.0
TEMPS_SOMMEIL : float = 7*60.0

class Besoin:

    def __init__(self, valeur : float, taux : float, duree_alerte : float, duree_critique:float) -> None:
        self.valeur : float = valeur
        self.seuil_critique : float = 100.0
        self.taux : float = taux
        self.duree_alerte : float = duree_alerte
        self.duree_critique : float = duree_critique
        self.taux_augmentation : float = self.taux * 100 / self.duree_critique
        self.seuil_alerte : float = self.duree_alerte * 100 / self.duree_critique

    def snapshot(self) -> Dict:
        return {
            "valeur" : self.valeur,
            "seuil_critique" : self.seuil_critique,
            "taux" : self.taux,
            "duree_alerte" : self.duree_alerte,
            "duree_critique" : self.duree_critique,
            "taux_augmentation" : self.taux_augmentation,
            "seuil_alerte" : self.seuil_alerte
        }
    
    def restaurer_snapshot(self, snapshot : Dict) -> None:
        self.valeur = snapshot["valeur"]
        self.seuil_critique = snapshot["seuil_critique"]
        self.taux  = snapshot["taux"]
        self.duree_alerte = snapshot["duree_alerte"]
        self.duree_critique = snapshot["duree_critique"]
        self.taux_augmentation = snapshot["taux_augmentation"]
        self.seuil_alerte = snapshot["seuil_alerte"]

class Metiers:

    def __init__(self, nom : str, rayon_action : int, duree_travail : float, action_initiale : str):
        self.nom : str = nom
        self.rayon_action : int = rayon_action 
        self.duree_travail : float = duree_travail
        self.action_initiale : str = action_initiale

    def copier(self):
        return Metiers(self.nom, self.rayon_action, self.duree_travail, self.action_initiale)

class Etat(Enum):
    MARCHER = auto()
    EXPLORER = auto()
    CULTIVER = auto()
    CHERCHER_CHAMPS = auto()
    PLANTER_CHAMPS = auto()
    CHERCHER_TERRAIN = auto()
    CUEILLETTE = auto()
    CHERCHER_CUEILLETTE = auto()



FERMIER =       Metiers("Fermier",      5,      60.0,       Etat.CULTIVER)
BUCHERON =      Metiers("Bucheron",     5,      60.0,       "chercher_arbre")
CHARPENTIER =   Metiers("Charpentier",  10,     7*60.0,     "chercher_chantier_construction")
MEDECIN =       Metiers("Medecin",      20,     60.0,       "chercher_patient")
ENFANT =        Metiers("Enfant",       5,      4*60.0,     "chercher_ami")

TIRAGE_METIERS = [FERMIER]
LISTE_METIERS = [FERMIER, BUCHERON, CHARPENTIER, MEDECIN, ENFANT]

class Action:

    def __init__(self, action : Optional[str], cible : Optional[tuple[int, int]]) -> None:
        self.action : Optional[str] = action
        self.cible : Optional[tuple[int, int]] = cible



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
        metiers : list[str] = ["Fermier", "Bucheron", "Charpentier", "Medecin", "Enfant"]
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

    def __init__(self, famille: Famille, seed : int, position : tuple[int, int], age : int = 0, arrivee : int = 0, sexe : str = None) -> None:       
        self.rng : random.Random = random.Random(seed)
        self.famille : Famille = famille
        
        self.sexe : str = self.rng.choice(["Homme", "Femme"]) if sexe is None else sexe
        if self.sexe == "Homme":
            self.prenom : str = self.rng.choice(PRENOMS_HOMMES)
        else:
            self.prenom : str = self.rng.choice(PRENOMS_FEMMES)
        self.age : int = age
        self.annee_arrivee : int = arrivee
        self.position : tuple[int, int] = position  # (x, y) sur la carte
        self.conjoint : Optional[Habitant] = None

        self.faim : Besoin = Besoin(0.0, 1.0, 12*60.0, 24*60.0)  # faim augmente de 1 par minute, alerte à 12h, critique à 24h
        self.fatigue : Besoin = Besoin(0.0, 1.0, 16*60.0, 24*60.0)  # fatigue augmente de 1 par minute, alerte à 16h, critique à 24h
        self.solitude : Besoin = Besoin(0.0, 1.0, 24*60.0, 7*24*60.0)  # solitude augmente de 1 par minute, alerte à 24h, critique à 7*24h

        self.humeur : str = "heureux"
        self.affame : bool = False
        self.malade : bool = False
        self.blessure : bool = False
        self.metier : Metiers = self.rng.choice(TIRAGE_METIERS) if age >= 18 else ENFANT  # les enfants n'ont pas de métier

        self.relations : dict[Habitant] = {}  # pour stocker les relations avec d'autres habitants (amis, ennemis, etc.)
        self.amour : Habitant = None

        self.pile_actions : list[Action] = [Action(self.metier.action_initiale, None)]
        self.timer_recherche : float = 60.0
        self.timer_deplacement : float = 0.0
        self.chemin : list[Tuple[int, int]] = []
        self.timer_action : float = 0.0
        self.client : Optional[Famille] = None
  
    @property
    def action(self) -> Etat | None :
        return self.pile_actions[-1].action if self.pile_actions else None

    @action.setter
    def action(self, action : Etat | None) -> None:
        self.pile_actions[-1].action = action
    
    @property
    def cible(self) -> tuple[int, int] | None:
        return self.pile_actions[-1].cible if self.pile_actions else None
    
    @cible.setter
    def cible(self, cible : tuple[int, int]) -> None:
        self.pile_actions[-1].cible = cible

    def interrompre_action(self, action : str, cible : tuple[int, int] | None = None) -> None:
        self.pile_actions.append(Action(action, cible)) 
        self.chemin = []

    def reprendre_action(self) -> None:
        self.pile_actions.pop()
        self.chemin = []

    def voisins(self, monde: Monde) -> list[Habitant]:
        voisins = []
        for dx, dy in [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx = self.position[0] + dx
            ny = self.position[1] + dy
            for habitant in monde.index_positions.get((nx, ny), []):
                voisins.append(habitant)
        return voisins


#-----------------------------------------------------------
    #Cycle Journalier
#-----------------------------------------------------------

    def activation(self, monde : Monde, dt_jeu : float) -> None :
        self.mettre_a_jour_besoin(monde, dt_jeu)
        if self.famille is None:
            return
        if self.action is None:
            self.chercher_activite(monde, dt_jeu)
        self.socialiser(monde)

         # Dispatch vers l'état actuel
        match self.action:
            case Etat.CULTIVER : self.cultiver(monde, dt_jeu)
            case Etat.CHERCHER_CHAMPS : self.chercher_champs(monde)
            case Etat.CHERCHER_TERRAIN: self.chercher_terrain(monde) 
            case Etat.PLANTER_CHAMPS : self.planter_champs(monde, dt_jeu)
            case Etat.CHERCHER_CUEILLETTE : self.chercher_cueillette(monde)
            case Etat.CUEILLETTE : self.cueillette(monde, dt_jeu)

            case "chercher_arbre": self.chercher_arbre(monde)
            case "couper_arbre": self.couper_bois(monde, dt_jeu)

            case "chercher_chantier_construction" : self.chercher_chantier_construction(monde)
            case "construire_maison": self.construire_maison(monde, dt_jeu)
            case "chercher_chantier_renovation" : self.chercher_chantier_renovation(monde)
            case "renover": self.renover_maison(monde, dt_jeu)

            case "chercher_patient": self.chercher_patient(monde)
            case "soigner": self.soigner(monde, dt_jeu)

            case "chercher_ami" : self.chercher_ami(monde)
            case "chercher_nouvel_ami" : self.chercher_nouvel_ami(monde)
            case "vie_sociale" : self.vie_sociale(monde)

            case "repas" : self.repas()
            case "manger": self.manger(dt_jeu)
            case "chercher_vendeur_nourriture" : self.chercher_vendeur_nourriture(monde)
            case "acheter_nourriture" : self.acheter_nourriture(monde)

            case "chercher_domicile" : self.chercher_domicile()
            case "chercher_position_abri" : self.chercher_position_abri(monde)
            case "construire_abri" : self.construire_abri(monde)
            case "chauffer_maison" : self.chauffer_maison()
            case "chercher_vendeur_bois" : self.chercher_vendeur_bois(monde)
            case "acheter_bois" : self.acheter_bois(monde)
            case "deplacer_abri" : self.deplacer_abri(monde)
            case "dormir": self.dormir(monde, dt_jeu)

            case Etat.MARCHER: self.marcher(monde, dt_jeu)
            case Etat.EXPLORER : self.explorer(monde)

    def mettre_a_jour_besoin(self, monde : Monde, dt_jeu : float) -> None:
        self.faim.valeur += self.faim.taux_augmentation * dt_jeu
        self.fatigue.valeur += self.fatigue.taux_augmentation * dt_jeu
        self.solitude.valeur = min(100, self.solitude.valeur + self.solitude.taux_augmentation * dt_jeu)

        if self.faim.valeur >= self.faim.seuil_critique:
            self.mort(monde) # mort de faim
        elif self.fatigue.valeur >= self.fatigue.seuil_critique and not any(a.action == "dormir" for a in self.pile_actions) :
            self.interrompre_action("dormir") #s'endort sur place
        elif self.solitude.valeur >= self.solitude.seuil_critique and not any(a.action == "vie_sociale" for a in self.pile_actions) :
            self.interrompre_action("vie_sociale") #recherche deseperement de la compagnie
        
        elif self.faim.valeur >= self.faim.seuil_alerte:
            if not any(a.action in ("repas", "manger") for a in self.pile_actions) :
                self.interrompre_action("repas")
        elif self.fatigue.valeur >= self.fatigue.seuil_alerte:
            if not any(a.action in ("chercher_domicile", "dormir") for a in self.pile_actions):
                self.interrompre_action("chercher_domicile")
        elif self.solitude.valeur >= self.solitude.seuil_alerte:
            if self.action is None:
                self.interrompre_action("chercher_ami")

    def chercher_activite(self, monde : Monde, dt_jeu : float) -> None:
        heure : int = monde.heure
        if self.action is None:
            if 7 <= heure < 17:
                self.interrompre_action(self.metier.action_initiale)
            else:
                self.interrompre_action("vie_sociale")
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

    def marcher(self, monde : Monde, dt_jeu: float) -> None :
        if self.position == self.cible:
            self.reprendre_action()
            return
        if self.chemin == []:
            self.chemin, arrivee = self.a_star(monde, self.position, self.cible)
            if arrivee is None:
                self.pile_actions = [Action(self.metier.action_initiale, None)]
                self.chemin = []
                return
        self.se_deplacer(monde, dt_jeu)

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

    def cultiver(self, monde : Monde, dt_jeu : float) -> None :
        if isinstance (self.famille.maison, Maison):
            champ = monde.carte.carte_flore[self.position[1]][self.position[0]]
            if isinstance(champ, Champ) and champ.jours_restants <= 0 :
                champ.progression_recolte += dt_jeu
                if champ.progression_recolte >= champ.temps_recolte:
                    habitant_present = monde.index_positions.get((self.position[0],self.position[1]),[])
                    for habitant in habitant_present:
                        if habitant.action == Etat.CULTIVER:
                            self.famille.nourriture += 5 // max(1, len(habitant_present))
                    self.famille.nourriture += 5 % max(1, len(habitant_present))
                    monde.carte.carte_flore[self.position[1]][self.position[0]] = None
                    self.reprendre_action()
                else:
                    return
            else:
                self.interrompre_action(Etat.CHERCHER_CHAMPS)
                return
        else:
            self.interrompre_action(Etat.CUEILLETTE)
            return
        
    def chercher_champs(self, monde : Monde) -> None :
        if isinstance(self.famille.maison, Maison) :
            # chercher un champ mur dont on est proprio
            est_cible : Callable[[int, int], bool] = lambda x, y: (
                isinstance(monde.carte.carte_flore[y][x], Champ)
                and monde.carte.carte_flore[y][x].proprietaire is self.famille                    
                and monde.carte.carte_flore[y][x].jours_restants <= 0
            )
            _, cible = self.dijkstra(monde, self.position, est_cible)
            if cible is None:
                #Chercher un terrain pour planter près de la maison
                self.action = Etat.PLANTER_CHAMPS
                return
            self.reprendre_action()
            self.interrompre_action(Etat.MARCHER, cible)
        else:
            #Pas de Maison, Pas de champs possibles
            self.reprendre_action()
            return

    def planter_champs(self, monde : Monde, dt_jeu : float) -> None:
        if isinstance(self.famille.maison, Maison):
            terrain_actuel = monde.carte.carte_flore[self.position[1]][self.position[0]]
            if isinstance(terrain_actuel, Champ) and terrain_actuel.progression_semis < terrain_actuel.temps_semis:
                    terrain_actuel.progression_semis += dt_jeu
                    if terrain_actuel.progression_semis >= terrain_actuel.temps_semis:
                        self.reprendre_action()
                    return
            elif self.plantable(monde, self.position):
                monde.carte.carte_flore[self.position[1]][self.position[0]] = Champ(self.famille)
                return
            else:
                self.interrompre_action(Etat.CHERCHER_TERRAIN)
        else:
            self.reprendre_action()

    def chercher_terrain(self, monde : Monde) -> None :
        if isinstance(self.famille.maison, Maison) :
            # On cherche si des champs n'ont pas fini d'etre planté
            est_cible_champ : Callable[[int, int], bool] = lambda x, y: (
                isinstance(monde.carte.carte_flore[y][x], Champ)
                and monde.carte.carte_flore[y][x].proprietaire == self.famille
                and monde.carte.carte_flore[y][x].progression_semis < monde.carte.carte_flore[y][x].temps_semis
            )
            _, cible = self.dijkstra(monde, self.position, est_cible_champ)
            if cible:
                self.reprendre_action()
                self.interrompre_action(Etat.MARCHER, cible)
                return
            else:
                #Chercher un terrain pour planter près de la maison
                est_cible_terrain : Callable[[int, int], bool] = lambda x, y: (
                    self.plantable(monde, (x,y))
                )
                _, cible = self.dijkstra(monde, self.famille.maison.position, est_cible_terrain)
                if cible:
                    self.reprendre_action()
                    self.interrompre_action(Etat.MARCHER, cible)
                    return
                else:
                    #Pas de terrains libre, ceuillette
                    self.reprendre_action()
                    self.action = Etat.CUEILLETTE
                    return
        else:
            #Pas de Maison, Pas de Terrains
            self.reprendre_action()
            return

    def plantable(self, monde : Monde,  position : tuple[int, int]) -> bool :
        if isinstance(self.famille.maison, Maison):
            if monde.carte.verif_plaine(position):
                for dx in range(-1, 2):
                    for dy in range(-1, 2):
                        nx = position[0] + dx
                        ny = position[1] + dy
                        if self.famille.maison.position == (nx, ny):
                            return True
                        elif isinstance(monde.carte.carte_flore[ny][nx], Champ) and monde.carte.carte_flore[ny][nx].proprietaire == self.famille:
                            return True
        return False

    def cueillette(self, monde : Monde, dt_jeu : float) -> None:
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            (nx, ny) = (self.position[0] + dx, self.position[1] + dy)
            if self.dans_la_carte(monde, (nx, ny)):
                if isinstance(monde.carte.carte_flore[ny][nx], Arbre) and monde.carte.carte_flore[ny][nx].fruits >= 1 :
                    self.timer_action += dt_jeu
                    if self.timer_action >= self.metier.duree_travail :
                        self.famille.nourriture += 1
                        monde.carte.carte_flore[ny][nx].fruits -= 1
                        self.timer_action = 0.0
                        self.reprendre_action()
                        return
                    return
        self.interrompre_action(Etat.CHERCHER_CUEILLETTE)                     

    def chercher_cueillette(self, monde : Monde) -> None:
        est_cible : Callable[[int, int], bool] = lambda x, y: any(
            self.dans_la_carte(monde, (x + dx, y + dy))
            and isinstance(monde.carte.carte_flore[y + dy][x + dx], Arbre)
            and monde.carte.carte_flore[y + dy][x + dx].fruits >= 1
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
        )
        _, cible = self.dijkstra(monde, self.position, est_cible)
        if cible is None:
            self.reprendre_action()
            self.interrompre_action(Etat.EXPLORER)
            return
        self.reprendre_action()
        self.interrompre_action(Etat.MARCHER, cible)


# ------------------- Bucheron -----------------------------

    def chercher_arbre(self, monde : Monde) -> None:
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
            return
        self.action = "couper_arbre"
        self.interrompre_action("marcher", self.cible)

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

    def chercher_chantier_construction(self, monde : Monde) -> None:
        rayon_action = self.metier.rayon_action 
        chantiers_construction : list[Famille] = []
        # Touver un une famille qui projette de construire une maison
        for dx in range(-rayon_action, rayon_action):
            for dy in range(-rayon_action, rayon_action):
                nx = self.position[0] + dx
                ny = self.position[1] + dy
                for habitant in monde.index_positions.get((nx, ny), []):
                    if habitant.famille.commande_maison is not None and habitant.famille not in chantiers_construction:
                        chantiers_construction.append(habitant.famille)
        if chantiers_construction:
            chantiers_construction = sorted(chantiers_construction, key=lambda h: (self.relations.get(h.chef_famille, 0), h.chef_famille.prenom, h.nom), reverse=True)
            self.client = chantiers_construction[0]
            est_cible_spot = lambda x, y: monde.carte.verif_plaine((x, y))
            _, pos_chantier = self.dijkstra(monde, self.client.chef_famille.position, est_cible_spot, cout_max= 200)
            if pos_chantier is None: 
                self.action = "chercher_chantier_renovation"
                return
            chantier = Chantier(pos_chantier, self.client.commande_maison, self.client, self)
            monde.carte.carte_maisons[pos_chantier[1]][pos_chantier[0]] = chantier
            self.client.commande_maison = None
            self.cible = pos_chantier
        else:
            # Pas de chantier de construction, recherche de chantiers de renovation
            self.action = "chercher_chantier_renovation"
            return
        self.action = "construire_maison"
        self.interrompre_action("marcher", self.cible)

    def construire_maison(self, monde : Monde, dt_jeu : float) -> None:
        #Récupérér le chantier via la cible
        chantier = monde.carte.carte_maisons[self.cible[1]][self.cible[0]]
        if not isinstance(chantier, Chantier):
            self.action = None
            self.cible = None
            return
        # Faire Progresser le chantier
        chantier.progression_construction += dt_jeu
        if chantier.progression_construction >= self.metier.duree_travail * chantier.valeur:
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
        
    def chercher_chantier_renovation(self, monde : Monde) -> None :     
        # Touver une maison à renover
        est_cible = lambda x, y : (
            isinstance(monde.carte.carte_maisons[y][x], Maison)
            and monde.carte.carte_maisons[y][x].vetuste <= 0.5 
            and monde.carte.carte_maisons[y][x].occupants.monnaie >= 5
        )
        _, self.cible = self.dijkstra(monde, self.position, est_cible)
        if self.cible is None:
            self.interrompre_action("errer")
            return
        self.client = monde.carte.carte_maisons[self.cible[1]][self.cible[0]].occupants
        self.action = "renover"
        self.interrompre_action("marcher", self.cible)

    def renover_maison(self, monde : Monde, dt_jeu : float) -> None:
        if self.client is None:
            return
        if isinstance(monde.carte.carte_maisons[self.position[1]][self.position[0]], Maison):
            self.timer_action += dt_jeu
            if self.timer_action >= self.metier.duree_travail:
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

    def chercher_patient(self, monde : Monde) -> None:
        # Touver un habitant malade
        est_cible : Callable[[int, int], bool] = lambda x, y : any(
            h.malade
            for h in monde.index_positions.get((x, y), [])
        )
        _, self.cible = self.dijkstra(monde, self.position, est_cible, cout_max = self.metier.rayon_action * 3)
        if self.cible is None:
            self.action = "chercher_ami"
            return
        self.action = "soigner"
        self.timer_action = 0.0
        self.interrompre_action("marcher", self.cible)

    def soigner(self, monde : Monde, dt_jeu : float) -> None:
        for h in monde.index_positions.get(self.position, []) :
            if h.malade :
                self.timer_action += dt_jeu
                if self.timer_action >= self.metier.duree_travail :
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
    def repas (self) -> None:
        if self.famille.nourriture < 1:
            if self.famille.monnaie < 1 :
                self.interrompre_action("cueillette")
                return
            else:
                self.interrompre_action("acheter_nourriture")
                return
        else:
            if isinstance(self.famille.maison, Maison | Abri):
                self.cible = self.famille.maison.position
                self.action = "manger"
                self.timer_action = 0.0
                self.interrompre_action("marcher", self.cible)
                return
            else:
                self.interrompre_action("chercher_position_abri")
                return

    def manger (self, dt_jeu : float) -> None:
        if self.famille.nourriture >= 1:
            self.timer_action += dt_jeu
            if self.timer_action >= TEMPS_DEJEUNER:
                self.timer_action = 0.0
                self.famille.nourriture -= 1
                self.faim.valeur -= 40.0
                self.reprendre_action()
        else : 
            self.action = "repas"
            return

    def chauffer_maison(self) -> None:
        if self.famille.bois < 1 :
            if self.famille.monnaie <1 :
                self.reprendre_action()
                return
            else:
                self.interrompre_action("acheter_bois")
                return
        else:
            self.famille.bois -= 1
            self.famille.maison.faire_feu()
            self.reprendre_action()

#-----------------------------------------------------------
    #Commerce
#-----------------------------------------------------------

    def acheter_nourriture(self, monde : Monde) -> None:
        if self.famille.monnaie >= 1:
            if self.voisins(monde):
                for voisin in self.voisins(monde):
                    if voisin in self.relations and voisin.famille.nourriture >= len(voisin.famille.membres) and voisin.famille != self.famille and voisin.action != "dormir" :
                        voisin.famille.nourriture -= 1
                        self.famille.nourriture += 1
                        self.famille.monnaie -= 1
                        voisin.famille.monnaie += 1
                        self.relations[voisin] = self.relations.get(voisin, 0) + 0.1
                        self.reprendre_action()
                        return
            self.interrompre_action("chercher_vendeur_nourriture")
            return
        self.cible = None
        self.action = "chercher_cueillette"

    def chercher_vendeur_nourriture (self, monde : Monde) -> None:
        # Chercher un habitant qui vend de la nourriture
        arrivee = None
        for ami in self.relations:
            if ami.famille.nourriture >= len(ami.famille.membres) and ami.famille != self.famille:
                arrivee = ami.famille.chef_famille.position
                break
        if arrivee is None:
            self.interrompre_action("chercher_nouvel_ami")
            return
        else:
            _, cible = self.a_star(monde, self.position, arrivee)
            self.cible = cible
        if self.cible is None:
            self.interrompre_action("chercher_nouvel_ami")
            return
        self.reprendre_action()
        self.interrompre_action("marcher", cible)

    def acheter_bois(self, monde : Monde) -> None:
        # arrivé : passer à l'état d'action
        if self.famille.monnaie >= 1:
            if self.voisins(monde):
                for voisin in self.voisins(monde):
                    if voisin in self.relations and voisin.famille.bois >= 5 and voisin.famille != self.famille:
                        voisin.famille.bois -= 1
                        self.famille.bois += 1
                        self.famille.monnaie -= 1
                        voisin.famille.monnaie += 1
                        self.relations[voisin] = self.relations.get(voisin, 0) + 0.1
                        self.reprendre_action()
                        return
            self.interrompre_action("chercher_vendeur_bois")
            return
        self.reprendre_action()

    def chercher_vendeur_bois (self, monde : Monde) -> None:
        # Chercher un habitant qui vend de la nourriture
        arrivee = None
        for ami in self.relations:
            if ami.famille.bois >= 5 and ami.famille != self.famille:
                arrivee = ami.famille.chef_famille.position
                break
        if arrivee is None:
            self.interrompre_action("chercher_nouvel_ami")
            return
        else:
            _, cible = self.a_star(monde, self.position, arrivee)
            self.cible = cible
        if self.cible is None:
            self.interrompre_action("chercher_nouvel_ami")
            return
        self.reprendre_action()
        self.interrompre_action("marcher", cible)        
#-----------------------------------------------------------
    #Domicile
#-----------------------------------------------------------

    def chercher_domicile(self) -> None:
        if isinstance(self.famille.maison, Maison) :
            maison = self.famille.maison
            if self.position == maison.position :
                self.action = "dormir"
                if maison.chauffage_restant == 0.0:
                    self.interrompre_action("chauffer_maison")
                    return
            else:
                self.interrompre_action("marcher", self.famille.maison.position)
                return
        elif isinstance(self.famille.maison, Abri) : 
            self.action = "deplacer_abri"
            self.interrompre_action("marcher", self.famille.maison.position)
            return
        else:
            self.action = "chercher_position_abri"
            return

    def deplacer_abri(self, monde : Monde) -> None:
        self.famille.detruire_abri(monde)
        self.action = "chercher_position_abri"
        return

    def chercher_position_abri(self, monde: Monde) -> None:
        # Si la famille a les moyens de commander une maison, elle en commande une.
        if self.famille.commande_maison is None and self.famille.monnaie >= 5 and self.famille.bois >= 5 and self.famille.chef_famille == self :
            self.famille.commander_maison(monde)
        # En attendant on construit un abri
        self.cible = self.famille.position_abri(monde)
        if self.cible is None:
            self.interrompre_action("errer")
            return
        self.action = "construire_abri"
        self.interrompre_action("marcher", self.cible)
    
    def construire_abri(self, monde : Monde) -> None:
        if self.famille.maison:
            self.reprendre_action()
            return
        elif monde.carte.carte_maisons[self.position[1]][self.position[0]] is None:
            abri = Abri(self.position, self.famille)
            monde.maisons.append(abri)
            monde.carte.carte_maisons[abri.position[1]][abri.position[0]] = abri
            self.famille.emmenager(abri)
            self.reprendre_action()
            return
        else:
            self.action = "chercher_position_abri"
            return
    
    def dormir(self, monde : Monde, dt_jeu : float) -> None:
        self.fatigue.valeur -= self.fatigue.taux_augmentation * dt_jeu * 2  # dormir réduit la fatigue plus rapidement
        if self.malade == False: #on ne retombe pas malade si on l'est deja
            if isinstance(monde.carte.carte_maisons[self.position[1]][self.position[0]], (Maison, Abri)): 
                logement : Abri | Maison = monde.carte.carte_maisons[self.position[1]][self.position[0]]
                if logement.chauffage_restant == 0.0  and monde.saison != "Été" and (monde.heure >= 22 or monde.heure < 6) : #On tombe malade si la maison n'est pas chauffé la nuit (sauf l'été)
                    if self.rng.random () < self.age / 100:
                        self.malade = True
            elif monde.saison == "Hiver" or (monde.heure >= 22 or monde.heure < 6): #On peut tomber malade si on dort dehors la nuit ou en hiver
                if self.rng.random () < self.age / 100:
                    self.malade = True
        if self.fatigue.valeur <= 0 : #On se reveille quand le faigue retombe à zero
            self.reprendre_action()
                
#-----------------------------------------------------------
    #Vieillir
#-----------------------------------------------------------

    def explorer(self, monde : Monde) -> None :
        arrivee = (self.position[0] + self.rng.randint(-10, +10), self.position[1] + self.rng.randint(-10, +10))
        _, cible = self.a_star(monde, self.position, arrivee)
        if self.cible:
            self.reprendre_action()
            self.interrompre_action(Etat.MARCHER, cible)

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
            self.metier = self.rng.choice(TIRAGE_METIERS)  # choisir un métier à l'âge adulte
      
    def mort(self, monde : Monde) -> None :
        if self.conjoint:
            self.conjoint.conjoint = None
        for f in monde.familles:
            for h in f.membres:
                h.relations.pop(self, None)
        self.famille.retirer_membre(self, monde)

#-----------------------------------------------------------
    #Social
#-----------------------------------------------------------

    def vie_sociale(self, monde : Monde) -> None:
        accompagne = self.socialiser(monde)
        if accompagne == False: 
            #Si on est pas accompagné, on cherche des amis
            self.interrompre_action("chercher_ami")
            return
        else:
            self.socialiser(monde)
        if self.solitude.valeur <= 0.0:
            self.reprendre_action()
            return

    def chercher_ami(self, monde : Monde) -> None :
        meilleurs_amis = sorted(self.relations, key=lambda h: (self.relations[h], h.prenom, h.famille.nom), reverse=True)
        self.cible = None
        if meilleurs_amis:
            for ami in meilleurs_amis:
                if ami.action == "vie_sociale":
                    _, cible = self.a_star(monde, self.position, ami.position)
                    self.cible = cible
                if self.cible:
                    break
            if self.cible is None:
                self.reprendre_action()
                self.interrompre_action("chercher_nouvel_ami")
                return
        else:
            self.reprendre_action()
            self.interrompre_action("chercher_nouvel_ami")
            return
        self.reprendre_action()
        self.interrompre_action("marcher", cible)

    def chercher_nouvel_ami(self, monde : Monde) -> None : 
        ecart_age = self.age//4
        est_cible = lambda x, y: any(
            self.age - ecart_age <= h.age <= self.age + ecart_age
            for h in monde.index_positions.get((x, y), [])
        )
        _, cible = self.dijkstra(monde, self.position, est_cible)
        self.cible = cible
        if self.cible is None:
            self.interrompre_action("errer")
            return
        self.reprendre_action()
        self.interrompre_action("marcher", cible)

    def socialiser(self, monde : Monde) -> bool :
        accompagne = False
        for habitant in self.voisins(monde):
            if habitant not in self.famille.membres and habitant.action != "dormir" :
                qualite_moment = self.rng.random()
                self.relations[habitant] = self.relations.get(habitant, 0) + qualite_moment * 2 -1
                self.solitude.valeur -= self.solitude.taux_augmentation * qualite_moment 
                accompagne = True
        if len(self.relations) > self.age :
            meilleurs_amis = sorted(self.relations, key=lambda h: (self.relations[h], h.prenom, h.famille.nom), reverse=True)
            self.relations = {h: self.relations[h] for h in meilleurs_amis[:self.age]}
        return accompagne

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
        surface.blit(Habitant.get_sprite(self.sexe, self.metier.nom), (vx, vy))

#-----------------------------------------------------------
    #Snapshot
#-----------------------------------------------------------

    def snapshot(self) -> dict:
        return {
            "id": id(self),
            "rng": self.rng.getstate(),
            "prenom": self.prenom,
            "sexe": self.sexe,
            "age": self.age,
            "annee_arrivee": self.annee_arrivee,
            "position": self.position,
            "metier": self.metier.nom if self.metier else None,
            "famille_id": id(self.famille) if self.famille else None,
            "conjoint_id": id(self.conjoint) if self.conjoint else None,
            "relations": {id(h): score for h, score in self.relations.items()},
            "malade": self.malade,
            "humeur": self.humeur,
            "pile_actions": [{"action": a.action, "cible": a.cible} for a in self.pile_actions],
            "action": self.action,
            "cible": self.cible,
            "chemin": self.chemin,
            "timer_action": self.timer_action,
            "timer_deplacement": self.timer_deplacement,
            "faim": self.faim.snapshot(),
            "fatigue": self.fatigue.snapshot(),
            "solitude": self.solitude.snapshot(),
            "amour_id": id(self.amour) if self.amour else None,
            "timer_recherche" : self.timer_recherche
        }
    
    def restaurer_snapshot(self, snapshot: dict, hab_map: dict, fam_map: dict) -> None:
        self.rng = random.Random()
        self.rng.setstate(snapshot["rng"])
        self.prenom = snapshot["prenom"]
        self.sexe = snapshot["sexe"]
        self.age = snapshot["age"]
        self.annee_arrivee = snapshot["annee_arrivee"]
        self.position = tuple(snapshot["position"])
        self.metier = next((m for m in LISTE_METIERS if m.nom == snapshot["metier"]), None)
        self.famille = fam_map.get(snapshot["famille_id"])
        self.conjoint = hab_map.get(snapshot["conjoint_id"])
        self.relations = {hab_map.get(hid): score for hid, score in snapshot["relations"].items()}
        self.malade = snapshot["malade"]
        self.humeur = snapshot["humeur"]
        self.pile_actions = [Action(a["action"], tuple(a["cible"]) if a["cible"] else None) for a in snapshot["pile_actions"]]
        self.action = snapshot["action"]
        self.cible = tuple(snapshot["cible"]) if snapshot["cible"] else None
        self.chemin = [tuple(pos) for pos in snapshot["chemin"]]
        self.timer_action = snapshot["timer_action"]
        self.timer_deplacement = snapshot["timer_deplacement"]
        self.faim = Besoin(0.0, 1.0, 12*60.0, 24*60.0)
        self.fatigue = Besoin(0.0, 1.0, 16*60.0, 24*60.0)
        self.solitude = Besoin(0.0, 1.0, 24*60.0, 7*24*60.0)
        self.faim = Besoin.__new__(Besoin)
        self.faim.restaurer_snapshot(snapshot["faim"])
        self.fatigue = Besoin.__new__(Besoin)
        self.fatigue.restaurer_snapshot(snapshot["fatigue"])
        self.solitude = Besoin.__new__(Besoin)
        self.solitude.restaurer_snapshot(snapshot["solitude"])
        self.amour = hab_map.get(snapshot["amour_id"])
        self.client = None
        self.timer_recherche = snapshot["timer_recherche"]