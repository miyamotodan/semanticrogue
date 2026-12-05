"""La CLI del simulatore: avvio, comandi, autosave e resume (via subprocess)."""
import subprocess
import sys

from rdflib import Graph

from tools.common import ROOT


def run_cli(args, commands, save_path):
    """Lancia tools.play con input scriptato; ritorna il CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "tools.play", "--save", str(save_path), *args],
        input="\n".join(commands) + "\n",
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT, timeout=120,
    )


def test_new_run_shows_start_room_and_quits(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Ingresso delle Catacombe" in result.stdout
    assert save.exists()  # autosave del turno zero


def test_moves_are_persisted_and_resumed(tmp_path):
    save = tmp_path / "save.ttl"
    first = run_cli(["--new"], ["vai ossuary02", "esci"], save)
    assert first.returncode == 0, first.stderr
    g = Graph()
    g.parse(save, format="turtle")
    assert "ossuary02" in g.serialize(format="turtle")
    resumed = run_cli([], ["esci"], save)  # senza --new: resume
    assert resumed.returncode == 0, resumed.stderr
    assert "Ossario 02" in resumed.stdout


def test_invalid_action_does_not_crash(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai sanctum01", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "non" in result.stdout.lower()  # messaggio di azione rifiutata


def test_prefix_match_when_unambiguous(tmp_path):
    save = tmp_path / "save.ttl"
    # Dall'ingresso le uscite sono "Ossario 02" e "Cappella Profanata":
    # "vai oss" basta perché nessun'altra uscita inizia per "oss".
    result = run_cli(["--new"], ["vai oss", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Ossario 02" in result.stdout


def test_prefix_match_is_rejected_when_ambiguous(tmp_path):
    save = tmp_path / "save.ttl"
    # Nella Sala 08 le uscite sono Cappella Profanata, Cripta 07 e Cavità Fungina:
    # "vai c" è ambiguo e deve essere rifiutato senza muovere il player.
    result = run_cli(["--new"], [
        "vai ossario", "vai cripta", "vai sala",  # ingresso -> ossuary02 -> crypt07 -> hall08
        "vai c",                                   # ambiguo: nessuna transizione
        "esci",
    ], save)
    assert result.returncode == 0, result.stderr
    assert "ambigu" in result.stdout.lower()
    # È rimasto nella Sala 08 dopo il comando ambiguo (nessuna transizione).
    assert result.stdout.rstrip().count("Sala 08") >= 2


def test_exact_match_wins_over_being_a_prefix_of_another(tmp_path):
    save = tmp_path / "save.ttl"
    # "vai cripta 07" indica esattamente la Cripta 07: il match esatto ha priorità
    # e non è ambiguo, anche se fosse prefisso di un'altra uscita.
    result = run_cli(["--new"], [
        "vai ossario", "vai cripta", "vai sala",  # -> hall08
        "vai cripta 07",                           # match esatto sulla label
        "esci",
    ], save)
    assert result.returncode == 0, result.stderr
    assert "ambigu" not in result.stdout.lower()


def test_side_quest_run_does_not_end_with_victory(tmp_path):
    """Completare recoverRelic (quest secondaria) non chiude la run dalla CLI."""
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"], [
        "parla graveHermit",       # attiva recoverRelic (target: sanctum01) e endTheCourt
        "vai ossuary02",
        "combatti",                # Ratto delle Cripte
        "vai crypt07",
        "combatti",                # Custode d'Ossa -> Chiave d'Avorio
        "apri sealedGate",
        "vai Santuario 01",        # label italiana, case-insensitive
        "combatti",                # Tiranno della Cripta -> recoverRelic completata
        "stato",
        "esci",
    ], save)
    assert result.returncode == 0, result.stderr
    assert "vittoria" not in result.stdout.lower()
    # La quest si è davvero completata: la sua ricompensa è in inventario.
    assert "Reliquia del Santuario" in result.stdout


def test_victory_run_with_labels(tmp_path):
    """La vittoria arriva solo completando endTheCourt, la quest principale."""
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"], [
        "parla graveHermit",       # attiva recoverRelic e endTheCourt
        "vai ossuary02",
        "combatti",                # Ratto delle Cripte
        "vai crypt07",
        "combatti",                # Custode d'Ossa -> Chiave d'Avorio
        "vai Sala 08",             # label italiana, case-insensitive
        "vai fungalHollow01",
        "combatti",                # Strisciante delle Spore
        "vai sporeNest02",
        "combatti Bruto Miceliale",
        "combatti Madre delle Spore",   # -> Cuore di Spore
        "apri mycelialSeal",
        "vai Cripta del Trono",    # label italiana
        "combatti",                # Re Morto -> endTheCourt completata
    ], save)
    assert result.returncode == 0, result.stderr
    assert "vittoria" in result.stdout.lower()


def test_corrupted_save_exits_2(tmp_path):
    save = tmp_path / "save.ttl"
    save.write_text("questo non è turtle @@@", encoding="utf-8")
    result = run_cli([], ["esci"], save)
    assert result.returncode == 2
    assert "--new" in result.stderr


def test_nonconformant_save_exits_3_and_is_not_rewritten(tmp_path):
    save = tmp_path / "save.ttl"
    save.write_text(
        """@prefix sr: <http://example.org/semantic-roguelike#> .
@prefix ex: <http://example.org/id/> .
ex:player a sr:Player ; sr:currentRoom ex:crypt07 .
ex:sealedGate sr:isOpen true .
""",
        encoding="utf-8",
    )
    before = save.read_text(encoding="utf-8")
    result = run_cli([], ["esci"], save)
    assert result.returncode == 3
    assert "Conforms: False" in result.stdout
    after = save.read_text(encoding="utf-8")
    assert after == before


def test_mappa_command_writes_map_next_to_save(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["mappa", "esci"], save)
    assert result.returncode == 0, result.stderr
    content = (tmp_path / "mappa.md").read_text(encoding="utf-8")
    assert "```mermaid" in content
    assert "🧝" in content  # la stanza del player è marcata


def test_auto_map_regenerates_after_successful_action(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[map]\nauto = true\n", encoding="utf-8")
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--config", str(cfg)], ["vai ossario", "esci"], save)
    assert result.returncode == 0, result.stderr
    content = (tmp_path / "mappa.md").read_text(encoding="utf-8")  # creata senza comando `mappa`
    assert "```mermaid" in content
    assert "🧝 Ossario 02" in content  # il player è sull'Ossario dopo lo spostamento


def test_auto_map_off_does_not_write_map(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[map]\nauto = false\n", encoding="utf-8")
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--config", str(cfg)], ["vai ossario", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "mappa.md").exists()


def test_auto_map_writes_map_at_turn_zero(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[map]\nauto = true\n", encoding="utf-8")
    save = tmp_path / "save.ttl"
    # Esce subito, senza muoversi: la mappa deve già esistere e riflettere lo stato iniziale.
    result = run_cli(["--new", "--config", str(cfg)], ["esci"], save)
    assert result.returncode == 0, result.stderr
    content = (tmp_path / "mappa.md").read_text(encoding="utf-8")
    assert "🧝 Ingresso delle Catacombe" in content  # player nella stanza iniziale


def test_aiuto_lists_commands(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["aiuto", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "esamina [cosa]" in result.stdout
    assert "vai <stanza>" in result.stdout


def test_unknown_command_points_to_aiuto(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["pippo", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "aiuto" in result.stdout


def test_start_room_is_described_at_turn_zero(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["esci"], save)
    assert result.returncode == 0, result.stderr
    assert "La volta è franata" in result.stdout   # flavorText dell'ingresso
    assert "Catacombe" in result.stdout             # bioma


def test_new_room_is_described_only_once(tmp_path):
    """La prosa esce al primo ingresso, non alle rivisitazioni."""
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "vai ingresso", "vai ossario", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("Deposito di ossa antiche") == 1
    assert result.stdout.count("Ossario 02") > 1    # il nome invece si ripete


def test_esamina_without_argument_describes_current_room(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["esamina", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "pericolo 1" in result.stdout


def test_esamina_monster_shows_faction_and_level(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "esamina ratto", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Corte dei Morti" in result.stdout
    assert "Livello consigliato" in result.stdout


def test_esamina_inventory_item_shows_rarity(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"],
                     ["vai ossario", "combatti", "esamina spada", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Rarità" in result.stdout


def test_esamina_unknown_target_is_rejected(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["esamina drago", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "nessun bersaglio" in result.stdout.lower()


def test_esamina_discovers_secret_and_persists(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "esamina", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Nicchia Murata" in result.stdout
    assert "Ciondolo d'Osso" in result.stdout
    # La scoperta è una transizione: validata e scritta nel salvataggio.
    g = Graph()
    g.parse(save, format="turtle")
    assert "discovered" in g.serialize(format="turtle")


def test_esamina_twice_does_not_rediscover(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "esamina", "esamina", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("Scoperta:") == 1


def test_discovered_secret_is_examinable_by_name(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "esamina", "esamina nicchia", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("Le ossa accatastate") == 2  # alla scoperta e al riesame


def test_undiscovered_secret_is_not_examinable_by_name(tmp_path):
    """Un segreto non trovato non si nomina: comparirebbe nei messaggi di pick()."""
    save = tmp_path / "save.ttl"
    result = run_cli(["--new"], ["vai ossario", "esamina nicchia", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "nessun bersaglio" in result.stdout.lower()
    assert "Nicchia Murata" not in result.stdout


def test_combat_reports_defeated_monster_and_loot(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"], ["vai ossario", "combatti", "esci"], save)
    assert result.returncode == 0, result.stderr
    assert "Hai sconfitto Ratto delle Cripte" in result.stdout
    assert "Ottenuto: Spada Arrugginita" in result.stdout


def test_opening_portal_reports_unlocked_room(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"], [
        "vai ossario", "combatti", "vai crypt07", "combatti", "apri sealedGate", "esci",
    ], save)
    assert result.returncode == 0, result.stderr
    assert "Santuario 01" in result.stdout


def test_quest_completion_is_announced(tmp_path):
    save = tmp_path / "save.ttl"
    result = run_cli(["--new", "--seed", "7"], [
        "parla graveHermit", "vai ossario", "combatti", "vai crypt07", "combatti",
        "apri sealedGate", "vai Santuario 01", "combatti", "esci",
    ], save)
    assert result.returncode == 0, result.stderr
    assert "Quest completata: Recupera la Reliquia" in result.stdout
