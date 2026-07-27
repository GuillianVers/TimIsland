from __future__ import annotations
from typing import TYPE_CHECKING, Optional, ClassVar
import pygame
if TYPE_CHECKING:
    from famille import Famille
    from habitant import Habitant

TEMPS_CHAUFFAGE = 24 * 60.0

class Maison:

    _sprites : ClassVar[Optional[dict[str,pygame.Surface]]] = None

    @classmethod
    def charger_sprites(cls) -> None :
        if cls._sprites is not None:
            return
        feuille : pygame.Surface = pygame.image.load("sprite_maison.png").convert_alpha()
        types : list[str] = ["Abri", "Maison", "Chantier"]
        cls._sprites : dict[str, pygame.Surface] = {}
        for col, type in enumerate(types):
                rect : pygame.Rect = pygame.Rect(col * 8, 0, 8, 8)
                cls._sprites[type] = feuille.subsurface(rect)

    @classmethod
    def get_sprite(cls, type) -> pygame.Surface :
        cls.charger_sprites()
        return cls._sprites.get(type, cls._sprites["Maison"])


    def __init__(self, position : tuple[int, int], valeur_initiale : float):
        self.position : tuple[int, int] = position
        self.valeur_initiale : float = valeur_initiale
        self.valeur : float = self.valeur_initiale
        self.occupants : Optional[Famille] = None
        self.vetuste : float= 1.0  # 1 = neuve, 0 = en ruine
        self.chauffage_restant : float = 0.0

    def vieillir(self) -> None :
        if self.occupants is None :
            self.vetuste = max(0, self.vetuste - 0.05)  # la maison vieillit de 5% chaque année si vide
        else:
            self.vetuste  = max(0, self.vetuste - 0.01)  # la maison vieillit de 1% chaque année
        self.valeur = self.valeur_initiale * self.vetuste  # la valeur diminue avec la vétusté

    def refroidir(self, dt_jeu : float) -> None : 
        self.chauffage_restant = max(self.chauffage_restant - dt_jeu, 0.0)

    def faire_feu(self) -> None:
        self.chauffage_restant += TEMPS_CHAUFFAGE

    def ajouter_occupant(self, famille : Famille) -> None :
        self.occupants = famille

    def retirer_occupant(self, famille : Famille) -> None :
        if self.occupants == famille:
            self.occupants = None

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int) -> None:
        x, y = self.position
        vx : int = (x - cam_x) * taille_case
        vy : int = (y - cam_y) * taille_case
        surface.blit(Maison.get_sprite("Maison"), (vx, vy))
    
    def snapshot(self) -> dict:
        return {
            "id": id(self),
            "type": "Maison",
            "position": self.position,
            "valeur_initiale": self.valeur_initiale,
            "valeur": self.valeur,
            "vetuste": self.vetuste,
            "occupants_id": id(self.occupants) if self.occupants else None,
            "chauffage_restant" : self.chauffage_restant
        }
    
    def restaurer_snapshot(self, snapshot : dict, famille_map : dict) -> None:
        self.position = tuple(snapshot["position"])
        self.valeur_initiale = snapshot["valeur_initiale"]
        self.valeur = snapshot["valeur"]
        self.vetuste = snapshot["vetuste"]
        occupants_id : Optional[int] = snapshot.get("occupants_id")
        self.occupants = famille_map.get(occupants_id) if occupants_id is not None else None
        self.chauffage_restant = snapshot["chauffage_restant"]

class Abri:
    def __init__(self, position : tuple[int, int], famille : Famille) -> None:
        self.position : tuple[int, int] = position
        self.occupants : Optional[Famille] = famille  # pour compatibilité avec emmenager
        self.chauffage_restant : float = 0.0

    def refroidir(self, dt_jeu : float) -> None : 
        self.chauffage_restant = max(self.chauffage_restant - dt_jeu * 2, 0.0)

    def faire_feu(self) -> None:
        self.chauffage_restant += TEMPS_CHAUFFAGE

    def ajouter_occupant(self, famille : Famille) -> None :
        self.occupants = famille

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int) :
        x, y = self.position
        vx = (x - cam_x) * taille_case
        vy = (y - cam_y) * taille_case
        surface.blit(Maison.get_sprite("Abri"), (vx, vy))

    def snapshot(self) -> dict:
        return {
            "id": id(self),
            "type": "Abri",
            "position": self.position,
            "occupants_id": id(self.occupants) if self.occupants else None,
            "chauffage_restant": self.chauffage_restant
        }
    
    def restaurer_snapshot(self, snapshot : dict, famille_map: dict) -> None:
        self.position = tuple(snapshot["position"])
        occupants_id : Optional[int] = snapshot.get("occupants_id")
        self.occupants = famille_map.get(occupants_id) if occupants_id is not None else None
        self.chauffage_restant = snapshot["chauffage_restant"]

class Chantier:
    def __init__(self, position : tuple[int, int], valeur : int, client : Famille, maitre_oeuvre : Habitant) -> None:
        self.position : tuple = position
        self.valeur : int = valeur
        self.client : Famille = client          # Famille
        self.maitre_oeuvre : Habitant = maitre_oeuvre     # Habitant
        self.progression_construction : float = 0.0        

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int) -> None:
        x, y = self.position
        vx = (x - cam_x) * taille_case
        vy = (y - cam_y) * taille_case
        surface.blit(Maison.get_sprite("Chantier"), (vx, vy))
    
    def snapshot(self) -> dict:
        return {
            "id": id(self),
            "type": "Chantier",
            "position": self.position,
            "valeur": self.valeur,
            "client_id": id(self.client),
            "maitre_oeuvre_id": id(self.maitre_oeuvre),
            "progression_construction": self.progression_construction
        }
    
    def restaurer_snapshot(self, snapshot : dict, hab_map: dict, famille_map: dict) -> None:
        self.position = tuple(snapshot["position"])
        self.valeur = snapshot["valeur"]
        self.client = famille_map.get(snapshot["client_id"])
        self.maitre_oeuvre = hab_map.get(snapshot["maitre_oeuvre_id"])
        self.progression_construction = snapshot["progression_construction"]