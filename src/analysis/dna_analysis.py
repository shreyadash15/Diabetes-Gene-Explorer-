"""DNA sequence validation and analysis using Biopython."""

from __future__ import annotations

from collections import Counter
from typing import Any

from Bio.Seq import Seq

DNA_IUPAC = frozenset("ACGTRYSWKMBDHVN")
CANONICAL_BASES = ("A", "T", "G", "C")


class SequenceValidationError(ValueError):
    """Raised when sequence content is not valid for its declared molecule."""


def _clean_sequence(sequence: str) -> str:
    if not isinstance(sequence, str):
        raise SequenceValidationError("Sequence must be provided as text.")
    return "".join(sequence.split()).upper()


def validate_dna_sequence(sequence: str) -> str:
    """Return normalized IUPAC DNA sequence or raise with invalid symbols."""

    normalized = _clean_sequence(sequence)
    if not normalized:
        raise SequenceValidationError("DNA sequence is empty.")
    invalid = sorted(set(normalized) - DNA_IUPAC)
    if invalid:
        raise SequenceValidationError(f"Invalid DNA symbol(s): {', '.join(invalid)}. Use IUPAC DNA nucleotide codes.")
    return normalized


def complement(sequence: str) -> str:
    """Return the IUPAC complement without reversing sequence orientation."""

    return str(Seq(validate_dna_sequence(sequence)).complement())


def reverse_complement(sequence: str) -> str:
    """Return the reverse complement, preserving IUPAC ambiguity codes."""

    return str(Seq(validate_dna_sequence(sequence)).reverse_complement())


def _translation(sequence: str, frame: int, table: int) -> dict[str, Any]:
    if frame not in (0, 1, 2):
        raise ValueError("Reading frame must be 0, 1, or 2 (displayed as frames 1, 2, or 3).")
    coding = sequence[frame:]
    trailing = len(coding) % 3
    complete_codons = coding[:-trailing] if trailing else coding
    peptide = str(Seq(complete_codons).translate(table=table, to_stop=False))
    return {
        "peptide": peptide,
        "amino_acid_count_excluding_stop": len(peptide) - peptide.count("*"),
        "stop_codon_count": peptide.count("*"),
        "reading_frame": frame + 1,
        "translation_table": table,
        "translated_nucleotides": len(complete_codons),
        "incomplete_trailing_nucleotides": trailing,
        "ambiguous_amino_acid_count": peptide.count("X"),
    }


def analyze_dna_sequence(
    sequence: str,
    *,
    sequence_type: str,
    reading_frame: int = 0,
    translation_table: int = 1,
) -> dict[str, Any]:
    """Calculate sequence composition and translate only sequences declared CDS.

    Percentages use the total sequence length as denominator; ambiguous symbols
    therefore contribute to the length denominator but not to A/T/G/C counts.
    Genomic and cDNA sequences are never translated by this function.
    """

    normalized = validate_dna_sequence(sequence)
    kind = sequence_type.strip().casefold()
    if kind not in {"genomic", "cdna", "cds"}:
        raise ValueError("Sequence type must be genomic, cdna, or cds.")
    length = len(normalized)
    counts = Counter(normalized)
    canonical = {base: counts.get(base, 0) for base in CANONICAL_BASES}
    ambiguous = length - sum(canonical.values())
    percentages = {base: canonical[base] * 100.0 / length for base in CANONICAL_BASES}
    percentages["Ambiguous"] = ambiguous * 100.0 / length
    result: dict[str, Any] = {
        "sequence_type": kind,
        "sequence_length": length,
        "nucleotide_counts": canonical,
        "all_symbol_counts": dict(sorted(counts.items())),
        "ambiguous_nucleotide_count": ambiguous,
        "gc_percent": (canonical["G"] + canonical["C"]) * 100.0 / length,
        "at_percent": (canonical["A"] + canonical["T"]) * 100.0 / length,
        "nucleotide_percentages": percentages,
        "complement": complement(normalized),
        "reverse_complement": reverse_complement(normalized),
        "translation": None,
        "limitations": [],
    }
    if ambiguous:
        result["limitations"].append("Ambiguous IUPAC symbols are included in sequence length but not counted as A, T, G, or C.")
    if kind == "cds":
        result["translation"] = _translation(normalized, reading_frame, translation_table)
        if result["translation"]["incomplete_trailing_nucleotides"]:
            result["limitations"].append("The incomplete trailing codon was omitted from translation.")
        if result["translation"]["ambiguous_amino_acid_count"]:
            result["limitations"].append("One or more ambiguous codons translated as X.")
    else:
        result["limitations"].append(f"Translation was not performed because this is {kind.upper()}, not CDS.")
    return result
