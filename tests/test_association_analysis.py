"""Tests for subtype classification and source-specific evidence normalization."""

from src.analysis.association_analysis import (
    SUBTYPE_GESTATIONAL,
    SUBTYPE_MONOGENIC,
    SUBTYPE_NONE,
    SUBTYPE_OTHER,
    SUBTYPE_TYPE1,
    SUBTYPE_TYPE2,
    apply_subtype_filter,
    classify_diabetes_subtype,
    normalize_clinvar_variants,
    normalize_gwas_associations,
    normalize_opentarget_associations,
)


def test_diabetes_subtype_classifier_keeps_subtypes_distinct():
    assert classify_diabetes_subtype("Type 1 diabetes mellitus") == SUBTYPE_TYPE1
    assert classify_diabetes_subtype("type 2 diabetes") == SUBTYPE_TYPE2
    assert classify_diabetes_subtype("type II diabetes mellitus") == SUBTYPE_TYPE2
    assert classify_diabetes_subtype("gestational diabetes") == SUBTYPE_GESTATIONAL
    assert classify_diabetes_subtype("HNF1A-MODY") == SUBTYPE_MONOGENIC
    assert classify_diabetes_subtype("HbA1c measurement") == SUBTYPE_OTHER
    assert classify_diabetes_subtype("breast cancer") == SUBTYPE_NONE
    assert classify_diabetes_subtype(None) == SUBTYPE_NONE


def test_gwas_normalization_preserves_missing_statistics_and_study_metadata():
    source = {
        "association_id": 22, "reported_trait": ["Glycated hemoglobin levels"],
        "efo_traits": [{"efo_trait": "HbA1c measurement"}], "p_value": 1e-22,
        "beta": "0.0133 unit increase", "accession_id": "GCST1", "pubmed_id": "123",
        "mapped_genes": ["TCF7L2"], "_links": {"self": {"href": "https://catalog/association/22"}},
    }
    study = {"initial_sample_size": "10,000 participants", "discovery_ancestry": ["European"]}
    row = normalize_gwas_associations([source], studies={"GCST1": study})[0]
    assert row["subtype"] == SUBTYPE_OTHER
    assert row["p_value"] == 1e-22
    assert row["odds_ratio"] is None
    assert row["beta"] == "0.0133 unit increase"
    assert row["sample_size"] == "10,000 participants"
    assert row["ancestry"] == "European"
    assert row["pubmed_id"] == "123"


def test_open_targets_score_is_retained_without_reinterpreting_it():
    rows = normalize_opentarget_associations([{
        "disease": {"id": "MONDO_0005148", "name": "type 2 diabetes mellitus"},
        "score": 0.86, "datasourceScores": [{"id": "gwas_credible_sets", "score": 0.5}],
    }])
    assert rows[0]["subtype"] == SUBTYPE_TYPE2
    assert rows[0]["association_score"] == 0.86
    assert rows[0]["supporting_sources"] == "gwas_credible_sets"


def test_clinvar_rows_remain_variant_level_and_subtype_filterable():
    rows = normalize_clinvar_variants([{
        "title": "NM_000545.8(HNF1A):c.886G>A", "accession": "VCV1",
        "conditions": ["Maturity-onset diabetes of the young, type 3"],
        "clinical_significance": "Uncertain significance", "review_status": "criteria provided, single submitter",
        "record_url": "https://clinvar/VCV1",
    }])
    assert rows[0]["subtype"] == SUBTYPE_MONOGENIC
    assert rows[0]["clinical_significance"] == "Uncertain significance"
    assert apply_subtype_filter(rows, SUBTYPE_MONOGENIC) == rows
    assert apply_subtype_filter(rows, SUBTYPE_TYPE1) == []
    assert apply_subtype_filter(rows, "All") == rows

