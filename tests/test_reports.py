"""PDF, CSV, and JSON report exporter checks."""

import csv
import io
import json
from io import BytesIO

from pypdf import PdfReader
from src.reports import build_comparative_report_pdf, build_gene_report_pdf, json_export, key_value_csv, rows_to_csv


def test_individual_gene_pdf_is_valid_pdf_and_includes_source_provenance():
    data = {
        "symbol": "GCK", "generated_at": "2026-12-12T09:00:00+00:00",
        "gene_record": {"symbol": "GCK", "full_name": "glucokinase", "gene_id": "2645", "organism": "Homo sapiens"},
        "ensembl_gene": {"gene_id": "ENSG00000106633", "chromosome": "7", "start": 44140000, "end": 44160000},
        "context": {"function": "Glucose sensing", "relationship": "MODY", "pathway": "Glucose metabolism", "evidence_note": "Review the source records", "limitation": "Educational only"},
        "dna_metadata": {"sequence_type": "CDS", "stable_id": "ENST1"},
        "dna_analysis": {"sequence_length": 9, "nucleotide_counts": {"A": 2, "T": 2, "G": 2, "C": 3}, "gc_percent": 55.5, "at_percent": 44.5, "ambiguous_nucleotide_count": 0, "limitations": [], "translation": {"amino_acid_count_excluding_stop": 2, "stop_codon_count": 1, "reading_frame": 1, "translation_table": 1}},
        "protein_metadata": {"accession": "P35557", "protein_name": "Glucokinase", "entry_type": "Swiss-Prot reviewed", "organism": "Homo sapiens"},
        "protein_analysis": {"sequence_length": 465, "molecular_weight_da": 52190.9, "theoretical_isoelectric_point": 6.2, "gravy": -0.1, "instability_index": 33.0, "limitations": []},
        "gwas_associations": [{"trait": "HbA1c measurement", "subtype": "Other diabetes-related traits", "p_value": 1e-8, "first_author": "Example", "pubmed_id": "123", "source_link": "https://example.org/gwas/1"}],
        "opentarget_associations": [], "clinvar_variants": [], "literature": [],
        "sources": {"NCBI Gene": {"url": "https://www.ncbi.nlm.nih.gov/gene/2645", "retrieved_at": "2026-12-12T09:00:00+00:00"}},
        "errors": {},
    }
    pdf = build_gene_report_pdf(data)
    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 1000
    document = PdfReader(BytesIO(pdf))
    extracted = "\n".join(page.extract_text() or "" for page in document.pages)
    assert "GCK - Individual Gene Report" in extracted
    assert "NCBI Gene ID" in extracted
    assert "GC content (%)" in extracted


def test_comparative_pdf_contains_measurement_and_evidence_tables():
    data = {
        "genes": ["GCK", "INS"], "sequence_type": "cds", "retrieved_at": "2026-12-12T09:00:00+00:00",
        "measurements": [
            {"Gene": "GCK", "DNA length (nt)": 1398, "GC (%)": 42.0, "AT (%)": 58.0, "Protein accession": "P35557", "Protein length (aa)": 465, "Molecular weight (Da)": 52190.9, "Theoretical pI": 6.2, "GRAVY": -0.1, "Function": "Glucose sensing", "Diabetes relationship": "MODY"},
            {"Gene": "INS", "DNA length (nt)": 333, "GC (%)": 48.0, "AT (%)": 52.0, "Protein accession": "P01308", "Protein length (aa)": 110, "Molecular weight (Da)": 11984, "Theoretical pI": 5.5, "GRAVY": -0.4, "Function": "Insulin production", "Diabetes relationship": "Monogenic diabetes"},
        ],
        "association_evidence": [{"Gene": "GCK", "Evidence source": "GWAS Catalog", "Trait": "HbA1c", "Diabetes subtype": "Other diabetes-related traits", "P-value": 1e-8, "Source record": "https://example.org/gwas/1"}],
        "source_provenance": {}, "errors": {},
    }
    pdf = build_comparative_report_pdf(data)
    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 1000
    document = PdfReader(BytesIO(pdf))
    extracted = "\n".join(page.extract_text() or "" for page in document.pages)
    assert "Comparative Gene Report" in extracted
    assert "Comparative charts" in extracted
    assert "GCK" in extracted and "INS" in extracted


def test_csv_and_json_exports_are_structured_and_keep_missing_values():
    csv_text = rows_to_csv([{"Gene": "GCK", "P-value": 1e-8, "OR": None}])
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert rows == [{"Gene": "GCK", "P-value": "1e-08", "OR": ""}]
    summary = key_value_csv({"Gene": "GCK", "Missing": None})
    assert "Missing," in summary
    encoded = json_export({"gene": "GCK", "p_value": None})
    assert json.loads(encoded) == {"gene": "GCK", "p_value": None}
