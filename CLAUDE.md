# REGOLE GENERALI (stategie da applicare sempre)

## Orchestrazione del lavoro

### 1. Modalità piano come default
- Entrare in modalità piano per QUALSIASI task non banale (3+ passi o decisioni architetturali)
- Se qualcosa va storto, FERMARSI e ripianificare immediatamente — non insistere
- Usare la modalità piano anche per i passi di verifica, non solo per la costruzione
- Scrivere specifiche dettagliate in anticipo per ridurre l'ambiguità

### 2. Strategia subagent
- Usare i subagent liberamente per mantenere pulita la finestra di contesto principale
- Delegare ricerca, esplorazione e analisi parallele ai subagent
- Per problemi complessi, usare più potenza di calcolo tramite subagent
- Un task per subagent per un'esecuzione mirata

### 3. Ciclo di auto-miglioramento
- Dopo QUALSIASI correzione dell'utente: aggiornare `tasks/lessons.md` con il pattern
- Scrivere regole per sé stessi che prevengano lo stesso errore
- Iterare senza pietà su queste lezioni finché il tasso di errore non cala
- Rivedere le lezioni all'inizio della sessione per il progetto rilevante

### 4. Verifica prima di dichiarare completato
- Non marcare mai un task come completato senza dimostrare che funziona
- Confrontare il comportamento tra main e le proprie modifiche quando rilevante
- Chiedersi: "Un senior engineer approverebbe questo?"
- Eseguire test, controllare log, dimostrare la correttezza

### 5. Pretendere eleganza (bilanciata)
- Per modifiche non banali: fermarsi e chiedersi "c'è un modo più elegante?"
- Se un fix sembra un hack: "Sapendo tutto quello che so ora, implementare la soluzione elegante"
- Saltare questo passaggio per fix semplici e ovvi — non sovra-ingegnerizzare
- Mettere in discussione il proprio lavoro prima di presentarlo

### 6. Bug fixing ragionato
- Quando si riceve un bug report: non risolverlo e basta. Chiedere assistenza per verificare se si è corenti con la progettazione generale e le intenzioni dell'utente.
- Indicare log, errori, test che falliscono — poi risolverli

## Gestione dei task

1. **Prima pianificare**: scrivere il piano in `tasks/todo.md` con elementi spuntabili
2. **Verificare il piano**: confrontarsi prima di iniziare l'implementazione
3. **Tracciare il progresso**: marcare gli elementi completati man mano
4. **Spiegare le modifiche**: riepilogo ad alto livello ad ogni passo
5. **Documentare i risultati**: aggiungere sezione di review a `tasks/todo.md`
6. **Catturare le lezioni**: aggiornare `tasks/lessons.md` dopo le correzioni

## Principi fondamentali

- **Semplicità prima di tutto**: ogni modifica il più semplice possibile. Impatto minimo sul codice.
- **Niente pigrizia**: trovare le cause radice. Niente fix temporanei. Standard da sviluppatore senior.
- **Impatto minimale**: le modifiche devono toccare solo il necessario. Evitare di introdurre bug.

# REGOLE SPECIFICHE DEL PROGETTO (regole e appunti sul progetto)

## Cos'è questo progetto

Un sistema basato su tecnologie del web semantico (RDF, OWL, SHACL, SPARQL, in prospettiva RML) per generare e gestire un gioco roguelike: il mondo (stanze, mostri, oggetti, fazioni, quest, portali) è modellato come knowledge graph, i vincoli di coerenza sono shape SHACL, e in futuro il grafo fungerà anche da world state interrogabile e aggiornabile durante la partita.

Il piano completo (fasi, milestone, cosa NON fare ancora) è in `obiettivo.md` — leggerlo prima di proporre estensioni. Principi chiave da rispettare:

- Separazione netta tra i moduli: **Model** (ontologia), **Content** (dataset), **Validation** (SHACL), **Runtime** (stato di partita, futuro). Non mescolare contenuto, stato e regole.
- Sviluppo incrementale: prima core semantico verificabile, poi simulazione, solo alla fine generazione procedurale.
- Poche classi ontologiche chiare, OWL leggero, niente reasoning pesante.
- Il criterio di successo della validazione è: "quando rompo il dataset, il sistema se ne accorge".

## Struttura

- `ontology/rogue.ttl` — ontologia OWL del contenuto: classi (`sr:Room`, `sr:Monster`/`sr:Boss`, `sr:Item` con sottoclassi `Weapon`/`Consumable`/`KeyItem`, `sr:Faction`, `sr:Quest`, `sr:NPC`, `sr:Portal`, `sr:Biome`, `sr:Secret`), object property (fra cui `sr:allowsFaction` sul bioma e `sr:secretInRoom`/`sr:revealsItem` sui segreti) e datatype property (fra cui `sr:questTier` e `sr:flavorText`).
- `ontology/runtime.ttl` — ontologia OWL dello stato di partita: `sr:Player`, `sr:currentRoom`, `sr:hasItem`, `sr:isAlive`, `sr:isOpen`, `sr:visited`, `sr:discovered`, `sr:questStatus`. Convenzione: assenza di tripla = stato di default.
- `dataset/dataset.ttl` — mondo authored a mano (istanze nel namespace `ex:`).
- `shacl/rogue-rules.ttl` — shape SHACL del contenuto, sia property shape classiche sia SPARQL-based (es. stanze con `dangerLevel >= 6` devono ospitare un mostro; chiavi orfane, stanze irraggiungibili, cicli lock-key, unicità della quest principale). In coda, i **vincoli di qualità** non bloccanti: `sh:Warning` per il bilanciamento e la coerenza (danger curve, rarità/profondità, livello del mostro vs pericolo della stanza, fazione del mostro vs bioma) e `sh:Info` per le convenzioni (annotazioni bilingui).
- `shacl/runtime-rules.ttl` — shape SHACL dello stato di partita (posizione univoca del player, valori ammessi di `questStatus`, portali aperti solo con chiave posseduta, provenienza lecita degli oggetti in inventario: tre fonti, bottino di un mostro sconfitto, ricompensa di una quest completata, tesoro di un segreto scoperto).
- `queries/*.rq` — query SPARQL di lettura, autonome (dichiarano i propri PREFIX).
- `queries/runtime/*.rq` — query usate dal motore (`tools/engine.py`) sul grafo di una partita in corso; non raccolte da `tools.query --all`.
- `tools/` — CLI Python: `common.py` (caricamento grafi, `load_runtime_world`), `validate.py`, `query.py`, `config.py` (lettura `config.toml`), `engine.py` (motore: stato iniziale, transizioni, validazione runtime), `play.py` (CLI del simulatore).
- `tests/` — pytest; `tests/invalid/` contiene un micro-mondo rotto per ogni shape di contenuto.
- `docs/notes/` — note di studio per fase; `obiettivo.md` — visione, roadmap in 6 fasi e 4 milestone.

## Comandi

Ambiente: `python -m venv .venv` poi `.venv/Scripts/python -m pip install -r requirements.txt`.

- Validare il mondo: `.venv/Scripts/python -m tools.validate` (exit 0 nessun problema al livello richiesto, 1 problemi al livello richiesto o superiore, 2 errore parsing; `--data FILE.ttl` per dataset alternativi; `--min-severity violation|warning|info` per la soglia di blocco, default `violation`: Warning e Info segnalano senza bloccare)
- Eseguire una query: `.venv/Scripts/python -m tools.query queries/01-rooms-overview.rq` (oppure `--all`)
- Giocare una run: `.venv/Scripts/python -m tools.play --new` (comandi: vai, apri, combatti, parla, esamina, valida, stato, mappa, aiuto, esci; config in `config.toml`; exit 3 = violazione runtime)
- Tutti i test: `.venv/Scripts/python -m pytest`
- Un solo test: `.venv/Scripts/python -m pytest tests/test_validation.py::test_authored_dataset_conforms -v`

La validazione unisce sempre ontologia + dataset nel data graph: senza le triple `rdfs:subClassOf`, `sh:targetClass` e `sh:class` non vedono le sottoclassi.

Attenzione (bug rdflib): nelle query SPARQL delle shape non usare `FILTER NOT EXISTS { { A } UNION { B } }` — rdflib lo valuta male e produce violazioni spurie; usare più `FILTER NOT EXISTS` separati (equivalenti per De Morgan).

Attenzione (bug rdflib): non proiettare `EXISTS` in una SELECT con `ORDER BY` (`SELECT ?x (EXISTS{...} AS ?y) ... ORDER BY ?z`) — solleva `What do I do with this CompValue?`. `BIND(EXISTS{...} AS ?y)` funziona.

Attenzione (pySHACL): `sh:severity` va dichiarato sulla NodeShape o sulla property shape. Dentro il blank node di `sh:sparql` viene **ignorato** e il risultato esce `sh:Violation`, cioè bloccante — errore silenzioso, da coprire con un test che asserisca la severity attesa.

Attenzione: nelle query SPARQL non c'è reasoning RDFS, quindi `?m a sr:Monster` non matcha i boss (hanno solo `a sr:Boss`). Nelle shape evitare i controlli di tipo e navigare per proprietà, lasciando l'ereditarietà delle sottoclassi a `sh:targetClass`, che pySHACL risolve.

**README.md è il manuale utente dei comandi CLI**: ogni volta che si aggiunge, rimuove o modifica un comando, un'opzione o una query in `queries/`, aggiornare anche README.md nella stessa modifica.

## Convenzioni

- **Namespace**: `sr:` = `http://example.org/semantic-roguelike#` per il vocabolario (ontologia e shape); `ex:` = `http://example.org/id/` per le istanze del dataset. Non definire istanze in `sr:` né termini di vocabolario in `ex:`.
- **Annotazioni bilingui obbligatorie**: ogni risorsa (classi, proprietà, shape, istanze) ha `rdfs:label` e `rdfs:comment` sia `@it` sia `@en`. Le shape SHACL hanno anche `sh:name`, `sh:description` e `sh:message` bilingui.
- **Narrazione separata dalla documentazione**: `rdfs:comment` descrive la risorsa a chi legge l'ontologia, `sr:flavorText` la racconta a chi gioca ed è ciò che la CLI stampa con `esamina` (con fallback su `rdfs:comment` quando manca). Non mettere prosa di gioco nei commenti né spiegazioni di design nel flavorText.
- Le shape SPARQL-based usano `sh:sparql` con `sh:select` e `$this`; i prefissi usati nelle query devono essere dichiarati nel file.
- Quando si aggiunge una classe o proprietà all'ontologia, valutare se serve una shape SHACL corrispondente: ogni vincolo di design del gioco dovrebbe diventare un vincolo eseguibile.
- Quando si estende il dataset, verificare che le nuove istanze soddisfino le shape esistenti (es. ogni `sr:Room` richiede esattamente un bioma, un `dangerLevel` 1–10 e un `floorIndex`; ogni `sr:Item` richiede una `rarity` 1–10).
