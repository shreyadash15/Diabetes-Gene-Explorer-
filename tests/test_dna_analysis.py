"""Scientific checks for IUPAC-aware DNA sequence analysis."""

import pytest

from src.analysis.dna_analysis import (
    SequenceValidationError,
    analyze_dna_sequence,
    complement,
    reverse_complement,
    validate_dna_sequence,
)


def test_counts_gc_at_and_denominator_include_ambiguous_positions():
    result = analyze_dna_sequence("A T G C N", sequence_type="cdna")
    assert result["sequence_length"] == 5
    assert result["nucleotide_counts"] == {"A": 1, "T": 1, "G": 1, "C": 1}
    assert result["ambiguous_nucleotide_count"] == 1
    assert result["gc_percent"] == 40.0
    assert result["at_percent"] == 40.0
    assert result["nucleotide_percentages"]["Ambiguous"] == 20.0


def test_iupac_complement_and_reverse_complement():
    assert complement("ATGCRYN") == "TACGYRN"
    assert reverse_complement("ATGCRYN") == "NRYGCAT"


def test_sequence_validation_normalizes_case_and_whitespace():
    assert validate_dna_sequence(" acg\n t ") == "ACGT"
    with pytest.raises(SequenceValidationError, match="Invalid DNA symbol"):
        validate_dna_sequence("ATGX")
    with pytest.raises(SequenceValidationError, match="empty"):
        validate_dna_sequence(" \n ")


def test_only_cds_is_translated_and_incomplete_trailing_bases_are_omitted():
    cds = analyze_dna_sequence("ATGCCNTAAA", sequence_type="cds")
    assert cds["translation"]["peptide"] == "MP*"
    assert cds["translation"]["amino_acid_count_excluding_stop"] == 2
    assert cds["translation"]["stop_codon_count"] == 1
    assert cds["translation"]["incomplete_trailing_nucleotides"] == 1
    genomic = analyze_dna_sequence("ATGCCNTAAA", sequence_type="genomic")
    assert genomic["translation"] is None


def test_translation_table_is_explicit():
    standard = analyze_dna_sequence("ATGTGA", sequence_type="cds", translation_table=1)
    mitochondrial = analyze_dna_sequence("ATGTGA", sequence_type="cds", translation_table=2)
    assert standard["translation"]["peptide"] == "M*"
    assert mitochondrial["translation"]["peptide"] == "MW"


def test_invalid_translation_parameters_are_reported():
    with pytest.raises(ValueError, match="[Rr]eading frame"):
        analyze_dna_sequence("ATG", sequence_type="cds", reading_frame=3)
    with pytest.raises(ValueError, match="Sequence type"):
        analyze_dna_sequence("ATG", sequence_type="protein")
