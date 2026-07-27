"""
determinisme.py — Vérifie que le voyage temporel est déterministe.

Principe : si on avance d'un an, qu'on recule, puis qu'on ré-avance, on doit
retrouver EXACTEMENT le même état. Deux contrôles sont faits :

  1. reculer est l'inverse exact d'avancer
       (l'état après recul == l'état de départ)
  2. ré-avancer reproduit le même futur
       (le futur n°1 == le futur n°2)

Usage :
    python3 determinisme.py

Pas besoin de pygame ni d'affichage : on ne touche qu'à la logique.
"""

import hashlib
from carte import Carte
from monde import Monde
from habitant import Habitant

SEED = 150593
TAILLE = 65
PIXELS_PAR_CASE = 16
POPULATION_BASE = 50

# Nombre d'années de "préchauffage" avant le test, pour partir d'un monde
# déjà peuplé, avec des maisons, des relations, etc. (cas plus réaliste).
ANNEES_PRECHAUFFAGE = 3


def signature(monde: Monde):
    """
    Produit une chaîne de caractères qui résume l'état du monde.

    Deux signatures identiques caractère par caractère => deux états identiques
    sur tout ce qui est inclus ci-dessous.

    IMPORTANT : on trie les habitants par une clé stable (prénom, nom, année
    d'arrivée, sexe) AVANT de construire la chaîne. Sans ce tri, l'ordre de la
    liste monde.habitants (qui change au gré des morts/naissances) ferait
    apparaître de fausses divergences.
    """
    parties = []

    # En-tête : compteurs globaux + temps
    parties.append(
        f"annee={monde.annee} "
        f"jour={monde.jour_annee} "
        f"minute={monde.minute} "
        f"pop={sum(len(f.membres) for f in monde.familles)} "
        f"fam={len(monde.familles)} "
        f"maisons={len(monde.maisons)}"
    )

    # Habitants, triés par clé stable

    habitants : list[Habitant]= []
    for f in monde.familles:
        for m in f.membres:
            habitants.append(m)
    habitants_tries = sorted(
        habitants,
        key=lambda h: (h.prenom, h.famille.nom, h.annee_arrivee, h.sexe),
    )
    for h in habitants_tries:
        # Ressources de la famille (sur la Famille, pas l'habitant)
        if h.famille is not None:
            monnaie = h.famille.monnaie
            nourriture = h.famille.nourriture
            bois = h.famille.bois
            a_maison = h.famille.maison is not None
        else:
            monnaie = nourriture = bois = -1
            a_maison = False

        # Conjoint et meilleure relation : on identifie par prénom+nom+arrivée
        # (jamais par id(), qui change à chaque recréation d'objet)
        if h.conjoint is not None:
            conjoint = f"{h.conjoint.prenom}{h.conjoint.famille.nom}{h.conjoint.annee_arrivee}"
        else:
            conjoint = "-"

        nb_relations = len(h.relations)

        # Empreinte de l'état du RNG de l'habitant : c'est ce qu'on veut
        # désormais inclure pour détecter une divergence de RNG invisible
        # dans les attributs habituels.
        rng_hab = hashlib.md5(repr(h.rng.getstate()).encode()).hexdigest()[:8]

        parties.append(
            f"{h.prenom}|{h.famille.nom}|{h.sexe}|age={h.age}|pos={h.position}"
            f"|metier={h.metier}|humeur={h.humeur}"
            f"|malade={h.malade}"
            f"|monnaie={monnaie}|nourriture={nourriture}|bois={bois}"
            f"|maison={a_maison}|conjoint={conjoint}|rel={nb_relations}"
            f"|rng={rng_hab}"
        )

    return "\n".join(parties)


def premiere_difference(sig_a, sig_b):
    """Renvoie la première ligne qui diffère entre deux signatures, ou None."""
    lignes_a = sig_a.split("\n")
    lignes_b = sig_b.split("\n")
    for i, (la, lb) in enumerate(zip(lignes_a, lignes_b)):
        if la != lb:
            return i, la, lb
    # Si une signature est plus longue que l'autre
    if len(lignes_a) != len(lignes_b):
        i = min(len(lignes_a), len(lignes_b))
        la = lignes_a[i] if i < len(lignes_a) else "(absent)"
        lb = lignes_b[i] if i < len(lignes_b) else "(absent)"
        return i, la, lb
    return None


def main():
    carte = Carte(TAILLE, PIXELS_PAR_CASE, SEED)
    monde = Monde(carte, SEED)
    monde.demarrer_simulation(POPULATION_BASE)

    # Préchauffage : on avance quelques années pour avoir un monde "vivant"
    for _ in range(ANNEES_PRECHAUFFAGE):
        monde.avancer_annee()

    # --- Point de départ du test ---
    sig_depart = signature(monde)

    # 1. Avancer d'un an -> futur n°1
    monde.avancer_annee()
    sig_futur_1 = signature(monde)

    # 2. Reculer d'un an -> on doit revenir au point de départ
    monde.reculer_annee()
    sig_apres_recul = signature(monde)

    # 3. Ré-avancer d'un an -> futur n°2
    monde.avancer_annee()
    sig_futur_2 = signature(monde)

    # ----------------------------------------------------------------
    # Résultats
    # ----------------------------------------------------------------
    print("=" * 60)
    print("TEST DE DÉTERMINISME — Timisland")
    print("=" * 60)
    print(f"Seed={SEED}  Population de base={POPULATION_BASE}  "
          f"Préchauffage={ANNEES_PRECHAUFFAGE} an(s)")
    print("-" * 60)

    # Contrôle 1 : reculer == inverse d'avancer
    if sig_depart == sig_apres_recul:
        print("[OK ]  Reculer ramène exactement au point de départ.")
    else:
        print("[NON]  Reculer NE ramène PAS au point de départ.")
        diff = premiere_difference(sig_depart, sig_apres_recul)
        if diff:
            i, la, lb = diff
            print(f"        Première différence (ligne {i}) :")
            print(f"          départ : {la}")
            print(f"          recul  : {lb}")

    # Contrôle 2 : ré-avancer reproduit le même futur
    if sig_futur_1 == sig_futur_2:
        print("[OK ]  Ré-avancer reproduit exactement le même futur.")
    else:
        print("[NON]  Ré-avancer produit un futur DIFFÉRENT.")
        diff = premiere_difference(sig_futur_1, sig_futur_2)
        if diff:
            i, la, lb = diff
            print(f"        Première différence (ligne {i}) :")
            print(f"          futur 1 : {la}")
            print(f"          futur 2 : {lb}")

    print("-" * 60)
    if sig_depart == sig_apres_recul and sig_futur_1 == sig_futur_2:
        print("RÉSULTAT : DÉTERMINISTE ✓")
    else:
        print("RÉSULTAT : NON DÉTERMINISTE ✗")
    print("=" * 60)


if __name__ == "__main__":
    main()