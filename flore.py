from __future__ import annotations
from typing import TYPE_CHECKING, Optional
if TYPE_CHECKING:
    from famille import Famille

class Herbe:
    def __init__(self, niveau : int = 1) -> None :
        self.niveau : int = niveau
    
    def snapshot(self) -> dict:
        return {
            "type": "Herbe",
            "niveau": self.niveau
        }
    
    def restaurer_snapshot(self, snapshot : dict) -> None:
        self.niveau = snapshot["niveau"]

class Arbre:
    def __init__(self, niveau : int = 1) -> None:
        self.niveau : int = niveau
        self.fruits : int = 0
        self.jours_depuis_pousse : int = 0
        self.coupe : float = 0.0

    def snapshot(self) -> dict:
        return {
            "type": "Arbre",
            "niveau": self.niveau,
            "fruits": self.fruits,
            "jours_depuis_pousse": self.jours_depuis_pousse,
            "coupe": self.coupe
        }

    def restaurer_snapshot(self, snapshot : dict) -> None:
        self.niveau = snapshot["niveau"]
        self.fruits = snapshot["fruits"]
        self.jours_depuis_pousse = snapshot["jours_depuis_pousse"]
        self.coupe = snapshot["coupe"]

class Champ:
    def __init__(self, proprietaire : Famille) -> None:
        self.jours_restants : int = 7
        self.proprietaire : Famille = proprietaire
        self.progression_recolte : float= 0.0
        self.progression_semis: float = 0.0
        self.temps_semis : float = 6*60.0
        self.temps_recolte : float = 3*60.0

    def snapshot(self) -> dict:
        return {
            "type": "Champ",
            "jours_restants": self.jours_restants,
            "proprietaire_id": id(self.proprietaire),
            "progression_recolte": self.progression_recolte,
            "progression_semis": self.progression_semis
        }

    def restaurer_snapshot(self, snapshot : dict, famille_map: dict) -> None:
        self.jours_restants = snapshot["jours_restants"]
        self.proprietaire = famille_map.get(snapshot["proprietaire_id"])
        self.progression_recolte = snapshot["progression_recolte"]
        self.progression_semis = snapshot["progression_semis"]