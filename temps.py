from monde import Monde, DT_FIXE


class Temps:
    
    def __init__(self, monde: Monde) -> None:
        self.monde : Monde= monde
        self.accumulateur : float= 0.0
        self.en_pause : bool = False

    @property
    def annee(self) -> int:
        return self.monde.annee
    
    @property
    def saison(self) -> str:
        return self.monde.saison
    
    @property
    def jour_saison(self) -> int:
        return self.monde.jour_saison
    
    @property
    def heure(self) -> int:
        return self.monde.heure
    
    @property
    def minute_courante(self) -> int:
        return self.monde.minute_courante

    @property
    def vitesse(self) -> float:
        return self.monde.vitesse
    
    def avancer(self, dt_reel) -> None :
        if self.en_pause:
            return
        minute_de_jeu : float = dt_reel * self.vitesse
        self.accumulateur += minute_de_jeu
        while self.accumulateur >= DT_FIXE:
            self.accumulateur -= DT_FIXE
            self.monde._pas_simulation(DT_FIXE)

    def basculer_pause(self) -> None:
        self.en_pause = not self.en_pause

    def changer_vitesse(self, delta_index : int) -> None:
        paliers : list[float] = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 512.0, 1024.0]
        idx : int = paliers.index(self.monde.vitesse) if self.monde.vitesse in paliers else 1
        idx = max(0, min(len(paliers) - 1, idx + delta_index))
        self.monde.vitesse = paliers[idx]
    
    def avancer_annee(self) -> None:
        self.monde.avancer_annee()

    def reculer_annee(self) -> None:
        self.monde.reculer_annee()