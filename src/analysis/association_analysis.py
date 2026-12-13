"""Normalize source records into transparent diabetes association evidence."""

from __future__ import annotations

import re
from typing import Any

SUBTYPE_TYPE1 = "Type 1 diabetes"
SUBTYPE_TYPE2 = "Type 2 diabetes"
SUBTYPE_GESTATIONAL = "Gestational diabetes"
SUBTYPE_MONOGENIC = "Monogenic diabetes / MODY"
SUBTYPE_OTHER = "Other diabetes-related traits"
SUBTYPE_NONE = "Not diabetes-related"

DIABETES_SUBTYPES = (SUBTYPE_TYPE1, SUBTYPE_TYPE2, SUBTYPE_GESTATIONAL, SUBTYPE_MONOGENIC, SUBTYPE_OTHER)


def classify_diabetes_subtype(trait: str | None) -> str:
    """Classify a database trait label without converting it to a risk estimate."""

    if not trait:
        return SUBTYPE_NONE
    value = re.sub(r"[\s_\-]+", " ", str(trait)).casefold()
    if re.search(r"\b(type (1|i)|t1d|juvenile diabetes|insulin dependent diabetes)\b", value):
        return SUBTYPE_TYPE1
    if re.search(r"\b(gestational|pregnancy induced diabetes)\b", value):
        return SUBTYPE_GESTATIONAL
    if re.search(r"\b(mody|monogenic diabetes|neonatal diabetes|maturity onset diabetes of the young)\b", value):
        return SUBTYPE_MONOGENIC
    if re.search(r"\b(type (2|ii)|t2d|non ?insulin dependent diabetes)\b", value):
        return SUBTYPE_TYPE2
    if re.search(r"\b(diabetes|diabetic|glucose|glycated hemoglobin|hba1c|glycaem|glycem|insulin resistance|fasting insulin)\b", value):
        return SUBTYPE_OTHER
    return SUBTYPE_NONE


def _first_present(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = record.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return "; ".join(str(item) for item in value) if value else None
    return str(value)


def diabetes_trait_text(record: dict[str, Any]) -> str:
    """Combine GWAS reported and ontology trait names for classification."""

    parts: list[str] = []
    for key in ("reported_trait", "disease_trait", "trait"):
        value = record.get(key)
        if isinstance(value, list):
            parts.extend(str(item) for item in value if item)
        elif value:
            parts.append(str(value))
    efo = record.get("efo_traits")
    if isinstance(efo, list):
        parts.extend(str(item["efo_trait"]) for item in efo if isinstance(item, dict) and item.get("efo_trait"))
    return "; ".join(dict.fromkeys(parts))


def normalize_gwas_associations(records: list[dict[str, Any]], *, studies: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Map GWAS Catalog v2 association rows to display-ready nullable fields."""

    studies = studies or {}
    normalized = []
    for item in records:
        if not isinstance(item, dict):
            continue
        trait = diabetes_trait_text(item)
        accession = _as_text(item.get("accession_id"))
        study = studies.get(accession or "", {})
        pubmed_id = _as_text(_first_present(item, "pubmed_id") or study.get("pubmed_id"))
        association_id = _as_text(item.get("association_id"))
        source_link = (item.get("_links") or {}).get("self", {}).get("href")
        if not source_link and association_id:
            source_link = f"https://www.ebi.ac.uk/gwas/rest/api/v2/associations/{association_id}"
        normalized.append({
            "trait": trait or "Trait unavailable",
            "subtype": classify_diabetes_subtype(trait),
            "p_value": _first_present(item, "p_value", "pvalue"),
            "odds_ratio": _first_present(item, "odds_ratio", "or_value", "oddsRatio"),
            "beta": _first_present(item, "beta", "beta_value"),
            "sample_size": _first_present(item, "sample_size", "initial_sample_size") or study.get("initial_sample_size"),
            "replication_sample_size": study.get("replication_sample_size"),
            "ancestry": _as_text(_first_present(item, "ancestry", "ancestral_group")) or _as_text(study.get("discovery_ancestry")),
            "first_author": _first_present(item, "first_author") or study.get("first_author"),
            "pubmed_id": pubmed_id,
            "study_accession": accession,
            "variant": _as_text(_first_present(item, "snp_effect_allele", "rs_id")),
            "mapped_genes": item.get("mapped_genes"),
            "source_link": source_link,
        })
    return normalized


def normalize_opentarget_associations(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize Open Targets target-disease association rows."""

    output = []
    for item in records:
        if not isinstance(item, dict):
            continue
        disease = item.get("disease") or {}
        name = disease.get("name")
        sources = item.get("datasourceScores") or []
        output.append({
            "trait": name or "Disease name unavailable",
            "subtype": classify_diabetes_subtype(name),
            "association_score": item.get("score"),
            "supporting_sources": ", ".join(str(src.get("id")) for src in sources if isinstance(src, dict) and src.get("id")) or None,
            "disease_id": disease.get("id"),
        })
    return output


def normalize_clinvar_variants(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize ClinVar variant records, retaining their variant-level scope."""

    output = []
    for item in records:
        if not isinstance(item, dict):
            continue
        conditions = item.get("conditions") or []
        condition_text = "; ".join(str(value) for value in conditions if value)
        output.append({
            "variant": item.get("title") or item.get("accession") or "Variant name unavailable",
            "conditions": condition_text or "Condition not specified in record",
            "subtype": classify_diabetes_subtype(condition_text),
            "clinical_significance": item.get("clinical_significance"),
            "review_status": item.get("review_status"),
            "molecular_consequences": _as_text(item.get("molecular_consequences")),
            "protein_change": item.get("protein_change"),
            "accession": item.get("accession"),
            "source_link": item.get("record_url"),
        })
    return output


def apply_subtype_filter(rows: list[dict[str, Any]], subtype: str) -> list[dict[str, Any]]:
    """Return selected subtype rows; All includes even non-diabetes records."""

    if subtype == "All":
        return list(rows)
    return [row for row in rows if row.get("subtype") == subtype]


def relevant_diabetes_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter out unrelated traits without assigning them a diabetes subtype."""

    return [row for row in rows if row.get("subtype") != SUBTYPE_NONE]
