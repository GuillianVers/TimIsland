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
        self.habitants : list[Habitant] = []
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
        jour_avant : int = self.minute // MINUTES_PAR_JOUR
        self.minute += 1
        jour_apres : int = self.minute // MINUTES_PAR_JOUR
        if jour_apres != jour_avant:
            self._jour_suivant()
        self.index_positions = {}
        for h in self.habitants:
            self.index_positions.setdefault(h.position, []).append(h)
        for h in list(self.habitants):
            h.activation(self, dt)

    def _jour_suivant(self) -> None :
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
            self._historique.append(self._snapshot())
        elif self.jour_annee == JOURS_PAR_SAISON: #ETE
            for famille in list(self.familles):
                famille.avancer_ete(self)     
        elif self.jour_annee == JOURS_PAR_SAISON * 2: #AUTOMNE
            for famille in list(self.familles):
                famille.avancer_automne(self)         
        elif self.jour_annee == JOURS_PAR_SAISON * 3: #HIVER
            for maison in list(self.maisons):
                if isinstance(maison, Maison):
                    maison.vieillir()
                    if maison.vetuste <= 0:
                        self.carte.carte_maisons[maison.position[1]][maison.position[0]] = None
                        self.maisons.remove(maison)
                        if maison.vacante is False:
                            maison.occupants.maison = None
            for famille in list(self.familles):
                famille.avancer_hiver(self)     

#-----------------------------------------------------------
    # Snapshots et Retours en Arrière
#-----------------------------------------------------------

    def _snapshot(self) -> Dict[str, Any]:
        from maison import Abri, Chantier

        def _serialiser_case(m : Optional[Maison|Abri|Chantier]) -> Optional[Dict[str, Any]]:
            if isinstance(m, Maison):
                return {"type": "Maison", "position": m.position,
                        "valeur_initiale": m.valeur_initiale, "valeur": m.valeur,
                        "vetuste": m.vetuste, "vacante": m.vacante,
                        "occupants": id(m.occupants) if m.occupants else None}
            if isinstance(m, Abri):
                return {"type": "Abri", "position": m.position,
                        "famille": id(m.famille) if m.famille else None}
            if isinstance(m, Chantier):
                return {"type": "Chantier", "position": m.position,
                        "valeur": m.valeur, "progression": m.progression_construction,
                        "client": id(m.client) if m.client else None,
                        "maitre_oeuvre": id(m.maitre_oeuvre) if m.maitre_oeuvre else None}
            return None

        def _serialiser_flore(f):
            if isinstance(f, Herbe):
                return {"type": "Herbe", "niveau": f.niveau}
            if isinstance(f, Arbre):
                return {"type": "Arbre", "niveau": f.niveau, "fruits": f.fruits,
                        "jours_depuis_pousse": f.jours_depuis_pousse, "coupe": f.coupe}
            if isinstance(f, Champ):
                return {"type": "Champ", "jours_restants": f.jours_restants,
                        "proprietaire": id(f.proprietaire) if f.proprietaire else None}
            return None

        ids_monde : set[int] = {id(f) for f in self.familles}
        toutes_familles : list[Famille]= list(self.familles)
        deja_vu : set[int] = set(ids_monde)
        for m in self.maisons:
            if hasattr(m, 'occupants') and m.occupants is not None and id(m.occupants) not in deja_vu:
                toutes_familles.append(m.occupants)
                deja_vu.add(id(m.occupants))

        familles : list[Dict[str, Any]] = [{
            "id": id(f),
            "dans_monde": id(f) in ids_monde,
            "rng": f.rng.getstate(),
            "nom": f.nom,
            "chef_famille": id(f.chef_famille) if f.chef_famille else None,
            "membres": [id(m) for m in f.membres],
            "maison": id(f.maison) if f.maison else None,
            "commande_maison": f.commande_maison,
            "monnaie": f.monnaie,
            "nourriture": f.nourriture,
            "bois": f.bois,
        } for f in toutes_familles]

        habitants : list[Dict[str, Any]] = [{
            "id": id(h),
            "rng": h.rng.getstate(),
            "famille": id(h.famille) if h.famille else None,
            "nom": h.nom,
            "sexe": h.sexe,
            "prenom": h.prenom,
            "age": h.age,
            "annee_arrivee": h.annee_arrivee,
            "vivant": h.vivant,
            "position": h.position,
            "conjoint": id(h.conjoint) if h.conjoint else None,
            "humeur": h.humeur,
            "affame": h.affame,
            "malade": h.malade,
            "blessure": h.blessure,
            "metier": h.metier,
            "relations": {id(autre): score for autre, score in h.relations.items()},
            "amour": id(h.amour) if h.amour else None,
            "commande_maison": h.commande_maison,
            "couleur": h.couleur,
            "action": h.action,
            "timer_deplacement": h.timer_deplacement,
            "timer_action": h.timer_action,
            "chemin": list(h.chemin),
            "cible": h.cible,
            "client": None,
            "timer_recherche": h.timer_recherche
        } for h in self.habitants]

        return {
            "annee": self.annee,
            "minute": self.minute,
            "jour_annee": self.jour_annee,
            "rng": self.rng.getstate(),
            "carte_rng": self.carte.rng.getstate(),
            "flore": [[_serialiser_flore(case) for case in ligne]
                    for ligne in self.carte.carte_flore],
            "carte_maisons": [[_serialiser_case(case) for case in ligne]
                            for ligne in self.carte.carte_maisons],
            "familles": familles,
            "habitants": habitants,
        } 
    
    def reculer_annee(self) -> None :
        from maison import Abri, Chantier
        from flore import Herbe, Arbre, Champ
        if len(self._historique) <= 2:
            return
        decalage = self.minute % MINUTES_PAR_AN
        self._historique.pop()
        s : Dict[str, Any]= self._historique[-1]

        self.annee = s["annee"]
        self.jour_annee = s["jour_annee"]
        self.minute = s["minute"]
        self.rng.setstate(s["rng"])
        self.carte.rng.setstate(s["carte_rng"])
        self.vitesse = 1.0

        # 1 - Recréer les objets vides et indexer id_ancien -> nouvel objet
        hab_map : Dict[int, Habitant] = {hd["id"]: Habitant.__new__(Habitant) for hd in s["habitants"]}
        fam_map : Dict[int, Famille]= {fd["id"]: Famille.__new__(Famille) for fd in s["familles"]}

        # 2 - Reconstruire carte_maisons et monde.maisons depuis les dicts
        nouvelle_grille : List[List[Optional[Maison]]]= [[None for _ in range(self.carte.taille)] for _ in range(self.carte.taille)]
        self.maisons = []
        for y, ligne in enumerate(s["carte_maisons"]):
            for x, cd in enumerate(ligne):
                if cd is None:
                    continue
                if cd["type"] == "Maison":
                    m : Maison = Maison.__new__(Maison)
                    m.position = cd["position"]
                    m.valeur_initiale = cd["valeur_initiale"]
                    m.valeur = cd["valeur"]
                    m.vetuste = cd["vetuste"]
                    m.vacante = cd["vacante"]
                    m.occupants = None  # recâblé après
                    nouvelle_grille[y][x] = m
                    self.maisons.append(m)
                elif cd["type"] == "Abri":
                    m : Abri = Abri.__new__(Abri)
                    m.position = cd["position"]
                    m.famille = None  # recâblé après
                    m.vacante = False
                    m.occupants = None  # recâblé après
                    nouvelle_grille[y][x] = m
                    self.maisons.append(m)
                elif cd["type"] == "Chantier":
                    m : Chantier = Chantier.__new__(Chantier)
                    m.position = cd["position"]
                    m.valeur = cd["valeur"]
                    m.progression_construction = cd["progression"]
                    m.client = None  # recâblé après
                    m.maitre_oeuvre = None  # recâblé après
                    nouvelle_grille[y][x] = m
                    self.maisons.append(m)
        self.carte.carte_maisons = nouvelle_grille

        # 2bis - Reconstruire carte_flore depuis les dicts
        nouvelle_flore = [[None for _ in range(self.carte.taille)] for _ in range(self.carte.taille)]
        for y, ligne in enumerate(s["flore"]):
            for x, fd in enumerate(ligne):
                if fd is None:
                    continue
                if fd["type"] == "Herbe":
                    nouvelle_flore[y][x] = Herbe(fd["niveau"])
                elif fd["type"] == "Arbre":
                    a = Arbre(fd["niveau"])
                    a.fruits = fd["fruits"]
                    a.jours_depuis_pousse = fd["jours_depuis_pousse"]
                    a.coupe = fd["coupe"]
                    nouvelle_flore[y][x] = a
                elif fd["type"] == "Champ":
                    c = Champ.__new__(Champ)
                    c.jours_restants = fd["jours_restants"]
                    c.proprietaire = None  # recâblé en étape 5bis
                    nouvelle_flore[y][x] = c
        self.carte.carte_flore = nouvelle_flore

        # 3 - Map position -> objet pour recâbler les références famille.maison
        pos_map : Dict[tuple[int, int], Maison]= {m.position: m for m in self.maisons}

        # 4 - Remplir les habitants
        for hd in s["habitants"]:
            h : Habitant= hab_map[hd["id"]]
            h.rng = random.Random()
            h.rng.setstate(hd["rng"])
            h.famille = fam_map.get(hd["famille"])
            h.nom = hd["nom"]
            h.sexe = hd["sexe"]
            h.prenom = hd["prenom"]
            h.age = hd["age"]
            h.annee_arrivee = hd["annee_arrivee"]
            h.vivant = hd["vivant"]
            h.position = hd["position"]
            h.conjoint = hab_map.get(hd["conjoint"])
            h.humeur = hd["humeur"]
            h.affame = hd["affame"]
            h.malade = hd["malade"]
            h.blessure = hd["blessure"]
            h.metier = hd["metier"]
            h.relations = {hab_map[aid]: score for aid, score in hd["relations"].items() if aid in hab_map}
            h.amour = hab_map.get(hd["amour"])
            h.commande_maison = hd["commande_maison"]
            h.couleur = hd["couleur"]
            h.client = None
            h.action = hd["action"]
            h.timer_deplacement = hd["timer_deplacement"]
            h.timer_action = hd["timer_action"]
            h.chemin = hd["chemin"]
            h.cible = hd["cible"]
            h.timer_recherche = hd["timer_recherche"]

        # 5 - Remplir les familles
        for fd in s["familles"]:
            f : Famille = fam_map[fd["id"]]
            f.rng = random.Random()
            f.rng.setstate(fd["rng"])
            f.nom = fd["nom"]
            f.chef_famille = hab_map.get(fd["chef_famille"])
            f.membres = [hab_map[mid] for mid in fd["membres"] if mid in hab_map]
            f.maison = pos_map.get(fd["maison"]) if fd["maison"] else None
            f.commande_maison = fd["commande_maison"]
            f.monnaie = fd["monnaie"]
            f.nourriture = fd["nourriture"]
            f.bois = fd["bois"]

        # 5bis - Recâbler le propriétaire des champs
        for y, ligne in enumerate(s["flore"]):
            for x, fd in enumerate(ligne):
                if fd is not None and fd["type"] == "Champ":
                    self.carte.carte_flore[y][x].proprietaire = fam_map.get(fd["proprietaire"])

        # 6 - Recâbler occupants/famille/client/maitre_oeuvre sur les maisons
        for y, ligne in enumerate(s["carte_maisons"]):
            for x, cd in enumerate(ligne):
                if cd is None:
                    continue
                m : Maison = nouvelle_grille[y][x]
                if cd["type"] == "Maison":
                    m.occupants = fam_map.get(cd["occupants"])
                elif cd["type"] == "Abri":
                    f = fam_map.get(cd["famille"])
                    m.famille = f
                    m.occupants = f
                elif cd["type"] == "Chantier":
                    m.client = fam_map.get(cd["client"])
                    m.maitre_oeuvre = hab_map.get(cd["maitre_oeuvre"])

        # 7 - Reconstruire les listes du monde
        self.habitants = [hab_map[hd["id"]] for hd in s["habitants"]]
        self.familles = [fam_map[fd["id"]] for fd in s["familles"] if fd["dans_monde"]]

        # 8 - Rejouer le décalage
        for _ in range(decalage):
            self._pas_simulation(DT_FIXE)
#-----------------------------------------------------------
    #Population
#-----------------------------------------------------------

    def migrants(self, nombre_migrants : int) -> None :
        population : int = min(len(self.habitants) + nombre_migrants, self.cible_population)
        while len(self.habitants) < population:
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
                self.habitants.append(habitant)
                self.familles.append(famille)
            elif tirage < 0.75:
                #couple sans enfant
                homme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(18, 40), arrivee=self.annee, sexe="Homme")
                femme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(max(18, homme.age - 5), homme.age + 5), arrivee=self.annee, sexe="Femme")
                famille : Famille = Famille(homme, homme.rng.randint(0,99999), None)
                famille.ajouter_membre(femme)
                homme.conjoint = femme
                femme.conjoint = homme
                self.habitants.append(homme)
                self.habitants.append(femme)
                self.familles.append(famille)
            else:
                #famille avec enfants
                homme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(18, 40), arrivee=self.annee, sexe="Homme")
                femme : Habitant = Habitant(None, self.rng.randint(0, 99999), (x, y), self.rng.randint(max(18, homme.age - 5), homme.age + 5), arrivee=self.annee, sexe="Femme")
                famille : Famille = Famille(homme, homme.rng.randint(0,99999), None)
                famille.ajouter_membre(femme)
                homme.conjoint = femme
                femme.conjoint = homme
                self.habitants.append(homme)
                self.habitants.append(femme)
                nb_enfants : int = self.rng.randint(1, 3)
                for _ in range(nb_enfants):
                    age_enfant : int = self.rng.randint(0, min(17, femme.age - 18))
                    enfant : Habitant = Habitant(famille, self.rng.randint(0, 99999), (x, y), age_enfant, arrivee=self.annee)
                    famille.ajouter_membre(enfant)
                    self.habitants.append(enfant)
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
        for habitant in self.habitants:
            if habitant.vivant:
                habitant.dessiner(surface, taille_case, cam_x, cam_y)
        for maison in self.maisons:
            maison.dessiner(surface, taille_case, cam_x, cam_y)