import cProfile, pstats
from carte import Carte
from monde import Monde

SEED = 150593
carte = Carte(65, 16, SEED)
monde = Monde(carte, SEED)
monde.demarrer_simulation(50)

profileur = cProfile.Profile()
profileur.enable()
monde.avancer_annee()          # l'opération à mesurer
profileur.disable()

stats = pstats.Stats(profileur)
stats.sort_stats("cumulative")
stats.print_stats(20)          # les 20 fonctions les plus coûteuses