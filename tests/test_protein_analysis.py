"""Protein validation and Biopython ProtParam calculations."""

import pytest

from src.analysis.protein_analysis import (
    ProteinValidationError,
    analyze_protein_sequence,
    validate_protein_sequence,
)


def test_protein_length_composition_and_properties_for_known_sequence():
    result = analyze_protein_sequence("ACDEFGHIK")
    assert result["sequence_length"] == 9
    assert result["standard_residue_count"] == 9
    assert result["amino_acid_counts"]["A"] == 1
    assert result["amino_acid_percentages"]["A"] == pytest.approx(100 / 9)
    assert result["molecular_weight_da"] == pytest.approx(1019.1318)
    assert result["theoretical_isoelectric_point"] == pytest.approx(5.32197, abs=0.01)
    assert result["gravy"] == pytest.approx(-0.3222222)
    assert result["instability_index"] == pytest.approx(118.5)


def test_nonstandard_residues_are_counted_and_limit_biophysical_estimates():
    result = analyze_protein_sequence("ACDXZ")
    assert result["sequence_length"] == 5
    assert result["nonstandard_residue_counts"] == {"X": 1, "Z": 1}
    assert result["amino_acid_percentages"]["A"] == 20.0
    assert result["nonstandard_residue_percentages"]["X"] == 20.0
    assert result["molecular_weight_da"] is None
    assert result["gravy"] is None
    assert result["limitations"]


def test_protein_sequence_validation():
    assert validate_protein_sequence(" acd\nEF ") == "ACDEF"
    with pytest.raises(ProteinValidationError, match="Invalid protein symbol"):
        validate_protein_sequence("ACD*")
    with pytest.raises(ProteinValidationError, match="empty"):
        validate_protein_sequence("\n ")
