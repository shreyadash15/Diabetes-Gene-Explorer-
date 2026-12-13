"""Helpers for fair, explicit comparisons across supported genes."""

from __future__ import annotations

from typing import Any

from src.utils.config import GENE_SYMBOLS

MIN_COMPARISON_GENES = 2
MAX_COMPARISON_GENES = 5


def validate_gene_selection(symbols: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Require two to five distinct genes from the configured human gene set."""

    normalized = tuple(str(symbol).strip().upper() for symbol in symbols)
    if len(set(normalized)) != len(normalized):
        raise ValueError("Select each gene only once.")
    if not MIN_COMPARISON_GENES <= len(normalized) <= MAX_COMPARISON_GENES:
        raise ValueError(f"Select between {MIN_COMPARISON_GENES} and {MAX_COMPARISON_GENES} genes.")
    unsupported = [symbol for symbol in normalized if symbol not in GENE_SYMBOLS]
    if unsupported:
        raise ValueError(f"Unsupported gene(s): {', '.join(unsupported)}.")
    return normalized


def validate_sequence_types(sequence_types: list[str | None] | tuple[str | None, ...]) -> str:
    """Ensure sequence-length comparisons use one selected sequence type."""

    available = {kind for kind in sequence_types if kind}
    if not available:
        raise ValueError("No sequence type is available for comparison.")
    if len(available) != 1:
        raise ValueError("DNA sequence lengths can only be compared when all genes use the same sequence type.")
    return next(iter(available))


def build_measurement_table(results: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Build one row per gene, preserving unavailable measurements as None."""

    symbols = validate_gene_selection(list(results))
    types = [results[symbol].get("sequence_type") for symbol in symbols]
    available_types = [kind for kind in types if kind]
    common_type = validate_sequence_types(available_types) if available_types else None
    rows = []
    for symbol in symbols:
        result = results[symbol]
        dna = result.get("dna") or {}
        protein = result.get("protein") or {}
        percentages = dna.get("nucleotide_percentages") or {}
        rows.append({
            "Gene": symbol,
            "Ensembl gene ID": result.get("ensembl_gene_id"),
            "Transcript": result.get("transcript_id"),
            "DNA sequence type": common_type,
            "DNA length (nt)": dna.get("sequence_length"),
            "GC (%)": dna.get("gc_percent"),
            "AT (%)": dna.get("at_percent"),
            "A (%)": percentages.get("A"),
            "T (%)": percentages.get("T"),
            "G (%)": percentages.get("G"),
            "C (%)": percentages.get("C"),
            "Protein accession": protein.get("accession"),
            "Protein entry type": protein.get("entry_type"),
            "Protein length (aa)": protein.get("sequence_length"),
            "Molecular weight (Da)": protein.get("molecular_weight_da"),
            "Theoretical pI": protein.get("theoretical_isoelectric_point"),
            "GRAVY": protein.get("gravy"),
            "Instability index": protein.get("instability_index"),
            "Function": result.get("function"),
            "Diabetes relationship": result.get("relationship"),
            "Ensembl gene record": result.get("gene_source"),
            "DNA source": result.get("dna_source"),
            "DNA retrieved at": result.get("dna_retrieved_at"),
            "Protein source": result.get("protein_source"),
            "Protein retrieved at": result.get("protein_retrieved_at"),
        })
    return rows


def build_evidence_table(results: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten relevant GWAS and Open Targets traits without scoring genes."""

    symbols = validate_gene_selection(list(results))
    rows: list[dict[str, Any]] = []
    for symbol in symbols:
        result = results[symbol]
        for item in result.get("gwas_associations", []):
            rows.append({
                "Gene": symbol, "Evidence source": "GWAS Catalog",
                "Trait": item.get("trait"), "Diabetes subtype": item.get("subtype"),
                "P-value": item.get("p_value"), "Odds ratio": item.get("odds_ratio"),
                "Beta": item.get("beta"), "Study": item.get("study_accession"),
                "Publication ID": item.get("pubmed_id"), "Retrieved at": result.get("gwas_retrieved_at"),
                "Source record": item.get("source_link"),
            })
        for item in result.get("opentarget_associations", []):
            rows.append({
                "Gene": symbol, "Evidence source": "Open Targets",
                "Trait": item.get("trait"), "Diabetes subtype": item.get("subtype"),
                "P-value": None, "Odds ratio": None, "Beta": None,
                "Study": None, "Publication ID": None,
                "Retrieved at": result.get("opentarget_retrieved_at"),
                "Source record": result.get("opentarget_source"),
                "Association score (source scale)": item.get("association_score"),
                "Supporting data sources": item.get("supporting_sources"),
            })
    return rows
