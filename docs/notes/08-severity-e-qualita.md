# Nota di studio 08 — Severity SHACL e vincoli di qualità

Chiusura del blocco F2+F1+P1 (piano: `/home/utente/.claude/plans/nifty-skipping-flamingo.md`).

## Il problema: un solo livello di gravità non basta

Fino a M3 ogni shape del progetto era implicitamente `sh:Violation`, quindi
ogni vincolo era bloccante. Questo va bene per i vincoli strutturali ("una
stanza senza bioma non è interpretabile dal motore") ma impedisce di esprimere
una classe di affermazioni diversa: "questo mondo *funziona* ma è sbilanciato".

La distinzione conta soprattutto in prospettiva Fase 5: un generatore
procedurale non ha bisogno di un pass/fail, ha bisogno di una **funzione di
qualità**. "Questo mondo è valido" è una risposta troppo povera per guidare
una generazione; "questo mondo è valido ma ha la curva di difficoltà invertita
in tre punti" è utilizzabile.

## I tre livelli, e il criterio per assegnarli

SHACL definisce `sh:Violation`, `sh:Warning`, `sh:Info`. Il criterio adottato:

| Livello | Domanda a cui risponde | Chi lo legge |
|---|---|---|
| `Violation` | il mondo è giocabile? | la pipeline: blocca |
| `Warning` | il mondo è bilanciato? | chi fa authoring, e in futuro il generatore |
| `Info` | il mondo segue le convenzioni? | chi scrive il dataset |

Il vincolo bilingue è `Info` e non `Violation` per una ragione precisa: la
convenzione vale per il *contenuto* del gioco, non per i micro-mondi di
`tests/invalid/`, che sono scheletri deliberatamente minimi. Renderla bloccante
avrebbe richiesto di annotare quattordici file di test in due lingue, puro
rumore. Così invece la regola di `CLAUDE.md` — la più sistematicamente
applicata del progetto, e fino a oggi l'unica non eseguibile — diventa
verificabile sul dataset reale senza intralciare i test.

## Perché `conforms` non basta

Scoperta sperimentale che ha determinato il disegno di `tools/validate.py`:

```python
conforms, results, text = validate(data, shacl_graph=shapes, advanced=True)
# conforms == False anche se l'unico risultato è un sh:Info
```

pySHACL mette `conforms=False` appena esiste un risultato, di qualunque
severity. Un exit code a livelli non può quindi derivare da `conforms`: va
calcolato contando i risultati per `sh:resultSeverity` nel results graph.

```python
for result in set(results.subjects(SH.resultSeverity, None)):
    name = str(results.value(result, SH.resultSeverity)).rsplit("#", 1)[-1]
```

Da qui `--min-severity`, che per default blocca solo su `Violation`. La
conseguenza voluta: `python -m tools.validate` esce 0 su un mondo con Warning,
e li stampa comunque.

## La trappola: dove va `sh:severity`

Il bug più insidioso incontrato, perché **silenzioso**:

```turtle
# SBAGLIATO: pySHACL ignora la severity, il risultato esce Violation
sr:X a sh:NodeShape ; sh:targetClass sr:Room ;
  sh:sparql [ sh:severity sh:Warning ; sh:select "..." ] .

# CORRETTO: severity sulla NodeShape
sr:X a sh:NodeShape ; sh:targetClass sr:Room ; sh:severity sh:Warning ;
  sh:sparql [ sh:select "..." ] .
```

Nella forma sbagliata tutto "funziona": la shape valida, il report esce, il
caso rotto viene intercettato. Solo la severity è diversa — e un Warning
diventato Violation blocca la pipeline. Nessun test lo avrebbe notato.

Per questo `BROKEN_CASES` in `tests/test_validation.py` è passato da 3-tuple a
**4-tuple**, con la severity attesa come quarto campo asserito. Il vincolo è
eseguibile solo se anche la sua gravità lo è.

## Il problema delle sottoclassi

Secondo ostacolo tecnico, con una conseguenza di design. Nel dataset le istanze
di `sr:Boss` hanno **solo** `a sr:Boss`, non anche `a sr:Monster`; rdflib non
applica reasoning RDFS. Quindi:

```sparql
?m a sr:Monster .   # matcha 5 mostri su 8: i 3 boss restano fuori
```

Le shape con `sh:targetClass` invece coprono le sottoclassi, perché pySHACL
risolve `rdfs:subClassOf` (l'ontologia è nel data graph — è il motivo per cui
`load_world` unisce sempre ontologia e dataset).

Due vie per aggirarlo, e quella scelta:

1. `?x a ?cls . ?cls rdfs:subClassOf* sr:Monster` — esplicito, già usato in
   `queries/06-items-by-rarity.rq`.
2. **Non fare controlli di tipo affatto**: navigare per proprietà
   (`sr:hostsMonster`, `sr:dropsItem`) e lasciare l'ereditarietà a
   `sh:targetClass`.

Nelle quattro shape di qualità ho scelto la seconda, perché è più semplice *e*
più robusta. `sr:MonsterLevelFitsRoomShape` ne è l'esempio: il target è la
**stanza**, non il mostro, così la query naviga `sr:hostsMonster` e raggiunge i
boss senza nominarli. Il caso rotto `monster-level-over-danger.ttl` usa
deliberatamente un `sr:Boss` per inchiodare questa proprietà.

Nota collaterale: questo scegliere il target "dal lato giusto" ha anche un senso
semantico. Il focus node di una violazione dovrebbe essere la risorsa che
l'autore deve correggere — ed è la stanza che ha collocato male il mostro, non
il mostro che è troppo forte in assoluto.

## La vittoria come fatto del grafo

Il bug chiuso da F1: `outcome()` dichiarava `"victory"` alla prima quest
completata, e le tre quest del dataset erano indistinguibili. Completare la
quest più facile al piano 3 chiudeva la run come se fosse il finale al piano 4.

La correzione non è un `if` più preciso, è uno spostamento di responsabilità:
`sr:questTier "main"` nel content graph, più due shape (unicità ed esistenza,
riusando i pattern già collaudati di `sr:SingleStartRoomShape` e
`sr:StartRoomExistsShape`). Il motore ora *legge* quale sia il finale:

```python
main = self.world.value(predicate=SR.questTier, object=Literal("main"))
if main is not None and (main, SR.questStatus, Literal("completed")) in self.state:
    return "victory"
```

`questTier` sta nel content graph, `questStatus` nello state graph: la
separazione Content/Runtime resta visibile nel codice, e un mondo generato
potrà dichiarare il proprio finale senza che il motore cambi.

## Cosa resta aperto

- La soglia di `sr:RarityDepthShape` (`rarity >= 7` al piano 1) e quella della
  danger curve sono scelte sui dati attuali. Con mondi più grandi andranno
  ricalibrate, e il posto giusto per farlo sarà una configurazione, non le shape.
- I vincoli di qualità guardano il mondo *statico*. La completabilità reale
  (quest raggiungibili, chiavi ottenibili nell'ordine giusto) resta compito
  della simulazione, come già osservato nella nota 06.
- `sr:Biome` è ancora una classe senza proprietà: la compatibilità
  bioma/mostro, primo passo della Fase 5, non è ancora esprimibile.
