"""La validazione SHACL passa sul dataset authored e fallisce sui dati rotti."""
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Namespace
from rdflib.namespace import RDFS

from tools.common import DATASET, ONTOLOGY, SHAPES, load_graph

SR = Namespace("http://example.org/semantic-roguelike#")
EX = Namespace("http://example.org/id/")
SH = Namespace("http://www.w3.org/ns/shacl#")
INVALID = Path(__file__).resolve().parent / "invalid"


def run_validation(data_path: Path):
    """Valida ontologia+dati contro le shape. Ritorna (conforms, results_graph, results_text)."""
    data = load_graph(ONTOLOGY, data_path)
    shapes = load_graph(SHAPES)
    return validate(data, shacl_graph=shapes, advanced=True)


def test_authored_dataset_conforms():
    conforms, _, text = run_validation(DATASET)
    assert conforms, f"Il dataset authored deve essere conforme alle shape:\n{text}"


def test_authored_dataset_has_no_findings_at_any_severity():
    """Il mondo authored è pulito anche sui vincoli non bloccanti.

    È questo che rende i Warning una rete di sicurezza e non decorazione: se il
    dataset li violasse già in partenza, una regressione futura si perderebbe
    nel rumore.
    """
    _, results, text = run_validation(DATASET)
    assert not list(results.subjects(SH.resultSeverity, None)), \
        f"il dataset authored deve essere pulito a tutti i livelli:\n{text}"


# (file, focus node atteso, ("path", resultPath) per property shape
#  oppure ("shape", NodeShape) per vincoli SPARQL-based, severity attesa).
# La severity va asserita: se finisse nel posto sbagliato nelle shape (dentro il
# blank node sh:sparql, dove pySHACL la ignora), un Warning diventerebbe un
# Violation bloccante senza che nessun test se ne accorga.
BROKEN_CASES = [
    ("room-no-biome.ttl", EX.brokenRoom, ("path", SR.locatedInBiome), SH.Violation),
    ("room-danger-out-of-range.ttl", EX.brokenRoom, ("path", SR.dangerLevel), SH.Violation),
    ("monster-no-faction.ttl", EX.brokenMonster, ("path", SR.belongsToFaction), SH.Violation),
    ("boss-no-loot.ttl", EX.brokenBoss, ("path", SR.dropsItem), SH.Violation),
    ("portal-nowhere.ttl", EX.brokenPortal, ("path", SR.portalInRoom), SH.Violation),
    ("npc-nowhere.ttl", EX.brokenNPC, ("path", SR.npcInRoom), SH.Violation),
    ("dangerous-room-empty.ttl", EX.brokenRoom,
     ("shape", SR.DangerousRoomMustHaveContent), SH.Violation),
    ("portal-unobtainable-key.ttl", EX.brokenPortal,
     ("shape", SR.RequiredKeyMustExistInWorld), SH.Violation),
    ("orphan-key.ttl", EX.orphanKey, ("shape", SR.OrphanKeyShape), SH.Violation),
    ("unreachable-room.ttl", EX.lostRoom, ("shape", SR.UnreachableRoomShape), SH.Violation),
    ("lock-key-cycle.ttl", EX.cyclePortal, ("shape", SR.LockKeyCycleShape), SH.Violation),
    ("two-start-rooms.ttl", EX.startA, ("shape", SR.SingleStartRoomShape), SH.Violation),
    ("no-start-room.ttl", EX.roomA, ("shape", SR.StartRoomExistsShape), SH.Violation),
    ("quest-reward-gating-key.ttl", EX.badQuest,
     ("shape", SR.QuestRewardNotGatingKeyShape), SH.Violation),
    ("two-main-quests.ttl", EX.mainA, ("shape", SR.SingleMainQuestShape), SH.Violation),
    ("no-main-quest.ttl", EX.sideQuest, ("shape", SR.MainQuestExistsShape), SH.Violation),
    ("quest-tier-illegal-value.ttl", EX.weirdQuest, ("path", SR.questTier), SH.Violation),
    # Vincoli di qualità: non bloccanti. Il caso bilingue si asserisce per
    # resultPath perché sh:sourceShape di una property shape annidata è un
    # blank node, non il nome della NodeShape.
    ("missing-bilingual-annotations.ttl", EX.muteRoom, ("path", RDFS.label), SH.Info),
    ("danger-curve-inverted.ttl", EX.deepCalmRoom, ("shape", SR.DangerCurveShape), SH.Warning),
    ("monster-level-over-danger.ttl", EX.calmRoom,
     ("shape", SR.MonsterLevelFitsRoomShape), SH.Warning),
    ("rare-item-too-shallow.ttl", EX.godSword, ("shape", SR.RarityDepthShape), SH.Warning),
    ("biome-faction-mismatch.ttl", EX.wrongRoom,
     ("shape", SR.BiomeFactionCompatibilityShape), SH.Warning),
    ("secret-nowhere.ttl", EX.lostSecret, ("path", SR.secretInRoom), SH.Violation),
    ("secret-reveals-nothing.ttl", EX.emptySecret, ("path", SR.revealsItem), SH.Violation),
]


@pytest.mark.parametrize("fname,focus,expected,severity", BROKEN_CASES,
                         ids=[c[0] for c in BROKEN_CASES])
def test_broken_case_triggers_expected_shape(fname, focus, expected, severity):
    conforms, results, text = run_validation(INVALID / fname)
    assert not conforms, f"{fname} dovrebbe violare le shape"
    kind, value = expected
    prop = SH.resultPath if kind == "path" else SH.sourceShape
    matching = [r for r in results.subjects(SH.focusNode, focus)
                if (r, prop, value) in results]
    assert matching, f"attesa violazione {value} su {focus} in {fname}; report:\n{text}"
    assert any((r, SH.resultSeverity, severity) in results for r in matching), \
        f"attesa severity {severity} su {focus} in {fname}; report:\n{text}"
