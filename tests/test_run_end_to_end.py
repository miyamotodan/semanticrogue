"""Una run completa eseguita dal motore: il criterio di successo di M3, dimostrato."""
from rdflib import Graph, Literal

from tools.common import load_runtime_world
from tools.engine import EX, PLAYER, SR, Engine, new_state, validate_runtime

WORLD = load_runtime_world()


def test_scripted_side_quest_run_does_not_end_the_run(tmp_path):
    """Completare una quest secondaria non chiude la run.

    Regressione del bug per cui outcome() dichiarava vittoria alla prima quest
    completata, qualunque fosse: qui recoverRelic (sr:questTier "side") viene
    portata a termine e la run deve continuare.
    """
    eng = Engine(WORLD, new_state(WORLD), player_success=1.0, seed=42)

    eng.talk_to(EX.graveHermit)          # accetta recoverRelic (target: sanctum01)
    eng.move_to(EX.ossuary02)
    eng.fight()                          # Ratto delle Cripte
    eng.move_to(EX.crypt07)
    eng.fight()                          # Custode d'Ossa -> Chiave d'Avorio
    assert (PLAYER, SR.hasItem, EX.ivoryKey) in eng.state
    eng.open_portal(EX.sealedGate)
    eng.move_to(EX.sanctum01)
    assert eng.outcome() is None         # il Tiranno è ancora vivo
    eng.fight()                          # Tiranno della Cripta -> quest completata

    assert (EX.recoverRelic, SR.questStatus, Literal("completed")) in eng.state
    assert eng.outcome() is None         # quest secondaria: la run prosegue

    # Il grafo finale è conforme alle shape runtime.
    conforms, _, text = validate_runtime(WORLD, eng.state)
    assert conforms, text

    # Il salvataggio è rileggibile e rivalidabile a freddo, senza il motore.
    save = tmp_path / "save.ttl"
    eng.state.serialize(save, format="turtle")
    cold = Graph()
    cold.parse(save, format="turtle")
    assert len(cold) == len(eng.state)
    conforms, _, text = validate_runtime(WORLD, cold)
    assert conforms, text


def test_scripted_main_quest_run_wins(tmp_path):
    """La run si chiude in vittoria solo completando la quest principale.

    Percorso completo fino alla Cripta del Trono: due chiavi da ottenere
    (Chiave d'Avorio e Cuore di Spore) e il Re Morto da sconfiggere.
    """
    eng = Engine(WORLD, new_state(WORLD), player_success=1.0, seed=42)

    eng.talk_to(EX.graveHermit)          # accetta recoverRelic e endTheCourt
    eng.move_to(EX.ossuary02)
    eng.fight()                          # Ratto delle Cripte
    eng.move_to(EX.crypt07)
    eng.fight()                          # Custode d'Ossa -> Chiave d'Avorio
    eng.move_to(EX.hall08)
    eng.move_to(EX.fungalHollow01)
    eng.fight()                          # Strisciante delle Spore
    eng.move_to(EX.sporeNest02)
    eng.fight(EX.myceliumBrute)          # due mostri qui: target espliciti
    eng.fight(EX.sporeMother)            # -> Cuore di Spore
    assert (PLAYER, SR.hasItem, EX.sporeHeart) in eng.state
    assert eng.outcome() is None         # la Corte dei Morti è ancora in piedi
    eng.open_portal(EX.mycelialSeal)
    eng.move_to(EX.throneVault01)
    eng.fight()                          # Re Morto -> endTheCourt completata

    assert (EX.endTheCourt, SR.questStatus, Literal("completed")) in eng.state
    assert eng.outcome() == "victory"
    # La quest secondaria non è servita per vincere: resta accettata e incompiuta.
    assert (EX.recoverRelic, SR.questStatus, Literal("active")) in eng.state

    conforms, _, text = validate_runtime(WORLD, eng.state)
    assert conforms, text


def test_scripted_losing_run():
    eng = Engine(WORLD, new_state(WORLD), player_success=0.0, seed=42)
    eng.move_to(EX.ossuary02)
    assert eng.fight() is False
    assert eng.outcome() == "defeat"
    conforms, _, text = validate_runtime(WORLD, eng.state)
    assert conforms, text  # anche la morte è uno stato coerente


def test_seeded_combat_is_reproducible():
    for _ in range(2):
        eng = Engine(WORLD, new_state(WORLD), player_success=0.5, seed=123)
        eng.move_to(EX.ossuary02)
        first = eng.fight()
        eng2 = Engine(WORLD, new_state(WORLD), player_success=0.5, seed=123)
        eng2.move_to(EX.ossuary02)
        assert eng2.fight() == first
