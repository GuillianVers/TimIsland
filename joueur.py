import pygame
from typing import Optional

class Joueur:

    def __init__(self, taille : int, taille_case : int):
        self.x : int = taille // 2
        self.y : int = taille // 2
        self.taille : int = taille
        self.couleur : tuple[int, int, int] = (255, 50, 50)
        self.taille_case : int = taille_case
        self.timer_deplacement : float = 1.0
        self.sprite : pygame.Surface = pygame.image.load("sprite_pj.png")

    def dessiner(self, surface: pygame.Surface) -> None:
        rect = pygame.Rect(self.x * self.taille_case, self.y * self.taille_case, self.taille_case, self.taille_case)
        pygame.draw.rect(surface, self.couleur, rect)

    def deplacer(self, carte : list[list[float]], dt_reel : float) -> None:
        self.timer_deplacement += dt_reel
        keys : pygame.key.ScancodeWrapper = pygame.key.get_pressed()
        if self.timer_deplacement >= 0.10 :
            if keys[pygame.K_UP] and self.y > 0:
                if carte[self.y - 1][self.x] >= 0.0:  # ne pas marcher dans l'eau
                    self.y -= 1
                    self.timer_deplacement = 0.0
            if keys[pygame.K_DOWN] and self.y < self.taille - 1:
                if carte[self.y + 1][self.x] >= 0.0:  # ne pas marcher dans l'eau
                    self.y += 1
                    self.timer_deplacement = 0.0
            if keys[pygame.K_LEFT] and self.x > 0:
                if carte[self.y][self.x - 1] >= 0.0:  # ne pas marcher dans l'eau
                    self.x -= 1
                    self.timer_deplacement = 0.0
            if keys[pygame.K_RIGHT] and self.x < self.taille - 1:
                if carte[self.y][self.x + 1] >= 0.0:  # ne pas marcher dans l'eau
                    self.x += 1
                    self.timer_deplacement = 0.0