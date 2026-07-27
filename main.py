import pygame
from typing import Optional, List
from carte import Carte
from joueur import Joueur
from habitant import Habitant
from monde import Monde
from temps import Temps
from maison import Maison

pygame.init()

SEED : int = 291096
TAILLE : int = 65
PIXELS_PAR_CASE : int = 8
POPULATION_BASE : int = 50
ECHELLE : int = 4
LARGEUR_NATIVE : int = 160
HAUTEUR_NATIVE : int = 144
CASES_X : int = LARGEUR_NATIVE // PIXELS_PAR_CASE        # 20
CASES_Y : int = (HAUTEUR_NATIVE - PIXELS_PAR_CASE * 2) // PIXELS_PAR_CASE  # 16
HAUTEUR_HUD : int = PIXELS_PAR_CASE * 2

surface_native : pygame.Surface = pygame.Surface((LARGEUR_NATIVE, HAUTEUR_NATIVE))
ecran : pygame.Surface = pygame.display.set_mode((LARGEUR_NATIVE * ECHELLE, HAUTEUR_NATIVE * ECHELLE))
carte : Carte = Carte(TAILLE, PIXELS_PAR_CASE, SEED)
Carte.charger_sprites()
Maison.charger_sprites()
joueur : Joueur = Joueur(TAILLE, PIXELS_PAR_CASE) 
monde : Monde = Monde(carte, SEED)
monde.demarrer_simulation(POPULATION_BASE)
temps : Temps = Temps(monde)


horloge : pygame.time.Clock = pygame.time.Clock()
FPS : int = 30
font_native : pygame.font.Font = pygame.font.Font("PressStart2P-Regular.ttf", 8)

while True:

    horloge.tick(FPS)
    dt_reel : float = 1.0 / FPS

    for event in pygame.event.get(): 
        if event.type == pygame.QUIT:
            pygame.quit()
            exit()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.quit()
                exit()
            if event.key == pygame.K_SPACE:
                temps.basculer_pause()
            if event.key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
                temps.changer_vitesse(+1)
            if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                temps.changer_vitesse(-1)
            if event.key == pygame.K_a:
                try:
                    temps.reculer_annee()
                except Exception as e:
                    print(f"Erreur lors du recul dans le temps : {e}")
            if event.key == pygame.K_z:
                try:
                    temps.avancer_annee()
                except Exception as e:
                    print(f"Erreur lors de l'avance dans le temps : {e}")
            if event.key == pygame.K_RETURN:   # ou ta touche
                try:
                    temps.avancer_annee()
                except Exception as e:
                    print(f"Erreur lors de l'avance dans le temps : {e}")


    joueur.deplacer(carte.carte_hauteurs, dt_reel)
    cam_x  : int = joueur.x -  CASES_X // 2
    cam_y : int = joueur.y -  CASES_Y // 2
    temps.avancer(dt_reel)
    habitants_proches : list[Habitant] = []
    for famille in monde.familles:
        for habitant in famille.membres:
            if habitant.position == (joueur.x, joueur.y):
                habitants_proches.append(habitant)

    surface_native.fill((0,0,0))
    pygame.draw.rect(surface_native, (20,20,20), (0, 0, LARGEUR_NATIVE, HAUTEUR_HUD))
    hud : str = f"{temps.annee} {temps.saison[:3]}{temps.jour_saison} {temps.heure:02d}h{temps.minute_courante:02d} Pop:{len([h for f in monde.familles for h in f.membres])}"
    surface_native.blit(font_native.render(hud, False, (255, 255, 255)), (2,4))
    viewport : pygame.Surface = surface_native.subsurface(pygame.Rect(0, HAUTEUR_HUD, LARGEUR_NATIVE, HAUTEUR_NATIVE - HAUTEUR_HUD))       
    carte.afficher_carte(viewport, cam_x, cam_y, CASES_X, CASES_Y)
    viewport.blit(joueur.sprite, (CASES_X // 2 * PIXELS_PAR_CASE, CASES_Y // 2 * PIXELS_PAR_CASE))
    monde.dessiner(viewport, PIXELS_PAR_CASE, cam_x, cam_y)
    if habitants_proches:
        h : Habitant = habitants_proches[0]
        statut = ("+" if h.malade else "") + ("!" if h.affame else "")
        lignes_overlay : list[str]= [
            f"{h.prenom} {h.famille.nom[:1]} {h.age}a {h.metier.nom[:3]}",
            f"M:{h.famille.monnaie}N:{h.famille.nourriture}B:{h.famille.bois}F:{int(h.faim.valeur)}S:{int(h.fatigue.valeur)}A:{int(h.solitude.valeur)} {statut}",
            f"{h.action}"
        ]
        fond_overlay = pygame.Surface((LARGEUR_NATIVE, 20))
        fond_overlay.set_alpha(150)
        fond_overlay.fill((0, 0, 0))
        viewport.blit(fond_overlay, (0, HAUTEUR_NATIVE - HAUTEUR_HUD - 22))
        for i, ligne in enumerate(lignes_overlay):
            texte : pygame.Surface = font_native.render(ligne, False, (255, 255, 255))
            viewport.blit(texte, (2, HAUTEUR_NATIVE - HAUTEUR_HUD - 30 + i * 10))
    
    pygame.transform.scale(surface_native, (LARGEUR_NATIVE * ECHELLE, HAUTEUR_NATIVE * ECHELLE), ecran)
    pygame.display.flip()