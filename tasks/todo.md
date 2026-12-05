# Todo — Blocco A (P2 bioma/fazione) + Blocco B (CLI narrativa)

Nota di studio: `docs/notes/09-esplorazione-e-segreti.md`

- [x] A1: `sr:allowsFaction` nell'ontologia
- [x] A2: fazioni ammesse dai due biomi nel dataset
- [x] A3: `sr:BiomeFactionCompatibilityShape` (Warning)
- [x] A4: caso rotto bioma/fazione + riga in `BROKEN_CASES`
- [x] A5: verifica che i Warning nuovi non rompano i micro-mondi esistenti
- [x] A6: `queries/07-monster-candidates.rq`, primo mattone della Fase 5
- [x] B1: `sr:Secret`, `sr:secretInRoom`, `sr:revealsItem`, `sr:flavorText`
- [x] B2: `sr:discovered` nell'ontologia runtime
- [x] B3: `sr:SecretShape`, bilingue sui segreti, `OrphanKey` e `RequiredKey` estese
- [x] B4: `sr:DiscoveredFlagShape` e terza provenienza in `ItemProvenanceShape`
- [x] B5: tre segreti, due oggetti nuovi, flavorText per le stanze "meta"
- [x] B6: `queries/runtime/secrets-here.rq`
- [x] B7: `prose_it()` in `tools/common.py`
- [x] B8: `secrets_here()` e `discover_secrets()` nell'Engine
- [x] B9: esiti espliciti, descrizione delle stanze, `esamina`, `aiuto`
- [x] B10: test (validation, engine, runtime, CLI)
- [x] B11: documentazione

## Review (2026-12-05)

**Blocco A.** `sr:Biome` passa da etichetta a nodo con proprietà. La stessa
tripla `sr:allowsFaction` viene letta da due lati: diagnostico (la shape segnala
un mostro in un bioma che non ammette la sua fazione) e generativo (la query dei
candidati). È il meccanismo su cui si regge la Fase 5.

**Blocco B.** La CLI dice ora cosa cambia nel grafo a ogni azione, descrive le
stanze al primo ingresso e permette di esaminare luoghi, creature e oggetti.
I segreti sono nodi del grafo con uno stato di scoperta runtime.

Suite da 104 a **130 test**. Dataset pulito a tutti i livelli di severity.

### Decisioni motivate

- **Severity `Warning` per bioma/fazione**: il mondo resta giocabile, si rompe
  solo la coerenza tematica. E un `Violation` impedirebbe a un generatore di
  produrre un mondo imperfetto e poi migliorarlo — serve una funzione di
  qualità, non un cancello.
- **Target dal lato giusto**: la shape ha come focus la stanza, non il mostro.
  Tecnicamente perché navigando `sr:hostsMonster` si raggiungono i boss senza
  reasoning RDFS; semanticamente perché è la stanza che l'autore deve correggere.
- **`esamina` senza argomento osserva la stanza**: è il gesto più frequente.
  È azione libera, ma diventa transizione (validata e salvata) quando scopre.
- **Un segreto non scoperto non è nominabile**: comparirebbe nei messaggi di
  ambiguità di `pick()`, rivelandosi senza essere trovato.
- **Esiti espliciti via diff dello state graph** invece di arricchire le firme
  dell'Engine: intercetta anche i guadagni indiretti, come la ricompensa di una
  quest che si completa parlando con un NPC — prima del tutto silenziosa.
- **`sr:flavorText` con fallback su `rdfs:comment`**: 37 commenti su 41 erano
  già diegetici, solo 4 parlavano di run e progressione. Nessuna riscrittura
  di massa.
- **Shape estese, non aggirate**: `ItemProvenanceShape`, `OrphanKeyShape` e
  `RequiredKeyMustExistInWorld` hanno acquisito la terza fonte. Verificate in
  entrambe le direzioni: il caso nuovo diventa conforme e i casi rotti restano
  rotti.

### Limiti noti

- I segreti sono una terza fonte di oggetti fuori dai vincoli di
  rarità/profondità (i tesori attuali hanno rarità 2 e 4, il caso non si dà).
- `sr:LockKeyCycleShape` non considera i segreti: over-engineering finché nessun
  segreto rivela una chiave di portale.
- La compatibilità è per fazione, non per singolo mostro.

### Prossimo passo

Resta l'ontologia degli effetti (armi e incantesimi che *fanno* qualcosa), che
richiede prima `sr:hitPoints` e un combattimento sottrattivo — e che anticipa
deliberatamente la Fase 3 di `obiettivo.md`.

# Todo — Blocco F2+F1+P1 (fix prioritari + severity)

Piano: `/home/utente/.claude/plans/nifty-skipping-flamingo.md`
Nota di studio: `docs/notes/08-severity-e-qualita.md`

- [x] Task 1 (F2): setup del README per Windows e Linux/macOS
- [x] Task 2 (F1): `sr:questTier` nell'ontologia
- [x] Task 3 (F1): shape di forma, unicità ed esistenza della quest principale
- [x] Task 4 (F1): `questTier` sulle tre quest del dataset
- [x] Task 5 (F1): casi rotti (due main, nessuna main, valore illegale)
- [x] Task 6 (F1): `outcome()` deriva la vittoria dal grafo
- [x] Task 7 (F1): riscrittura dei test che il fix rompe + run della quest principale
- [x] Task 8 (P1): `--min-severity` e exit code per livello in `tools/validate.py`
- [x] Task 9 (P1): harness a 4-tuple, con la severity attesa asserita
- [x] Task 10 (P1): vincolo bilingue (Info) + caso rotto
- [x] Task 11 (P1): danger curve, livello/pericolo, rarità/profondità (Warning) + 3 casi rotti
- [x] Task 12 (P1): test degli exit code CLI + dataset pulito a tutti i livelli
- [x] Task 13: documentazione (README, lessons, CLAUDE.md, nota 08)

## Review (2026-12-05)

**Il bug chiuso.** `outcome()` dichiarava vittoria alla prima quest completata,
e le tre quest del dataset erano indistinguibili nel grafo: completare
`cullTheSpores` (piano 3) chiudeva la run come il finale al piano 4. Ora
`sr:questTier "main"` è un fatto del contenuto, con due shape che ne impongono
unicità ed esistenza, e il motore lo legge invece di decidere da sé.

**Severity a tre livelli.** `Violation` blocca, `Warning` segnala il
bilanciamento, `Info` le convenzioni. `tools.validate --min-severity` alza la
soglia su richiesta; per default solo `Violation` fa exit 1. Quattro vincoli di
qualità nuovi, tutti verdi sul dataset authored (verificato: zero risultati a
ogni livello) e ciascuno con il suo caso rotto.

Suite da 85 a **103 test**. `tools.validate` exit 0 anche con
`--min-severity info`.

### Decisioni motivate

- **Danger curve come monotonia a coppie** (una stanza profonda non deve essere
  meno pericolosa di una più superficiale) invece di "minimo del piano
  precedente": evita aggregati SPARQL, intercetta anche i salti di più piani, e
  il focus node è la stanza da correggere.
- **Due shape per rarità/profondità** (`RarityDepthShape` per il bottino,
  `RarityDepthQuestShape` per le ricompense) invece di una con `UNION`: più
  leggibili e al riparo dal bug rdflib sulle unioni. Entrambe le fonti sono
  reali nel mondo attuale (`relicOfDawn` rarity 9 è un quest reward).
- **Target "dal lato giusto"**: `MonsterLevelFitsRoomShape` ha come target la
  stanza, non il mostro. Così la query naviga `sr:hostsMonster` e raggiunge i
  boss senza reasoning RDFS, e il focus node è la risorsa da correggere.
- **I file di `tests/invalid/` restano senza annotazioni bilingui**, quindi
  emettono `Info`. Sono scheletri di test: annotarli in due lingue sarebbe
  rumore. È il motivo per cui il vincolo bilingue è `Info` e non `Violation`.
- **Il vincolo bilingue è espresso con `sh:targetClass` multiplo** e non in
  SPARQL: così copre `Boss`/`Weapon`/`Consumable`/`KeyItem` per ereditarietà,
  senza elencarle.
- **I test rotti dal fix sono stati riscritti, non aggiustati**: la run
  end-to-end che prima dimostrava la vittoria ora è la regressione del bug
  (side quest completata → la run prosegue), e una run nuova arriva fino alla
  Cripta del Trono per la vittoria vera.

### Prossimo passo

Dal piano di priorità restano aperti: compatibilità bioma/mostro (P2, primo
passo esprimibile della Fase 5) e l'ontologia degli effetti (E1–E5), che
richiede però `sr:hitPoints` e un combattimento sottrattivo.

# Todo — M3 (Playable Simulation)

Piano dettagliato: `docs/superpowers/plans/2026-07-17-m3-playable-simulation.md`
Spec: `docs/superpowers/specs/2026-07-17-m3-playable-simulation-design.md`

- [x] Task 1: gap ontologico `sr:npcInRoom`, NPC collocati e shape di collocazione
- [x] Task 2: vocabolario runtime (`ontology/runtime.ttl`) e `load_runtime_world`
- [x] Task 3: `config.toml` + `tools/config.py` (modalità validazione, probabilità combattimento, seed)
- [x] Task 4: query runtime (`queries/runtime/`) e scheletro `Engine` (stato iniziale e letture)
- [x] Task 5: transizioni `move_to` e `open_portal` con completamento quest
- [x] Task 6: transizioni `fight` (probabilistico) e `talk_to`, esito della run
- [x] Task 7: shape SHACL runtime (`shacl/runtime-rules.ttl`) + `validate_runtime` con stati rotti ad arte
- [x] Task 8: CLI `tools/play.py` a turni con autosave, resume e validazione configurabile
- [x] Task 9: run end-to-end vincente e perdente, save rivalidabile a freddo
- [x] Task 10: nota di studio sul runtime graph e documentazione comandi

## Review (2026-07-17)

M3 completata: il grafo RDF è ora anche world state. Costruito un runtime graph
separato dal content graph (`ontology/runtime.ttl`, convenzione "assenza di
tripla = stato di default"), un motore a transizioni pure su triple
(`tools/engine.py`: `move_to`, `open_portal`, `fight`, `talk_to`,
`_check_quest_completion`, `outcome`), query di lettura in `queries/runtime/`,
shape SHACL sullo stato di partita (`shacl/runtime-rules.ttl`, incluso il
pattern dei due `FILTER NOT EXISTS` separati già imparato in M2) e una CLI
a turni con autosave, resume e validazione configurabile (`tools/play.py`,
`config.toml`). Vittoria = prima quest completata; sconfitta = player morto;
exit code 3 dedicato alle violazioni runtime dopo una transizione (bug del
motore, distinto dalle violazioni di contenuto di `tools.validate`).

Suite a 61 test verdi (59 dal piano + un test di regressione in più dal
Task 3, sul seed letto solo a livello top, + un test dalla review finale
sul resume di un salvataggio non conforme). Dettagli architetturali, il ciclo
read→transizione→validazione→serializzazione e cosa la simulazione scioglie
dei limiti dichiarati in M2 (cicli lock-key indiretti, completabilità reale
delle quest) sono in `docs/notes/07-runtime-graph.md`.

Verifica finale: `.venv/Scripts/python -m pytest` → 61 passed;
`.venv/Scripts/python -m tools.validate` → exit 0, dataset conforme.

Prossimo passo naturale: valutare la Fase successiva di `obiettivo.md`
(generazione procedurale) solo dopo aver consolidato M3 con più run giocate
a mano, secondo il principio di sviluppo incrementale del progetto.

## Backlog per M4 (dalla review finale M3)

Chiuso: il backlog di rigore emerso dalla review finale di M3 è stato risolto
(shape di unicità di `sr:isStartRoom` con casi rotto "zero" e "due";
`talk_to` che chiama `_check_quest_completion`; guard sui tipi non-tabella in
`config.py`). Spec e piano: `docs/superpowers/specs/2026-07-17-backlog-m4-vincoli-design.md`,
`docs/superpowers/plans/2026-07-17-backlog-m4-vincoli.md`.
