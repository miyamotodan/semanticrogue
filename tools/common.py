"""Caricamento dei grafi del progetto: Model (ontologia), Content (dataset), Validation (shape)."""
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDFS

SR = Namespace("http://example.org/semantic-roguelike#")

ROOT = Path(__file__).resolve().parent.parent
ONTOLOGY = ROOT / "ontology" / "rogue.ttl"
DATASET = ROOT / "dataset" / "dataset.ttl"
SHAPES = ROOT / "shacl" / "rogue-rules.ttl"
RUNTIME_ONTOLOGY = ROOT / "ontology" / "runtime.ttl"
RUNTIME_SHAPES = ROOT / "shacl" / "runtime-rules.ttl"
SAVE_PATH = ROOT / "runtime" / "save.ttl"


def load_graph(*paths: Path) -> Graph:
    """Carica e fonde uno o più file Turtle in un unico grafo."""
    g = Graph()
    for path in paths:
        g.parse(path, format="turtle")
    return g


def load_world(data_path: Path = DATASET) -> Graph:
    """Grafo unito ontologia + dataset: la base per query e validazione."""
    return load_graph(ONTOLOGY, data_path)


def load_runtime_world(data_path: Path = DATASET) -> Graph:
    """Grafo di lavoro del simulatore: ontologia statica + ontologia runtime + dataset."""
    return load_graph(ONTOLOGY, RUNTIME_ONTOLOGY, data_path)


def local_name(node: URIRef) -> str:
    """Nome locale di una URI (dopo # o /), usato come identificatore leggibile."""
    return str(node).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def label_it(graph: Graph, node: URIRef) -> str:
    """Label italiana di una risorsa; fallback sul nome locale."""
    for lbl in graph.objects(node, RDFS.label):
        if getattr(lbl, "language", None) == "it":
            return str(lbl)
    return local_name(node)


def prose_it(graph: Graph, node: URIRef) -> str:
    """Prosa di gioco italiana di una risorsa: sr:flavorText, con fallback su rdfs:comment.

    Separa la narrazione (flavorText, per chi gioca) dalla documentazione del
    modello (rdfs:comment, per chi legge l'ontologia): dove il flavorText manca
    il commento è comunque diegetico nella quasi totalità del dataset.
    Stringa vuota se la risorsa non ha né l'una né l'altro.
    """
    for predicate in (SR.flavorText, RDFS.comment):
        for value in graph.objects(node, predicate):
            if getattr(value, "language", None) == "it":
                return str(value)
    return ""
