"""Tests for measurement equivalence and missing-value handling in comparisons."""

import pytest

from src.analysis.gene_comparison import (
    build_evidence_table,
    build_measurement_table,
    validate_gene_selection,
    validate_sequence_types,
)


def test_gene_selection_requires_two_to_five_supported_distinct_symbols():
    assert validate_gene_selection(["INS", "GCK"]) == ("INS", "GCK")
    with pytest.raises(ValueError, match="between 2 and 5"):
        validate_gene_selection(["INS"])
    with pytest.raises(ValueError, match="between 2 and 5"):
        validate_gene_selection(["INS", "GCK", "IRS1", "HNF1A", "HNF4A", "PPARG"])
    with pytest.raises(ValueError, match="only once"):
        validate_gene_selection(["INS", "ins"])
    with pytest.raises(ValueError, match="Unsupported"):
        validate_gene_selection(["INS", "NOT_A_GENE"])


def test_sequence_type_validation_prevents_unlike_dna_length_comparisons():
    assert validate_sequence_types(["cds", "cds"]) == "cds"
    with pytest.raises(ValueError, match="same sequence type"):
        validate_sequence_types(["genomic", "cds"])


def test_measurement_table_uses_equivalent_dna_type_and_marks_missing_data():
    data = {
        "GCK": {
            "sequence_type": "cds", "ensembl_gene_id": "ENSG1", "transcript_id": "ENST1",
            "dna": {"sequence_length": 1000, "gc_percent": 50.0, "at_percent": 50.0, "nucleotide_percentages": {"A": 25, "T": 25, "G": 25, "C": 25}},
            "protein": {"accession": "P1", "sequence_length": 465, "molecular_weight_da": 52000.0},
        },
        "INS": {"sequence_type": "cds", "dna": {}, "protein": {}},
    }
    rows = build_measurement_table(data)
    assert rows[0]["DNA sequence type"] == "cds"
    assert rows[0]["DNA length (nt)"] == 1000
    assert rows[1]["DNA length (nt)"] is None
    assert rows[1]["Protein accession"] is None


def test_measurement_table_rejects_mismatched_types():
    data = {"GCK": {"sequence_type": "cds"}, "INS": {"sequence_type": "genomic"}}
    with pytest.raises(ValueError, match="same sequence type"):
        build_measurement_table(data)


def test_evidence_table_keeps_source_rows_separate_and_missing_statistics_null():
    data = {
        "TCF7L2": {
            "gwas_associations": [{"trait": "HbA1c", "subtype": "Other diabetes-related traits", "p_value": 1e-8, "source_link": "https://gwas/1"}],
            "opentarget_associations": [{"trait": "type 2 diabetes", "subtype": "Type 2 diabetes", "association_score": 0.8, "supporting_sources": "gwas"}],
            "opentarget_source": "https://opentargets/TCF7L2",
        },
        "GCK": {},
    }
    rows = build_evidence_table(data)
    assert [row["Evidence source"] for row in rows] == ["GWAS Catalog", "Open Targets"]
    assert rows[0]["Odds ratio"] is None
    assert rows[1]["P-value"] is None
    assert rows[1]["Source record"] == "https://opentargets/TCF7L2"
