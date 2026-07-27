from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict
import random

if TYPE_CHECKING:
    from monde import Monde
from habitant import Habitant
from maison import Maison, Abri

NOMS : List[str] = ["Albert", "Bernard", "Chevalier", "Dupont", "Éclair", "Fournier", "Garcia", "Hervé", "Ibrahim", "Joly", "Klein", "Lemoine", "Martin", "Nguyen", "Olivier", "Petit", "Quintin", "Rousseau", "Simon", "Tremblay", "Ullmann", "Vidal", "Weber", "Xavier", "Yves", "Ziegler"]

class Famille:

    def __init__ (self,  habitant:Habitant, seed, nom) -> None:
        self.rng : random.Random = random.Random(seed)
        self.nom : str = nom
        if self.nom is None:
            self.nom = self.rng.choice(NOMS)

        
        self.membres : list[Habitant] = []
        self.maison : Optional[Maison] = None
        self.commande_maison : Optional[int] = None
        self.ajouter_membre(habitant)
        self.chef_famille : Habitant = self.membres[0]
        
        self.monnaie : int = self.rng.randint(0, 10)  # argent que possède l'habitant
        self.nourriture : int = self.rng.randint(0, 10)  # niveau de nourriture
        self.bois : int = 0  # quantité de bois que possède l'habitant


#-----------------------------------------------------------
    #Gestion des membres
#-----------------------------------------------------------

    def ajouter_membre(self, habitant : Habitant) -> None :
        self.membres.append(habitant)
        habitant.famille = self

    def retirer_membre(self, membre: Habitant, monde : Monde) -> None:
        self.membres.remove(membre)
        membre.famille = None
        if self.chef_famille == membre:
            self.chef_famille = self.membres[0] if self.membres else None
        if not self.membres:
            if isinstance(self.maison, Maison):
                self.maison.retirer_occupant(self)
            monde.familles.remove(self)

    def naissance(self, monde : Monde) -> None :
        capacité : int = monde.cible_population
        population : int = len([h for f in monde.familles for h in f.membres])
        facteur : float = max(0.0, min(1.6, 2.0 - population / max(capacité, 1)))
        taux_base : float = 0.38
        for membre in list(self.membres):
            if membre.sexe == "Femme":
                if membre.conjoint:
                    if 18 <= membre.age <= 48:
                        if membre.rng.random() <= taux_base * facteur:
                            mere : Habitant = membre
                            pere : Habitant = membre.conjoint
                            enfant : Habitant = Habitant(self, mere.rng.randint(0,99999) ^ pere.rng.randint(0,99999), pere.position, 0, monde.annee)
                            self.ajouter_membre(enfant)

#-----------------------------------------------------------
    #Cycle Annuel
#-----------------------------------------------------------

    def avancer_printemps(self, monde : Monde) -> None :
        # 5 - Social
        for membre in self.membres:
            if membre.age>=18 and not membre.conjoint:
                membre.chercher_amour(monde)
        # 6 - Naissance
        self.naissance(monde)

    def avancer_ete(self, monde: Monde) -> None :
        # 2 - Production
        pass

    def avancer_automne(self, monde: Monde) -> None :
        # 2 - Production

        # 4 - Logement
        self.deplacer_vers_amis(monde)
        self.chercher_logement(monde)

    def avancer_hiver(self, monde : Monde) -> None :
        # 1 - Consommation
        # 3 - Vieillissement
        for membre in list(self.membres):
            membre.vieillir(monde)



#-----------------------------------------------------------
    #Logement
#-----------------------------------------------------------

    def deplacer_vers_amis(self, monde : Monde) -> Optional[tuple[int, int]] :
        if self.maison is not None:
            return
        chef : Habitant = self.chef_famille
        amis : List[tuple[Habitant, float]] = [(h, chef.relations[h]) for h in chef.relations
                if chef.relations[h] > 0]
        if not amis:
            return
        poids : float = sum(a for _, a in amis)
        cible_x : float = sum(h.position[0] * a for h, a in amis) / poids
        cible_y : float = sum(h.position[1] * a for h, a in amis) / poids
        x, y = chef.position
        vitesse : int = 2
        for _ in range(vitesse):
            nx, ny = x, y
            if cible_x > x and self._est_terre(monde, x + 1, y):
                nx = x + 1
            elif cible_x < x and self._est_terre(monde, x - 1, y):
                nx = x - 1
            if cible_y > y and self._est_terre(monde, x, y + 1):
                ny = y + 1
            elif cible_y < y and self._est_terre(monde, x, y - 1):
                ny = y - 1
            if (nx, ny) == (x, y):
                break
            x, y = nx, ny
        return x, y

    def position_abri(self, monde: Monde) -> Optional[tuple[int, int]]:
        if isinstance(self.maison, Maison):
            return 
        chef = self.chef_famille
        amis = [(h, chef.relations[h]) for h in chef.relations
                if chef.relations[h] > 0]
        if not amis:
            return chef.position
        poids = sum(a for _, a in amis)
        cible_x = int(sum(h.position[0] * a for h, a in amis) / poids)
        cible_y = int(sum(h.position[1] * a for h, a in amis) / poids)
        est_cible_spot = lambda x, y: monde.carte.verif_plaine((x, y))
        _, pos_abri = chef.dijkstra(monde, (cible_x, cible_y), est_cible_spot)
        return pos_abri
    
    def detruire_abri(self, monde: Monde) -> None :
        if self.maison and isinstance(self.maison, Abri):
            monde.carte.carte_maisons[self.maison.position[1]][self.maison.position[0]] = None
            monde.maisons.remove(self.maison)
            self.maison = None


    def _est_terre(self, monde : Monde, x : int, y : int) -> bool:
        return (0 <= x < monde.carte.taille and 0 <= y < monde.carte.taille and monde.carte.carte_hauteurs
                and monde.carte.carte_hauteurs[y][x] >= 0.0)

    def chercher_logement(self, monde : Monde) -> None :
        if self.maison is not None:
            return
        maison_prefere : Optional[Maison] = None
        for maison in monde.maisons:
            if isinstance(maison, Maison) and maison.occupants is None and 0 < maison.valeur <= self.monnaie:
                if maison_prefere is None or maison_prefere.valeur < maison.valeur:
                    maison_prefere = maison
        if maison_prefere is not None:
            self.monnaie -= maison_prefere.valeur
            self.emmenager(maison_prefere)
        else: self.commander_maison(monde)

    def commander_maison (self, monde: Monde) -> None :
        if self.bois < 5: #Acheter du bois    
            self.chef_famille.cible = None
            self.chef_famille.chemin = []
            self.chef_famille.action = "acheter_bois"
            return
        if self.monnaie >= 5:
            valeur_maison : int = 5
            while self.monnaie >= valeur_maison * 2:
                valeur_maison *= 2
            if self.bois >= 5:
                self.bois -= 5
                self.monnaie -= valeur_maison
                self.commande_maison = valeur_maison
            else:
                self.chef_famille.cible = None
                self.chef_famille.chemin = []
                self.chef_famille.action = None
        else:
            self.chef_famille.cible = None
            self.chef_famille.chemin = []
            self.chef_famille.action = None

    def emmenager (self, maison : Maison) -> None :
        maison.ajouter_occupant(self)
        self.maison : Maison = maison
        for m in self.membres:
            m.position = maison.position


#-----------------------------------------------------------
    #Snapshots
#-----------------------------------------------------------

    def snapshot(self) -> dict:
        return {
            "id": id(self),
            "rng": self.rng.getstate(),
            "nom": self.nom,
            "chef_famille": id(self.chef_famille),
            "membres": [m.snapshot() for m in self.membres],
            "maison": id(self.maison) if self.maison else None,
            "commande_maison": self.commande_maison,
            "monnaie": self.monnaie,
            "nourriture": self.nourriture,
            "bois": self.bois
        }
    
    def restaurer_snapshot(self, snapshot : dict, hab_map: dict, maison_map: dict) -> None:
        self.rng = random.Random()
        self.rng.setstate(snapshot["rng"])
        self.nom = snapshot["nom"]
        self.membres = [hab_map[m["id"]] for m in snapshot["membres"]]
        self.chef_famille = hab_map.get(snapshot["chef_famille"])
        self.maison = maison_map.get(snapshot["maison"]) if snapshot["maison"] is not None else None
        self.commande_maison = snapshot.get("commande_maison")
        self.monnaie = snapshot.get("monnaie", 0)
        self.nourriture = snapshot.get("nourriture", 0)
        self.bois = snapshot.get("bois", 0)