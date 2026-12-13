"""Protein sequence validation and physicochemical estimates with Biopython."""

from __future__ import annotations

from collections import Counter
from typing import Any

from Bio.SeqUtils.ProtParam import ProteinAnalysis

STANDARD_AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"
STANDARD_SET = frozenset(STANDARD_AMINO_ACIDS)
NONSTANDARD_OR_AMBIGUOUS_AMINO_ACIDS = frozenset("BJXZUO")


class ProteinValidationError(ValueError):
    """Raised when a protein sequence contains unsupported symbols."""


def validate_protein_sequence(sequence: str) -> str:
    """Normalize a protein string and permit standard or IUPAC ambiguous residues."""

    if not isinstance(sequence, str):
        raise ProteinValidationError("Protein sequence must be provided as text.")
    normalized = "".join(sequence.split()).upper()
    if not normalized:
        raise ProteinValidationError("Protein sequence is empty.")
    allowed = STANDARD_SET | NONSTANDARD_OR_AMBIGUOUS_AMINO_ACIDS
    invalid = sorted(set(normalized) - allowed)
    if invalid:
        raise ProteinValidationError(f"Invalid protein symbol(s): {', '.join(invalid)}.")
    return normalized


def analyze_protein_sequence(sequence: str) -> dict[str, Any]:
    """Calculate composition and ProtParam properties where residues permit it.

    Standard-residue percentages use the complete sequence length as their
    denominator. Ambiguous residues are counted separately. Biophysical
    estimates are omitted when ambiguous/non-standard residues prevent a valid
    ProtParam calculation.
    """

    normalized = validate_protein_sequence(sequence)
    counts = Counter(normalized)
    length = len(normalized)
    composition = {aa: counts.get(aa, 0) for aa in STANDARD_AMINO_ACIDS}
    nonstandard = {aa: counts[aa] for aa in sorted(NONSTANDARD_OR_AMBIGUOUS_AMINO_ACIDS) if counts.get(aa, 0)}
    percentages = {aa: composition[aa] * 100.0 / length for aa in STANDARD_AMINO_ACIDS}
    nonstandard_percentages = {aa: count * 100.0 / length for aa, count in nonstandard.items()}
    properties: dict[str, float | None] = {
        "molecular_weight_da": None,
        "theoretical_isoelectric_point": None,
        "gravy": None,
        "instability_index": None,
    }
    limitations: list[str] = []
    if nonstandard:
        limitations.append(
            "Non-standard or ambiguous residues (" + ", ".join(f"{aa}: {count}" for aa, count in nonstandard.items()) + ") "
            "are included in length and composition, but molecular weight, pI, GRAVY, and instability index are unavailable."
        )
    else:
        analysis = ProteinAnalysis(normalized)
        properties.update(
            molecular_weight_da=analysis.molecular_weight(),
            theoretical_isoelectric_point=analysis.isoelectric_point(),
            gravy=analysis.gravy(),
            instability_index=analysis.instability_index(),
        )
    return {
        "sequence_length": length,
        "amino_acid_counts": composition,
        "amino_acid_percentages": percentages,
        "nonstandard_residue_counts": nonstandard,
        "nonstandard_residue_percentages": nonstandard_percentages,
        "standard_residue_count": sum(composition.values()),
        **properties,
        "limitations": limitations,
    }
