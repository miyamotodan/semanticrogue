"""CLI interattiva del simulatore di run: il grafo RDF è il world state.

Uso: python -m tools.play [--new] [--seed N] [--save FILE.ttl] [--config FILE.toml]
Comandi: vai <stanza> | apri <portale> | combatti [mostro] | parla <npc>
         esamina [cosa] | valida | stato | mappa | aiuto | esci
Exit code: 0 = run terminata o uscita, 2 = errore config/parsing,
           3 = stato runtime non conforme (al resume o dopo una transizione).
"""
import argparse
import sys
from pathlib import Path

from rdflib import Graph, Literal, URIRef

from tools.common import (SAVE_PATH, label_it, load_runtime_world, local_name,
                          prose_it)
from tools.config import CONFIG_PATH, load_config
from tools.engine import (PLAYER, SR, ActionError, Engine, new_state,
                          validate_runtime)
from tools.map import build_map, to_markdown

HELP = """Comandi disponibili:
  vai <stanza>        si muove verso una stanza raggiungibile    es. vai ossario
  apri <portale>      apre un portale, se hai la chiave          es. apri sealedGate
  combatti [mostro]   affronta un mostro (nome opzionale se è
                      l'unico presente)                          es. combatti
  parla <npc>         parla con un NPC e accetta le sue quest     es. parla graveHermit
  esamina [cosa]      senza argomento osserva la stanza e può
                      scoprirne i segreti; con argomento un
                      mostro, un NPC, un portale, un oggetto in
                      inventario o un segreto già trovato        es. esamina lanterna
  stato               posizione, inventario, stato delle quest
  mappa               scrive la mappa Mermaid accanto al salvataggio
  valida              esegue subito la validazione SHACL runtime
  aiuto               mostra questo elenco
  esci                esce; la run resta salvata

I nomi accettano il nome locale (ossuary02) o la label italiana (Ossario 02),
senza distinzione di maiuscole; basta un prefisso, se non è ambiguo."""


def pick(graph: Graph, candidates, text: str, tipo: str) -> URIRef:
    """Individua un candidato dal testo digitato, per nome locale o label italiana.

    Il match esatto ha priorità; in sua assenza si accetta il prefisso, purché
    identifichi un solo candidato. Alza ActionError se nessuno corrisponde
    (`nessun <tipo>`) o se il prefisso è ambiguo (`<tipo> ambiguo`, con l'elenco).
    """
    text = text.strip().lower()
    names = {c: (local_name(c).lower(), label_it(graph, c).lower()) for c in candidates}

    exact = [c for c, forms in names.items() if text in forms]
    if exact:
        return exact[0]

    prefix = [c for c, forms in names.items() if any(f.startswith(text) for f in forms)]
    if len(prefix) == 1:
        return prefix[0]
    if len(prefix) > 1:
        opzioni = ", ".join(sorted(label_it(graph, c) for c in prefix))
        raise ActionError(f"'{text}' è ambiguo per {tipo}: corrisponde a {opzioni}")
    raise ActionError(f"nessun {tipo} corrisponde a '{text}'")


def describe_room(eng: Engine, room: URIRef) -> None:
    """Prosa, bioma e pericolo di una stanza: al primo ingresso e con `esamina`."""
    g = eng.graph()
    bioma = eng.world.value(room, SR.locatedInBiome)
    pericolo = eng.world.value(room, SR.dangerLevel)
    dettagli = [label_it(g, bioma)] if bioma is not None else []
    if pericolo is not None:
        dettagli.append(f"pericolo {pericolo}")
    if dettagli:
        print("  " + " · ".join(dettagli))
    prosa = prose_it(g, room)
    if prosa:
        print(f"  {prosa}")


def examine_targets(eng: Engine) -> set:
    """Bersagli esaminabili ora: la stanza, chi e cosa c'è, l'inventario.

    I segreti non ancora scoperti sono deliberatamente esclusi: comparirebbero
    nei messaggi di `pick()` e si rivelerebbero senza essere trovati.
    """
    targets = {eng.current_room()}
    targets |= {row.mostro for row in eng.run_query("monsters-here.rq")}
    targets |= {row.npc for row in eng.run_query("npcs-here.rq")}
    targets |= set(eng.world.subjects(SR.portalInRoom, eng.current_room()))
    targets |= set(eng.state.objects(PLAYER, SR.hasItem))
    targets |= set(eng.secrets_here(discovered=True))
    return targets


def describe(eng: Engine, target: URIRef) -> None:
    """Prosa del bersaglio più i fatti che il grafo già conosce su di lui."""
    g = eng.graph()
    print(f"\n-- {label_it(g, target)} --")
    if target == eng.current_room():
        describe_room(eng, target)
        return
    prosa = prose_it(g, target)
    if prosa:
        print(f"  {prosa}")

    fazione = eng.world.value(target, SR.belongsToFaction)
    if fazione is not None:
        print(f"  Fazione: {label_it(g, fazione)}")
    livello = eng.world.value(target, SR.minPlayerLevel)
    if livello is not None:
        print(f"  Livello consigliato: {livello}")
    rarita = eng.world.value(target, SR.rarity)
    if rarita is not None:
        print(f"  Rarità: {rarita}")
    for quest in sorted(eng.world.objects(target, SR.offersQuest), key=str):
        print(f"  Offre la quest: {label_it(g, quest)}")
    chiave = eng.world.value(target, SR.requiresItem)
    if chiave is not None:
        stanza = eng.world.value(target, SR.unlocksRoom)
        stato = "aperto" if (target, SR.isOpen, Literal(True)) in eng.state else "chiuso"
        print(f"  Richiede: {label_it(g, chiave)} · conduce a {label_it(g, stanza)} · {stato}")
    for item in sorted(eng.world.objects(target, SR.revealsItem), key=str):
        print(f"  Nascondeva: {label_it(g, item)}")


def _inventory(eng: Engine) -> set:
    return set(eng.state.objects(PLAYER, SR.hasItem))


def _completed(eng: Engine) -> set:
    return set(eng.state.subjects(SR.questStatus, Literal("completed")))


def report_gains(eng: Engine, items_before: set, quests_before: set) -> None:
    """Dice cosa è entrato in inventario e quali quest si sono completate.

    Confronta lo stato prima e dopo la transizione invece di farsi riportare i
    guadagni dal motore: così intercetta anche quelli indiretti, come la
    ricompensa di una quest che si completa entrando in una stanza già ripulita.
    """
    g = eng.graph()
    for item in sorted(_inventory(eng) - items_before, key=str):
        print(f"  Ottenuto: {label_it(g, item)}")
    for quest in sorted(_completed(eng) - quests_before, key=str):
        print(f"  Quest completata: {label_it(g, quest)}")


def show_turn(eng: Engine) -> None:
    g = eng.graph()
    room = eng.current_room()
    print(f"\n== {label_it(g, room)} ==")
    for row in eng.run_query("monsters-here.rq"):
        print(f"  Mostro: {label_it(g, row.mostro)}")
    for npc in sorted({row.npc for row in eng.run_query("npcs-here.rq")}, key=str):
        print(f"  NPC: {label_it(g, npc)}")
    for row in eng.run_query("openable-portals.rq"):
        print(f"  Portale apribile: {label_it(g, row.portale)}")
    moves = sorted({label_it(g, row.stanza) for row in eng.run_query("available-moves.rq")})
    print("  Uscite: " + (", ".join(moves) if moves else "nessuna"))


def show_status(eng: Engine) -> None:
    g = eng.graph()
    print(f"Posizione: {label_it(g, eng.current_room())}")
    items = sorted(label_it(g, i) for i in eng.state.objects(PLAYER, SR.hasItem))
    print("Inventario: " + (", ".join(items) if items else "vuoto"))
    for row in eng.run_query("quest-status.rq"):
        status = str(row.status) if row.status else "non accettata"
        print(f"Quest: {label_it(g, row.quest)} [{status}] -> {label_it(g, row.target)}")


def write_map(eng: Engine, save_path: Path) -> Path:
    """Scrive la mappa della partita in mappa.md accanto al salvataggio e ne ritorna il percorso."""
    target = save_path.parent / "mappa.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(to_markdown(build_map(eng.world, eng.state), "Mappa della partita"),
                      encoding="utf-8")
    return target


def run_validation_report(eng: Engine) -> bool:
    conforms, _, text = validate_runtime(eng.world, eng.state)
    if not conforms:
        print(text)
    return conforms


def do_command(eng: Engine, line: str, save_path: Path) -> bool:
    """Esegue un comando. Ritorna True se c'è stata una transizione di stato."""
    verb, _, arg = line.strip().partition(" ")
    verb, arg = verb.lower(), arg.strip()
    g = eng.graph()

    items_before, quests_before = _inventory(eng), _completed(eng)

    if verb == "vai":
        rooms = {row.stanza for row in eng.run_query("available-moves.rq")}
        target = pick(g, rooms, arg, "uscita")
        first_visit = (target, SR.visited, Literal(True)) not in eng.state
        eng.move_to(target)
        print(f"Ti sposti verso {label_it(g, target)}.")
        if first_visit:
            describe_room(eng, target)
        report_gains(eng, items_before, quests_before)
        return True
    if verb == "apri":
        portals = {row.portale for row in eng.run_query("openable-portals.rq")}
        portal = pick(g, portals, arg, "portale apribile")
        eng.open_portal(portal)
        stanza = eng.world.value(portal, SR.unlocksRoom)
        print(f"{label_it(g, portal)} si apre: ora puoi raggiungere {label_it(g, stanza)}.")
        return True
    if verb == "combatti":
        monsters = [row.mostro for row in eng.run_query("monsters-here.rq")]
        target = pick(g, monsters, arg, "mostro") if arg else None
        if target is None and len(monsters) == 1:
            target = monsters[0]  # per poterlo nominare nell'esito
        if eng.fight(target):
            print(f"Hai sconfitto {label_it(g, target)}.")
            report_gains(eng, items_before, quests_before)
        else:
            print(f"{label_it(g, target)} ti ha sconfitto.")
        return True
    if verb == "parla":
        npcs = {row.npc for row in eng.run_query("npcs-here.rq")}
        for quest in eng.talk_to(pick(g, npcs, arg, "NPC")):
            print(f"Quest attivata: {label_it(g, quest)}")
        report_gains(eng, items_before, quests_before)
        return True
    if verb == "esamina":
        if arg:
            describe(eng, pick(g, examine_targets(eng), arg, "bersaglio da esaminare"))
            return False
        print(f"\n-- {label_it(g, eng.current_room())} --")
        describe_room(eng, eng.current_room())
        found = eng.discover_secrets()
        for secret, items in found:
            print(f"  Scoperta: {label_it(g, secret)}")
            prosa = prose_it(g, secret)
            if prosa:
                print(f"    {prosa}")
            for item in items:
                print(f"    Ottenuto: {label_it(g, item)}")
        return bool(found)  # transizione solo se c'era qualcosa da trovare
    if verb == "valida":
        print("Stato conforme." if run_validation_report(eng) else "Stato NON conforme.")
        return False
    if verb == "stato":
        show_status(eng)
        return False
    if verb == "mappa":
        print(f"Mappa scritta in {write_map(eng, save_path)}")
        return False
    if verb == "aiuto":
        print(HELP)
        return False
    raise ActionError(f"comando sconosciuto: '{verb}' (scrivi 'aiuto' per l'elenco)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulatore di run sul knowledge graph.")
    parser.add_argument("--new", action="store_true", help="inizia una run nuova")
    parser.add_argument("--seed", type=int, help="seme RNG (sovrascrive config.toml)")
    parser.add_argument("--save", type=Path, default=SAVE_PATH, help="file di salvataggio")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="file di configurazione")
    args = parser.parse_args()

    try:
        cfg = load_config(args.config)
    except (ValueError, OSError) as e:
        print(f"Configurazione non valida: {e}", file=sys.stderr)
        return 2

    world = load_runtime_world()
    resumed = not args.new and args.save.exists()
    if resumed:
        state = Graph()
        try:
            state.parse(args.save, format="turtle")
        except Exception as e:
            print(f"Salvataggio illeggibile ({e}); usa --new per ricominciare.", file=sys.stderr)
            return 2
        print(f"Run ripresa da {args.save}.")
    else:
        state = new_state(world)
        print("Nuova run iniziata.")

    seed = args.seed if args.seed is not None else cfg.seed
    eng = Engine(world, state, player_success=cfg.player_success, seed=seed)

    if resumed and not run_validation_report(eng):
        print("Salvataggio non conforme alle shape runtime; usa --new per ricominciare.",
              file=sys.stderr)
        return 3

    args.save.parent.mkdir(parents=True, exist_ok=True)
    eng.state.serialize(args.save, format="turtle")  # turno zero: stato subito ispezionabile
    if cfg.auto_map:
        write_map(eng, args.save)  # mappa coerente con lo stato iniziale, prima della prima mossa
    if not resumed:
        describe_room(eng, eng.current_room())  # la stanza iniziale è anch'essa nuova

    while True:
        outcome = eng.outcome()
        if outcome == "victory":
            print("\nVITTORIA: quest principale completata. Fine della run.")
            return 0
        if outcome == "defeat":
            print("\nSCONFITTA: il giocatore è morto. Fine della run.")
            return 0

        show_turn(eng)
        try:
            line = input("> ")
        except EOFError:
            return 0
        if not line.strip():
            continue
        if line.strip().lower() == "esci":
            print("Uscita: la run resta salvata.")
            return 0

        try:
            changed = do_command(eng, line, args.save)
        except ActionError as e:
            print(f"Azione non ammissibile: {e}")
            continue

        if changed:
            if cfg.validation_mode == "turn" and not run_validation_report(eng):
                print("Violazione runtime dopo la transizione: bug del motore, "
                      "turno NON salvato.", file=sys.stderr)
                return 3
            eng.state.serialize(args.save, format="turtle")
            if cfg.auto_map:
                write_map(eng, args.save)


if __name__ == "__main__":
    raise SystemExit(main())
