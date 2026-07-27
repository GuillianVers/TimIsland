from __future__ import annotations
from typing import TYPE_CHECKING, Optional
if TYPE_CHECKING:
    from famille import Famille

class Herbe:
    def __init__(self, niveau : int = 1) -> None :
        self.niveau : int = niveau

    def copier(self) -> "Herbe":
        return Herbe(self.niveau)

class Arbre:
    def __init__(self, niveau : int = 1) -> None:
        self.niveau : int = niveau
        self.fruits : int = 0
        self.jours_depuis_pousse : int = 0
        self.coupe : float = 0.0

    def copier(self) -> "Arbre":
        a : Arbre = Arbre(self.niveau)
        a.fruits = self.fruits
        a.jours_depuis_pousse = self.jours_depuis_pousse
        a.coupe = self.coupe
        return a

class Champ:
    def __init__(self, proprietaire : Famille) -> None:
        self.jours_restants : int = 7
        self.proprietaire : Famille = proprietaire
        self.progression_recolte : float= 0.0
        self.progression_semis: float = 0.0

    def copier(self) -> "Champ":
        c : Champ= Champ(self.proprietaire)
        c.jours_restants = self.jours_restants
        return c