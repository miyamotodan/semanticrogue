# Lessons

Pattern e correzioni ricevute dall'utente, da rileggere a inizio sessione.

## 2026-07-16 — Shell dell'utente: Git Bash, non PowerShell/cmd

L'utente lavora in Git Bash su Windows (prompt `(.venv)` + `bash:`): i comandi
suggeriti con backslash (`.venv\Scripts\python`) falliscono nella sua shell.

**Perché:** in bash il backslash è escape, non separatore di percorso.

**Come applicare:** suggerire sempre comandi con forward slash
(`.venv/Scripts/python`) o, con venv attivo, semplicemente `python`.

## 2026-12-05 — `sh:severity` va sulla NodeShape, non dentro `sh:sparql`

Dichiarato dentro il blank node di `sh:sparql`, pySHACL lo **ignora** e il
risultato esce come `sh:Violation`, cioè bloccante. Verificato A/B con due
shape identiche: severity sulla NodeShape → `Warning`; severity dentro
`sh:sparql` → `Violation`.

**Perché:** `sh:severity` è una proprietà della shape, non del vincolo SPARQL.

**Come applicare:** metterlo accanto a `sh:targetClass` nella NodeShape (o
nella property shape, per i vincoli core). E asserire la severity attesa nei
test: è un errore silenzioso, nessun test lo intercetta per caso.

## 2026-12-05 — `conforms` è `False` anche con soli Warning/Info

pySHACL mette `conforms=False` appena c'è un risultato, di qualunque severity.
Un exit code a livelli non può quindi basarsi su `conforms`.

**Come applicare:** calcolarlo filtrando il results graph su
`sh:resultSeverity` (vedi `count_by_severity` in `tools/validate.py`).

## 2026-12-05 — `sh:sourceShape` di una property shape annidata è un blank node

Nei test, una violazione prodotta da una `sh:property` non si può cercare per
`sh:sourceShape` col nome della NodeShape: quel valore è un nodo anonimo.

**Come applicare:** asserire per `sh:resultPath` (il predicato vincolato); solo
le shape SPARQL-based con URI proprio si cercano per `sh:sourceShape`.

## 2026-12-05 — `EXISTS` proiettato nella SELECT + `ORDER BY` rompe rdflib

`SELECT ?x (EXISTS{...} AS ?y) ... ORDER BY ?z` solleva
`Exception: What do I do with this CompValue?`. Il colpevole è la **proiezione**
di `EXISTS`: `BIND(EXISTS{...} AS ?y)` funziona, anche con `ORDER BY`.

**Come applicare:** se serve un flag booleano in una query ordinata, usare
`BIND`, oppure calcolarlo in Python con un test di appartenenza sul grafo.

## 2026-12-05 — Nessun reasoning RDFS nelle query SPARQL

`?m a sr:Monster` **non** matcha i boss: le istanze hanno solo `a sr:Boss` e
rdflib non inferisce `rdfs:subClassOf`. Nel dataset attuale significa 5 mostri
su 8. Le shape con `sh:targetClass` invece coprono le sottoclassi, perché
pySHACL risolve la gerarchia (l'ontologia è nel data graph).

**Come applicare:** nelle shape SPARQL **evitare i controlli di tipo**,
navigando per proprietà (`sr:hostsMonster`, `sr:dropsItem`) e lasciando
l'ereditarietà a `sh:targetClass`. Nelle query di `queries/`, se il tipo serve
davvero, usare `?x a ?cls . ?cls rdfs:subClassOf* sr:Monster` (pattern già in
`queries/06-items-by-rarity.rq`).
