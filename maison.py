from __future__ import annotations
from typing import TYPE_CHECKING, Optional, ClassVar
import pygame
if TYPE_CHECKING:
    from famille import Famille
    from habitant import Habitant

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
        self.vacante : bool = True

    def vieillir(self) -> None :
        if self.vacante :
            self.vetuste = max(0, self.vetuste - 0.05)  # la maison vieillit de 5% chaque année si vide
        else:
            self.vetuste  = max(0, self.vetuste - 0.01)  # la maison vieillit de 1% chaque année
        self.valeur = self.valeur_initiale * self.vetuste  # la valeur diminue avec la vétusté

    def ajouter_occupant(self, famille : Famille) -> None :
        self.occupants = famille
        self.vacante = False

    def retirer_occupant(self, famille : Famille) -> None :
        if self.occupants == famille:
            self.occupants = None
            self.vacante = True

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int) -> None:
        x, y = self.position
        vx : int = (x - cam_x) * taille_case
        vy : int = (y - cam_y) * taille_case
        surface.blit(Maison.get_sprite("Maison"), (vx, vy))

    def copier(self) -> Maison :
        m : Maison = Maison(self.position, self.valeur_initiale)
        m.valeur = self.valeur
        m.vetuste = self.vetuste
        m.vacante = self.vacante
        # occupants : référence recâblée après rewind, pas copiée ici
        return m

class Abri:
    def __init__(self, position : tuple[int, int], famille : Famille) -> None:
        self.position : tuple[int, int] = position
        self.famille : Famille = famille
        self.vacante : bool = False      # un abri est toujours occupé dès sa création
        self.occupants : Optional[Famille] = famille  # pour compatibilité avec emmenager

    def ajouter_occupant(self, famille : Famille) -> None :
        self.occupants = famille
        self.vacante = False

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y : int) :
        x, y = self.position
        vx = (x - cam_x) * taille_case
        vy = (y - cam_y) * taille_case
        surface.blit(Maison.get_sprite("Abri"), (vx, vy))

    def copier(self) -> Abri:
        return Abri(self.position, self.famille)
        # famille : idem, recâblée après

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

    def copier(self) -> Chantier:
        c : Chantier = Chantier(self.position, self.valeur, self.client, self.maitre_oeuvre)
        c.progression_construction = self.progression_construction
        return c