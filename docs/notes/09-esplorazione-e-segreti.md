# Nota di studio 09 — Esplorazione, segreti e compatibilità tematica

Chiusura del blocco A (P2 bioma/fazione) + blocco B (CLI narrativa ed esplorazione).

## 1. La compatibilità come fatto del grafo

`sr:Biome` era una classe senza proprietà: un'etichetta. Il suo stesso
`rdfs:comment` prometteva di definire «creature compatibili», ma nulla nel grafo
lo esprimeva — una promessa non mantenuta.

`sr:allowsFaction` la mantiene, e il punto interessante è che **la stessa tripla
viene letta da due lati**:

- **lato diagnostico** — `sr:BiomeFactionCompatibilityShape` segnala un mostro
  collocato in un bioma che non ammette la sua fazione (`Warning`: il mondo
  resta giocabile, è la coerenza tematica che si rompe);
- **lato generativo** — `queries/07-monster-candidates.rq` risponde a «quali
  mostri potrei plausibilmente collocare in questa stanza?».

È il primo punto del progetto in cui una shape e una query guardano lo stesso
fatto in direzioni opposte, e questo è precisamente il meccanismo su cui si
regge la Fase 5 di `obiettivo.md`: *prima selezione da candidati, poi
composizione controllata*. Un generatore che pesca dalla query produce mondi che
la shape non segnala — il vincolo non è un cancello a posteriori, è la
definizione dello spazio delle soluzioni.

Da qui anche la scelta della severity. Un `Violation` renderebbe impossibile
generare un mondo imperfetto e poi migliorarlo iterativamente, che è esattamente
il modo in cui la generazione procedurale lavora. `Warning` è ciò che serve a
una **funzione di qualità**.

## 2. La provenienza come evento registrato

Questo blocco ha prodotto l'esempio più pulito, finora, del principio «ogni
vincolo di design diventa un vincolo eseguibile» — perché il principio ha
funzionato **contro** chi scriveva il codice.

Aggiungere i segreti significa che un oggetto può entrare in inventario per una
terza via. Ma `sr:ItemProvenanceShape` ne conosceva due, quindi un tesoro
raccolto esaminando rendeva il salvataggio **non conforme**: la CLI usciva con
exit 3 («bug del motore») su un'azione del tutto legittima. Non un bug della
shape: la shape faceva il suo lavoro su un'affermazione diventata incompleta.

La forma della terza alternativa dice la cosa importante:

```sparql
FILTER NOT EXISTS { ?m sr:dropsItem ?value . ?m sr:isAlive false . }
FILTER NOT EXISTS { ?q sr:questReward ?value ; sr:questStatus "completed" . }
FILTER NOT EXISTS { ?s sr:revealsItem ?value ; sr:discovered true . }
```

Ogni alternativa richiede **due** cose: la relazione nel content graph
(`dropsItem`, `questReward`, `revealsItem`) *e* l'evento che la giustifica nello
state graph (`isAlive false`, `questStatus "completed"`, `discovered true`). Non
basta che il mondo preveda che quell'oggetto sia ottenibile: deve essere
accaduto qualcosa che lo ha reso ottenuto. La provenienza non è una relazione, è
una **storia verificabile**.

Lo stesso problema in forma più mite su `sr:OrphanKeyShape`: una chiave nascosta
in un segreto sarebbe stata dichiarata orfana. Qui l'estensione è stata
verificata in entrambe le direzioni — la chiave segreta diventa conforme **e**
`tests/invalid/orphan-key.ttl` resta rotto. Allargare un vincolo senza
ricontrollare il suo caso rotto rischia di renderlo vacuo.

## 3. Content, Runtime, presentazione

I segreti hanno costretto a distinguere tre piani che fino a M3 erano due:

| Piano | Cosa contiene | Dove vive |
|---|---|---|
| Content | il segreto esiste, è in quella stanza, nasconde quel tesoro | `dataset.ttl` |
| Runtime | il giocatore l'ha trovato | `sr:discovered` nel save |
| Presentazione | come lo si racconta | `sr:flavorText`, letto solo dalla CLI |

Il terzo piano è una novità. `sr:flavorText` **è** contenuto — sta nel dataset,
è bilingue, è validato — ma non ha alcun effetto sulle meccaniche: nessuna shape
lo vincola, nessuna query del motore lo legge. Serve a distinguerlo da
`rdfs:comment`, che documenta il modello a chi legge l'ontologia. Il fallback
dall'uno all'altro ha permesso di non riscrivere 37 risorse su 41: i commenti
erano già diegetici, solo quattro parlavano di *run* e *progressione*.

La scoperta segue il pattern di `sr:visited`: si scrive una volta, l'assenza
della tripla è il default. E poiché scrive nel grafo, `esamina` è un'azione
*libera* che diventa **transizione** solo quando trova qualcosa — allora passa
dalla validazione e dal salvataggio come ogni altra mossa.

## 4. Una nota sulla CLI

Il problema segnalato («non si capisce se viene acquisito un oggetto») è stato
risolto con un **diff dello state graph** intorno a ogni transizione, invece di
far restituire i guadagni ai metodi dell'Engine. Non è solo impatto minore: il
diff intercetta anche i guadagni *indiretti*. La ricompensa di una quest che si
completa parlando con un NPC in una stanza già ripulita — comportamento reale,
coperto da un test dell'Engine — era prima completamente silenziosa, e nessuna
firma arricchita l'avrebbe propagata senza lavoro aggiuntivo.

## Limiti noti

- **I segreti sono una terza fonte di oggetti fuori dai vincoli di
  rarità/profondità.** `RarityDepthShape` guarda `dropsItem` e `questReward`, non
  `revealsItem`: un tesoro rarissimo al primo piano non verrebbe segnalato. Nel
  dataset attuale i tesori hanno rarità 2 e 4, quindi il caso non si presenta.
- **`sr:LockKeyCycleShape` non considera i segreti**: la sua logica è posizionale
  (la fonte della chiave deve stare fuori dalla stanza bloccata) e un ramo per i
  segreti sarebbe over-engineering finché nessun segreto rivela una chiave di
  portale. Da rivedere se quel caso diventerà reale.
- **La compatibilità è per fazione, non per singolo mostro.** Basta per la
  selezione dei candidati, ma non esprime «questo mostro vive solo in acqua».
  Un `sr:thematicTag` più fine è il passo successivo naturale, se servirà.
