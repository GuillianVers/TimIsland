from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Any, Callable
import random
import pygame

if TYPE_CHECKING:
    from carte import Carte

from maison import Maison, Abri, Chantier
from flore import Herbe, Arbre, Champ
from famille import Famille    
from habitant import Habitant

SAISONS : list[str] = ["Printemps", "Été", "Automne", "Hiver"]
JOURS_PAR_SAISON : int = 7
JOURS_PAR_ANNÉE : int = JOURS_PAR_SAISON * len(SAISONS)
MINUTES_PAR_JOUR : int = 24 * 60
MINUTES_PAR_AN : int = MINUTES_PAR_JOUR * JOURS_PAR_ANNÉE
DT_FIXE : float = 1.0
SECONDES_REELLES_PAR_HEURE_JEU = 60


class Monde:

    def __init__(self, carte:Carte, seed: int) -> None:
        self.carte : Carte = carte
        self.rng : random.Random = random.Random(seed) 
        self.cible_population : int = 100
        self.familles : list[Famille] = []
        self.index_positions : Dict[tuple[int, int], List[Habitant]]= {}
        self.maisons : list[Maison] = []
        self.annee : int = 1
        self.jour_annee : int = 0
        self.minute : int = 0
        self.vitesse : float = 1.0
        self._historique : List[Dict[str, Any]]= []

    @property
    def saison(self) -> str:
            return SAISONS[self.jour_annee // JOURS_PAR_SAISON]
        
    @property
    def jour_saison(self) -> int:
        return (self.jour_annee % JOURS_PAR_SAISON) + 1
    
    @property
    def heure(self) -> int:
        return (self.minute // 60) % 24
    
    @property
    def minute_courante(self) -> int :
        return self.minute % 60
    
    def demarrer_simulation(self, population_base : int) -> None :
        self.migrants(population_base)
        for famille in list(self.familles):
            famille.avancer_printemps(self)
        self._historique.append(self._snapshot())
    
    def _pas_simulation(self, dt : float) -> None :
        nouvel_an = False
        jour_avant : int = self.minute // MINUTES_PAR_JOUR
        self.minute += 1
        jour_apres : int = self.minute // MINUTES_PAR_JOUR
        if jour_apres != jour_avant:
            nouvel_an = self._jour_suivant()
        self.index_positions = {}
        for f in self.familles:
            for h in f.membres:
                self.index_positions.setdefault(h.position, []).append(h)
        for f in self.familles:
            for h in f.membres:
                h.activation(self, dt)
        for m in self.maisons:
            if isinstance(m, (Maison, Abri)):
                m.refroidir(dt)
        if nouvel_an:
            self._historique.append(self._snapshot())

    def _jour_suivant(self) -> bool :
        self.jour_annee += 1
        if self.jour_annee >= JOURS_PAR_ANNÉE:
            self.jour_annee = 0
            self.annee += 1
        if self.saison != "Hiver":
            self.carte.propager_flore()
        if self.jour_annee == 0: #PRINTEMPS
            self.migrants(self.rng.randint(0,2))
            for famille in list(self.familles):
                famille.avancer_printemps(self)
            return True
        elif self.jour_annee == JOURS_PAR_SAISON: #ETE
            for famille in list(self.familles):
                famille.avancer_ete(self)     
            return False
        elif self.jour_annee == JOURS_PAR_SAISON * 2: #AUTOMNE
            for famille in list(self.familles):
                famille.avancer_automne(self)
            return False
        elif self.jour_annee == JOURS_PAR_SAISON * 3: #HIVER
            for maison in list(self.maisons):
                if isinstance(maison, Maison):
                    maison.vieillir()
                    if maison.vetuste <= 0:
                        self.carte.carte_maisons[maison.position[1]][maison.position[0]] = None
                        self.maisons.remove(maison)
                        if maison.occupants is not None:
                            maison.occupants.maison = None
            for famille in list(self.familles):
                famille.avancer_hiver(self)     
            return False

#-----------------------------------------------------------
    # Snapshots et Retours en Arrière
#-----------------------------------------------------------

    def _snapshot(self) -> Dict[str, Any]:
        familles : list[Dict[str, Any]] = [f.snapshot() for f in self.familles]
        carte : Dict[str, Any] = self.carte.snapshot()
        return {
            "annee": self.annee,
            "minute": self.minute,
            "jour_annee": self.jour_annee,
            "rng": self.rng.getstate(),
            "familles": familles,
            "carte": carte,
        } 

    def restaurer_snapshot(self, snapshot : Dict[str, Any]) -> None:
        self.annee = snapshot["annee"]
        self.minute = snapshot["minute"]
        self.jour_annee = snapshot["jour_annee"]
        self.rng.setstate(snapshot["rng"])

        hab_map: Dict[int, Habitant] = {}
        fam_map: Dict[int, Famille] = {}
        for fd in snapshot["familles"]:
            fam_map[fd["id"]] = Famille.__new__(Famille)
            for hd in fd["membres"]:
                hab_map[hd["id"]] = Habitant.__new__(Habitant)

        maison_map = self.carte.restaurer_snapshot(snapshot["carte"], fam_map, hab_map)
        self.maisons = list(maison_map.values())

        for fd in snapshot["familles"]:
            for hd in fd["membres"]:
                hab_map[hd["id"]].restaurer_snapshot(hd, hab_map, fam_map)
            fam_map[fd["id"]].restaurer_snapshot(fd, hab_map, maison_map)

        self.familles = [fam_map[fd["id"]] for fd in snapshot["familles"]]

    def reculer_annee(self) -> None :
        if len(self._historique) <= 2:
            return
        decalage = self.minute % MINUTES_PAR_AN
        self._historique.pop()
        self.restaurer_snapshot(self._historique[-1])
        self.vitesse = 1.0
        for _ in range(decalage):
            self._pas_simulation(DT_FIXE)

#-----------------------------------------------------------
    #Population
#-----------------------------------------------------------

    def migrants(self, nombre_migrants : int) -> None :
        population_actuelle : int = len([h for f in self.familles for h in f.membres])
        population : int = min(population_actuelle + nombre_migrants, self.cible_population)
        while len([h for f in self.familles for h in f.membres]) < population:
            while True:
                x : int = self.rng.randint(0, self.carte.taille - 1)
                y : int = self.rng.randint(0, self.carte.taille - 1)
                if self.carte.verif_plaine((x, y)):
                    break  # ne placer que sur la terre
            tirage = self.rng.random()
            if tirage < 0.5:
                #celibataire
                habitant : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(18, 40), arrivee=self.annee)
                famille : Famille = Famille(habitant, habitant.rng.randint(0,99999), None)
                self.familles.append(famille)
            elif tirage < 0.75:
                #couple sans enfant
                homme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(18, 40), arrivee=self.annee, sexe="Homme")
                femme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(max(18, homme.age - 5), homme.age + 5), arrivee=self.annee, sexe="Femme")
                famille : Famille = Famille(homme, homme.rng.randint(0,99999), None)
                famille.ajouter_membre(femme)
                homme.conjoint = femme
                femme.conjoint = homme
                self.familles.append(famille)
            else:
                #famille avec enfants
                homme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(18, 40), arrivee=self.annee, sexe="Homme")
                femme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(max(18, homme.age - 5), homme.age + 5), arrivee=self.annee, sexe="Femme")
                famille : Famille = Famille(homme, homme.rng.randint(0,99999), None)
                famille.ajouter_membre(femme)
                homme.conjoint = femme
                femme.conjoint = homme
                nb_enfants : int = self.rng.randint(1, 3)
                for _ in range(nb_enfants):
                    age_enfant : int = self.rng.randint(0, min(17, femme.age - 18))
                    enfant : Habitant = Habitant(famille, self.rng.randint(0, 99999), (x, y), age_enfant, arrivee=self.annee)
                    famille.ajouter_membre(enfant)
                self.familles.append(famille)

#-----------------------------------------------------------
    #Cycle Annuel
#-----------------------------------------------------------

    def avancer_annee(self) -> None:
        for _ in range(JOURS_PAR_ANNÉE * MINUTES_PAR_JOUR):
            self._pas_simulation(DT_FIXE)
#-----------------------------------------------------------
    #Rendu
#-----------------------------------------------------------

    def dessiner(self, surface : pygame.Surface, taille_case : int, cam_x : int, cam_y: int) -> None:
        for famille in self.familles:
            for habitant in famille.membres:
                habitant.dessiner(surface, taille_case, cam_x, cam_y)
        for maison in self.maisons:
            maison.dessiner(surface, taille_case, cam_x, cam_y)