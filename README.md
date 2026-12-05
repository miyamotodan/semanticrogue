# Semantic Rogue

Un roguelike governato da tecnologie del web semantico: il mondo di gioco (stanze, mostri, oggetti, fazioni, quest, portali) è un knowledge graph RDF, i vincoli di coerenza sono shape SHACL e le domande sul mondo sono query SPARQL.

> Questo README elenca **tutti i comandi disponibili da CLI** e viene aggiornato ogni volta che se ne aggiungono di nuovi.

## Setup (una tantum)

Richiede Python 3.12+.

Su Windows (Git Bash):

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Su Linux e macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Nei comandi che seguono si assume il venv attivo; altrimenti sostituisci `python` con `.venv/Scripts/python` (Windows) oppure `.venv/bin/python` (Linux e macOS).

## Comandi

### Validare il mondo

```bash
python -m tools.validate
```

Valida `dataset/dataset.ttl` (unito all'ontologia) contro le shape SHACL di `shacl/rogue-rules.ttl`, stampa il report e chiude con un riepilogo per livello:

```
Violation: 0  Warning: 0  Info: 0
```

| Opzione | Effetto |
|---|---|
| `--data FILE.ttl` | valida un dataset alternativo (es. un caso rotto di `tests/invalid/`) |
| `--min-severity violation\|warning\|info` | livello minimo che fa fallire la validazione (default: `violation`) |

Exit code: `0` nessun problema al livello richiesto · `1` problemi al livello richiesto o superiore · `2` errore di parsing.

I tre livelli di `sh:severity` hanno ruoli distinti:

| Livello | Significato | Esempi |
|---|---|---|
| `Violation` | il mondo è ingiocabile | stanza senza bioma, chiave orfana, ciclo lock-key, nessuna quest principale |
| `Warning` | il mondo è sbilanciato o incoerente | curva di pericolo che cala in profondità, oggetto rarissimo al primo piano, mostro troppo forte per la sua stanza, mostro di una fazione che il bioma non ammette |
| `Info` | convenzioni di authoring | manca `rdfs:label` o `rdfs:comment` in italiano o inglese |

Per default solo `Violation` blocca: `Warning` e `Info` vengono stampati senza far fallire la validazione, così guidano l'authoring senza rompere la pipeline. Per alzare il rigore:

```bash
python -m tools.validate --min-severity warning
```

Esempi su casi volutamente rotti:

```bash
python -m tools.validate --data tests/invalid/lock-key-cycle.ttl          # Violation: exit 1
python -m tools.validate --data tests/invalid/danger-curve-inverted.ttl   # Warning: exit 0
```

### Interrogare il mondo

```bash
python -m tools.query queries/01-rooms-overview.rq   # una query
python -m tools.query --all                          # tutte le query
```

| Opzione | Effetto |
|---|---|
| `--all` | esegue tutte le query in `queries/` in ordine |
| `--data FILE.ttl` | interroga un dataset alternativo |

Query disponibili:

| File | Risponde a |
|---|---|
| `01-rooms-overview.rq` | com'è fatta la mappa, piano per piano? |
| `02-connections.rq` | da quale stanza si va dove, e cosa serve per passare? |
| `03-monsters-by-room.rq` | chi incontro e dove, e sono pronto per farlo? |
| `04-lock-key-chain.rq` | dove ottengo la chiave che apre questo portale? |
| `05-quests.rq` | quali missioni esistono e cosa premiano? |
| `06-items-by-rarity.rq` | quali oggetti esistono, di che tipo e quanto rari? |
| `07-monster-candidates.rq` | quali mostri potrei plausibilmente collocare in questa stanza? |

### Eseguire i test

```bash
python -m pytest                 # tutta la suite
python -m pytest -v              # con dettaglio per test
python -m pytest tests/test_validation.py::test_authored_dataset_conforms -v   # un solo test
```

La suite (130 test) verifica che i file Turtle si carichino, che il dataset authored sia conforme alle shape e pulito a tutti i livelli di severity, che ogni query restituisca risultati, che ognuno dei casi rotti in `tests/invalid/` venga intercettato dalla shape giusta **con la severity attesa** (inclusi mondi con zero o due stanze iniziali, zero o due quest principali, un `questTier` illegale, una quest che premia la chiave d'accesso alla propria stanza obiettivo, segreti senza luogo o senza tesoro, e i cinque casi di qualità non bloccanti), gli exit code di `tools.validate` ai tre livelli, il motore (`tools/engine.py`, scoperta dei segreti inclusa), la validazione runtime su stati rotti ad arte (fra cui un oggetto da un segreto non scoperto), la CLI `tools.play` (`esamina`, `aiuto`, esiti delle azioni, descrizione delle stanze nuove, resume di un salvataggio non conforme con exit 3), la mappa (`tools.map`, fog-of-war incluso) e run end-to-end vincenti/perdenti.

### Giocare una run

```bash
python -m tools.play --new
```

Simulatore CLI a turni: il grafo RDF è il world state. Senza `--new` riprende il salvataggio esistente (default `runtime/save.ttl`) se presente, altrimenti inizia comunque una run nuova.

| Opzione | Effetto |
|---|---|
| `--new` | inizia una run nuova (ignora un eventuale salvataggio) |
| `--seed N` | seme RNG per combattimenti riproducibili (sovrascrive `seed` di `config.toml`) |
| `--save FILE.ttl` | file di salvataggio (default `runtime/save.ttl`) |
| `--config FILE.toml` | file di configurazione (default `config.toml`) |

Comandi di gioco (a runtime, uno per turno):

| Comando | Effetto |
|---|---|
| `vai <stanza>` | si muove verso una stanza raggiungibile (passaggio o portale aperto) |
| `apri <portale>` | apre un portale nella stanza corrente, se la chiave richiesta è in inventario |
| `combatti [mostro]` | affronta un mostro nella stanza corrente (il nome è opzionale se ce n'è uno solo) |
| `parla <npc>` | parla con un NPC nella stanza corrente, attiva le quest che offre |
| `esamina [cosa]` | senza argomento osserva la stanza e ne scopre i segreti; con argomento descrive un mostro, un NPC, un portale, un oggetto in inventario o un segreto già trovato |
| `valida` | esegue subito la validazione SHACL runtime e mostra il report |
| `stato` | mostra posizione, inventario e stato di tutte le quest |
| `mappa` | scrive/aggiorna la mappa Mermaid della partita in `mappa.md` accanto al salvataggio |
| `aiuto` | mostra l'elenco dei comandi con sintassi ed esempi |
| `esci` | esce; la run resta salvata sul file corrente |

Ogni azione dice cosa è cambiato nel grafo: chi è stato sconfitto, cosa è entrato in inventario, quale quest è avanzata.

**Esplorazione.** Entrando in una stanza per la prima volta la CLI ne stampa bioma, pericolo e prosa; alle rivisitazioni solo il nome. `esamina` è un'azione libera e non consuma turni, ma quando rivela un segreto diventa una transizione come le altre: viene validata e salvata. I segreti non ancora scoperti non sono nominabili — si trovano solo esaminando il luogo. La prosa di gioco viene da `sr:flavorText`, con fallback su `rdfs:comment`.

Gli argomenti dei comandi accettano il nome locale (`ossuary02`) o la label italiana (`Ossario 02`), case-insensitive. Basta anche un prefisso, purché identifichi un solo bersaglio: dalla Sala 08 `vai cri` va alla Cripta 07, ma `vai c` è ambiguo (Cappella, Cavità, Cripta) e viene rifiutato con l'elenco delle alternative. Un match esatto ha comunque la precedenza sul prefisso. La run termina da sola in vittoria (quest principale completata, cioè quella con `sr:questTier "main"`) o sconfitta (giocatore morto): completare una quest secondaria non chiude la partita.

Exit code: `0` fine run/uscita normale · `2` errore di configurazione o salvataggio illeggibile (suggerisce `--new`) · `3` stato runtime non conforme alle shape (al resume di un salvataggio non conforme, o dopo una transizione: bug del motore) — il turno/salvataggio non viene riscritto.

Configurazione in `config.toml` (versionato, alla radice del repo): `[validation] mode` = `"turn"` (valida dopo ogni transizione, default) o `"on-demand"` (solo col comando `valida`); `[combat] player_success` = probabilità di vittoria del player in `[0, 1]` (default `1.0`); `[map] auto` = se `true`, riscrive `mappa.md` accanto al salvataggio dopo ogni azione riuscita (default `false`); `seed` (top-level, opzionale) per run riproducibili.

Le query in `queries/runtime/` (`available-moves.rq`, `openable-portals.rq`, `monsters-here.rq`, `npcs-here.rq`, `quest-status.rq`, `secrets-here.rq`) sono usate dal motore (`tools/engine.py`) e richiedono il runtime graph di una partita in corso: non sono raccolte da `tools.query --all` né documentate nella tabella query sopra.

### Esportare la mappa del dungeon

```bash
python -m tools.map                      # stampa il diagramma Mermaid su stdout
python -m tools.map -o mappa.md          # scrive un markdown (preview in VS Code/GitHub)
python -m tools.map --save runtime/save.ttl -o mappa.md   # con lo stato della partita
```

| Opzione | Effetto |
|---|---|
| `--data FILE.ttl` | usa un dataset alternativo |
| `--save FILE.ttl` | sovrappone lo stato di una partita (default `runtime/save.ttl` se esiste) |
| `-o FILE.md` | scrive un file markdown invece di stampare su stdout |

La mappa raggruppa le stanze per piano e mostra mostri (👹/👑, ☠ se sconfitti), NPC (🧙), portali (🔒 chiusi, 🔓 aperti), la stanza del player (🧝, evidenziata) e lo stato delle quest. Con un salvataggio (partita in corso) è attivo il fog-of-war: le stanze già visitate mostrano nome e contenuto, quelle ancora ignote appaiono come nodi scuri anonimi (`???`) — resta visibile la topologia (dove si può andare), non cosa contengono. Senza salvataggio la mappa del mondo authored è completa. Exit code: `0` ok · `2` errore di parsing.

## Struttura del progetto

```
ontology/rogue.ttl      # Model: classi e proprietà (OWL) del contenuto
ontology/runtime.ttl    # Model: vocabolario dello stato di partita (Player, currentRoom, ...)
dataset/dataset.ttl     # Content: il mondo authored
shacl/rogue-rules.ttl   # Validation: le shape SHACL del contenuto
shacl/runtime-rules.ttl # Validation: le shape SHACL dello stato di partita
queries/*.rq            # le query SPARQL elencate sopra
queries/runtime/*.rq    # query usate dal motore (tools/engine.py), non da tools.query
tools/                  # le CLI (validate, query, play, map) e il motore (engine.py, config.py)
tests/                  # pytest + casi volutamente rotti (tests/invalid/)
docs/notes/             # note di studio, una per fase di sviluppo
obiettivo.md            # visione e roadmap del progetto
config.toml             # configurazione del simulatore (tools.play)
```
