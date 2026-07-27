from typing import Optional, List, Any
import random
import pygame
from flore import Herbe, Arbre, Champ
from maison import Maison, Abri, Chantier


eaux_profondes : tuple[int, int, int] = (30, 100, 180)
eaux_peu_profondes : tuple[int, int, int] = (60, 140, 200)
sable : tuple[int, int, int] = (210, 190, 140)
herbe : tuple[int, int, int] = (80, 160, 80)
foret : tuple[int, int, int] = (40, 100, 40)
montagne : tuple[int, int, int] = (150, 130, 110)
neige : tuple[int, int, int] = (250, 250, 250)
champs : tuple[int, int, int] = (180, 150, 80)
terre : tuple[int, int, int] = (190, 170, 120)

class Carte:

    _sprites_herbe : Optional[List[pygame.Surface]] = None
    _sprites_arbre : Optional[List[pygame.Surface]] = None

    @classmethod
    def charger_sprites(cls) -> None :
        if cls._sprites_herbe is not None:
            return
        feuille_herbe : pygame.Surface = pygame.image.load("sprite_herbe.png").convert_alpha()
        feuille_arbre : pygame.Surface = pygame.image.load("sprite_arbre.png").convert_alpha()
        cls._sprites_herbe : List[pygame.Surface] = []
        cls._sprites_arbre : List[pygame.Surface] = []
        for i in range(10):
            rect : pygame.Rect = pygame.Rect(i * 8, 0, 8, 8)
            cls._sprites_herbe.append(feuille_herbe.subsurface(rect))
            cls._sprites_arbre.append(feuille_arbre.subsurface(rect))

    def __init__(self, taille : int, pixels_par_case : int, seed : int):
        self.taille : int = taille
        self.pixels_par_case : int = pixels_par_case
        self.seed : int = seed
        self.rng : random.Random = random.Random(seed)
        self.carte_hauteurs : List[List[float]] = [[0 for _ in range(taille)] for _ in range(taille)]
        self.carte_eau : List[List[bool]] = [[False for _ in range(taille)]for _ in range(taille)]
        self.carte_flore : list[list[Optional[Herbe | Arbre | Champ]]] = [[None for _ in range(taille)]for _ in range(taille)]
        self.carte_maisons : List[List[Maison | Abri | Chantier | None]] = [[None for _ in range(taille)]for _ in range(taille)]
        self.carte_couts : List[List[Optional[float]]] = [[0 for _ in range(taille)] for _ in range(taille)]
        self.generer_carte()
    
#-----------------------------------------------------------
    #Generation de la Carte
#-----------------------------------------------------------

    def generer_carte(self) -> None :
        fond : float = -0.3
        for i in range(self.taille):
            self.carte_hauteurs [0][i] = fond
            self.carte_hauteurs [self.taille - 1][i] = fond
            self.carte_hauteurs [i][0] = fond
            self.carte_hauteurs [i][self.taille - 1] = fond
        centre : int = self.taille // 2
        self.carte_hauteurs [centre][centre] = 1.0

        pas : int = self.taille - 1
        aleatoire : float = 2.0

        while pas > 1:
            demi_pas : int = pas // 2
            # Étape diamond
            for x in range(0, self.taille - 1, pas):
                for y in range(0, self.taille - 1, pas):
                    c1 : float = self.carte_hauteurs [x][y]
                    c2 : float = self.carte_hauteurs [x + pas][y]
                    c3 : float = self.carte_hauteurs [x][y + pas]
                    c4 : float = self.carte_hauteurs [x + pas][y + pas]
                    if c1 == fond and c2 == fond and c3 == fond and c4 == fond:
                        self.carte_hauteurs [x + demi_pas][y + demi_pas] = 1.0
                        continue
                    moyenne : float = (c1 + c2 + c3 + c4) / 4.0
                    self.carte_hauteurs [x + demi_pas][y + demi_pas] = moyenne + self.rng.uniform(-aleatoire, aleatoire)

            # Étape square
            for x in range(0, self.taille, demi_pas):
                for y in range(0, self.taille, demi_pas):
                    # ne traiter que les points "square" — ceux où x+y est impair en termes de demi_pas
                    if (x // demi_pas + y // demi_pas) % 2 == 0:
                        continue
                    if x == 0 or x == self.taille-1 or y == 0 or y == self.taille-1:
                        continue
                    voisins : List[float] = []
                    if x - demi_pas >= 0: voisins.append(self.carte_hauteurs[x - demi_pas][y])
                    if x + demi_pas < self.taille: voisins.append(self.carte_hauteurs[x + demi_pas][y])
                    if y - demi_pas >= 0: voisins.append(self.carte_hauteurs[x][y - demi_pas])
                    if y + demi_pas < self.taille: voisins.append(self.carte_hauteurs[x][y + demi_pas])
                    self.carte_hauteurs[x][y] = sum(voisins) / len(voisins) + self.rng.uniform(-aleatoire, aleatoire)
            
            pas = demi_pas
            aleatoire /= 2.0

        self.generer_rivieres()

        #Generation d'herbe
        for y in range(self.taille):
            for x in range(self.taille):
                if 0.1 <= self.carte_hauteurs[y][x] < 0.8 and not self.carte_eau[y][x]:
                    if self.rng.random() < 0.8:
                        self.carte_flore[y][x] = Herbe(self.rng.randint(1, 10))

        #Generation de Forets
        for y in range(self.taille):
            for x in range(self.taille):
                if isinstance(self.carte_flore[y][x], Herbe) :
                    if self.rng.random() < 0.2:
                        self.carte_flore[y][x] = Arbre(self.rng.randint(1, 10))

        self.mettre_a_jour_couts()

    def generer_rivieres(self) -> None:    #Generation Rivières
        sources_potentielles : List[tuple[int, int]]= []
        for y in range(self.taille):
            for x in range(self.taille):
                if self.carte_hauteurs[y][x] >= 0.9:
                    sources_potentielles.append((x,y))
        nombre_rivières : int = self.rng.randint(3, 5)
        if len(sources_potentielles)>= nombre_rivières:
            sources : List[tuple[int, int]] = self.rng.sample(sources_potentielles,nombre_rivières)
        else: return
        for s in  sources:
            x : int = s[0]
            y : int = s[1]
            hauteur : float = self.carte_hauteurs[y][x]
            while hauteur >=0:
                self.carte_eau[y][x] = True                
                hauteur = self.carte_hauteurs[y][x]
                prochain_x : int = x
                prochain_y : int = y
                if y>0 and self.carte_hauteurs[y-1][x] <= self.carte_hauteurs[prochain_y][prochain_x]:
                    prochain_y = y-1
                    prochain_x = x
                if y<self.taille-1 and self.carte_hauteurs[y+1][x] <= self.carte_hauteurs[prochain_y][prochain_x]:
                    prochain_y = y+1
                    prochain_x = x
                if x>0 and self.carte_hauteurs[y][x-1] <= self.carte_hauteurs[prochain_y][prochain_x]:
                    prochain_y = y
                    prochain_x = x-1
                if x<self.taille-1 and self.carte_hauteurs[y][x+1] <= self.carte_hauteurs[prochain_y][prochain_x]:
                    prochain_y = y
                    prochain_x = x+1
                if prochain_x == x and prochain_y == y:
                    self.carte_hauteurs[y][x] +=1
                x = prochain_x
                y = prochain_y

#-----------------------------------------------------------
    #Cycle Annuel
#-----------------------------------------------------------

    def propager_flore(self) -> None :
        for y in range(self.taille):
            for x in range(self.taille):
                match self.carte_flore[y][x]:
                    case Champ():
                        if self.carte_flore[y][x].jours_restants >= 1:
                            self.carte_flore[y][x].jours_restants -= 1
                    case Arbre():
                        if self.carte_flore[y][x].niveau < 10:
                            self.carte_flore[y][x].jours_depuis_pousse += 1
                            if self.carte_flore[y][x].jours_depuis_pousse >= 7:
                                self.carte_flore[y][x].jours_depuis_pousse = 0
                                self.carte_flore[y][x].niveau += 1
                        if self.carte_flore[y][x].niveau >= 5:
                            self.carte_flore[y][x].fruits +=1
                        if self.carte_flore[y][x].fruits >= 1:
                            if self.rng.random() < 0.5:
                                self.carte_flore[y][x].fruits -= 1
                                dx, dy = self.rng.choice([(0, 1), (0, -1), (1, 0), (-1, 0)])
                                if 0 <= x + dx < self.taille and 0 <= y + dy < self.taille:
                                    if isinstance(self.carte_flore[y + dy][x + dx], Herbe):
                                        self.carte_flore[y + dy][x + dx] = Arbre(1)
                    case Herbe():
                        if self.carte_flore[y][x].niveau < 10:
                            self.carte_flore[y][x].niveau += 1
                        if self.carte_flore[y][x].niveau >= 5:
                            if self.rng.random() < 0.5:
                                dx, dy = self.rng.choice([(0, 1), (0, -1), (1, 0), (-1, 0)])
                                nx = x + dx
                                ny = y + dy
                                if 0 <= nx < self.taille and 0 <= ny < self.taille and self.verif_plaine((nx, ny)):
                                    if self.carte_flore[ny][nx] is None:
                                        self.carte_flore[ny][nx] = Herbe(1)     
                    case None:
                        continue              
        self.mettre_a_jour_couts()

#-----------------------------------------------------------
    #Verifications
#-----------------------------------------------------------
   
    def calculer_cout_case(self, x : int, y : int) -> Optional[float] :
        if self.carte_hauteurs[y][x] < 0.0:
            return None
        if self.carte_maisons[y][x] is not None:
            return None
        flore : Optional[Herbe | Arbre | Champ] = self.carte_flore[y][x]
        if isinstance(flore, Arbre):
            return None
        if isinstance(flore, Champ):
            return 5
        if isinstance(flore, Herbe):
            if flore.niveau <= 3:
                return 2
            elif flore.niveau <= 7:
                return 3
            else:
                return 5
        return 1  # terre nue
    
    def mettre_a_jour_couts(self) -> None :
        for y in range(self.taille):
            for x in range(self.taille):
                self.carte_couts[y][x] = self.calculer_cout_case(x, y)

    def verif_plaine(self, position : tuple[int, int]) -> bool:
        x : int = position[0]
        y : int = position[1]
        h : float = self.carte_hauteurs[y][x]
        return (0.1 <= h < 0.8 
                and not self.carte_eau[y][x] 
                and self.carte_maisons[y][x] is None
                and not isinstance(self.carte_flore[y][x], Arbre)
                and not isinstance(self.carte_flore[y][x], Champ))

#-----------------------------------------------------------
    #Rendu
#-----------------------------------------------------------

    def get_couleur(self, x : int, y : int) -> tuple[int, int] :
        v : float = self.carte_hauteurs[y][x]
        if v < -0.2:
            return eaux_profondes
        elif v < 0.0:
            return eaux_peu_profondes
        elif self.carte_eau[y][x]:
            return eaux_peu_profondes
        elif isinstance(self.carte_flore[y][x], Champ):
            return champs
        elif v < 0.1:
            return sable
        elif isinstance(self.carte_flore[y][x], Arbre):
            return (40, 150 - self.carte_flore[y][x].niveau * 5, 40)
        elif isinstance(self.carte_flore[y][x], Herbe):
            return (80, 160 + self.carte_flore[y][x].niveau * 5 , 80)
        elif v < 0.8:
            return terre
        elif v < 0.98:
            return montagne
        else:
            return neige        

    def afficher_carte(self, surface: pygame.Surface, cam_x : int,  cam_y : int, cases_x : int, cases_y : int) -> None :
        for vy in range(cases_y):
            for vx in range(cases_x):
                cx : int = cam_x + vx
                cy : int = cam_y + vy
                if 0 <= cx < self.taille and 0 <= cy < self.taille :
                    couleur : tuple[int, int, int] = self.get_couleur(cx, cy)
                else: 
                    couleur : tuple[int, int, int] = eaux_peu_profondes
                rect : pygame.Rect = pygame.Rect(vx * self.pixels_par_case, vy * self.pixels_par_case, self.pixels_par_case, self.pixels_par_case)
                pygame.draw.rect(surface, couleur, rect)
                flore : Optional[Herbe | Arbre] = self.carte_flore[cy][cx] if (0 <= cx < self.taille and 0 <= cy < self.taille) else None
                if isinstance(flore, Herbe):
                    surface.blit(Carte._sprites_herbe[flore.niveau -1], rect)
                elif isinstance(flore , Arbre):
                    surface.blit(Carte._sprites_arbre[flore.niveau -1], rect)


#-----------------------------------------------------------
    #Snapshot
#-----------------------------------------------------------

    def snapshot(self) -> dict:
        return {
            "taille": self.taille,
            "pixels_par_case": self.pixels_par_case,
            "seed": self.seed,
            "rng": self.rng.getstate(),
            "carte_hauteurs": self.carte_hauteurs,
            "carte_eau": self.carte_eau,
            "carte_flore": [[f.snapshot() if f is not None else None for f in row] for row in self.carte_flore],
            "carte_maisons": [[m.snapshot() if m is not None else None for m in row] for row in self.carte_maisons]
        }
    
    def restaurer_snapshot(self, snapshot : dict, famille_map: dict, hab_map: dict) -> dict:
        self.rng = random.Random()
        self.rng.setstate(snapshot["rng"])
        self.carte_hauteurs = snapshot["carte_hauteurs"]
        self.carte_eau = snapshot["carte_eau"]

        nouvelle_flore = [[None for _ in range(self.taille)] for _ in range(self.taille)]
        for y, ligne in enumerate(snapshot["carte_flore"]):
            for x, fd in enumerate(ligne):
                if fd is None:
                    continue
                if fd["type"] == "Herbe":
                    h = Herbe.__new__(Herbe)
                    h.restaurer_snapshot(fd)
                    nouvelle_flore[y][x] = h
                elif fd["type"] == "Arbre":
                    a = Arbre.__new__(Arbre)
                    a.restaurer_snapshot(fd)
                    nouvelle_flore[y][x] = a
                elif fd["type"] == "Champ":
                    c = Champ.__new__(Champ)
                    c.restaurer_snapshot(fd, famille_map)
                    nouvelle_flore[y][x] = c
        self.carte_flore = nouvelle_flore

        nouvelle_maisons = [[None for _ in range(self.taille)] for _ in range(self.taille)] 
        maison_map = {}
        for y, ligne in enumerate(snapshot["carte_maisons"]):
            for x, cd in enumerate(ligne):
                if cd is None:
                    continue
                if cd["type"] == "Maison":
                    m = Maison.__new__(Maison)
                    m.restaurer_snapshot(cd, famille_map)
                    m.position = (x, y)
                elif cd["type"] == "Abri":
                    m = Abri.__new__(Abri)
                    m.restaurer_snapshot(cd, famille_map)
                    m.position = (x, y)
                elif cd["type"] == "Chantier":
                    m = Chantier.__new__(Chantier)
                    m.restaurer_snapshot(cd, hab_map, famille_map)
                    m.position = (x, y)
                nouvelle_maisons[y][x] = m
                maison_map[cd["id"]] = m
        self.carte_maisons = nouvelle_maisons
        self.mettre_a_jour_couts()
        return maison_map