"""Valida il dataset contro le shape SHACL.

Uso: python -m tools.validate [--data FILE.ttl] [--min-severity LIVELLO]
Exit code: 0 = nessun problema al livello richiesto, 1 = problemi al livello
richiesto o superiore, 2 = errore di parsing.

I tre livelli di sh:severity hanno ruoli distinti: Violation = il mondo è
ingiocabile, Warning = bilanciamento sospetto, Info = convenzioni di authoring.
Per default solo Violation fa fallire la validazione; Warning e Info sono
stampati e non bloccano.
"""
import argparse
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import Namespace

from tools.common import DATASET, ONTOLOGY, SHAPES, load_graph

SH = Namespace("http://www.w3.org/ns/shacl#")
SEVERITIES = ("Violation", "Warning", "Info")  # in ordine di gravità decrescente


def count_by_severity(results) -> dict[str, int]:
    """Conta i risultati del report per livello di severity."""
    counts = {name: 0 for name in SEVERITIES}
    for result in set(results.subjects(SH.resultSeverity, None)):
        name = str(results.value(result, SH.resultSeverity)).rsplit("#", 1)[-1]
        if name in counts:
            counts[name] += 1
    return counts


def blocking_count(counts: dict[str, int], min_severity: str) -> int:
    """Quanti risultati sono almeno gravi quanto la soglia richiesta."""
    threshold = SEVERITIES.index(min_severity.capitalize())
    return sum(counts[name] for name in SEVERITIES[:threshold + 1])


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida il mondo contro le shape SHACL.")
    parser.add_argument("--data", type=Path, default=DATASET,
                        help="file Turtle del dataset da validare (default: dataset/dataset.ttl)")
    parser.add_argument("--min-severity", choices=[s.lower() for s in SEVERITIES],
                        default="violation",
                        help="livello minimo che fa fallire la validazione (default: violation)")
    args = parser.parse_args()

    try:
        data = load_graph(ONTOLOGY, args.data)
        shapes = load_graph(SHAPES)
    except FileNotFoundError as e:
        print(f"File non trovato: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # errori di sintassi Turtle (BadSyntax) e simili
        print(f"Errore di parsing: {e}", file=sys.stderr)
        return 2

    # conforms non basta: pySHACL lo mette a False anche con soli Warning/Info,
    # quindi l'esito si calcola dai livelli dei singoli risultati.
    _, results, text = validate(data, shacl_graph=shapes, advanced=True)
    print(text)

    counts = count_by_severity(results)
    print("  ".join(f"{name}: {counts[name]}" for name in SEVERITIES))
    return 1 if blocking_count(counts, args.min_severity) else 0


if __name__ == "__main__":
    raise SystemExit(main())
