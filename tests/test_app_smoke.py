"""Smoke checks for page integration without making live database requests."""

import pytest
from streamlit.testing.v1 import AppTest
from pathlib import Path


@pytest.mark.parametrize(
    "page",
    [
        "Home / Dashboard",
        "Gene Explorer",
        "DNA Sequence Analysis",
        "Protein Analysis",
        "Diabetes Associations",
        "Gene Comparison",
        "Reports",
        "About the Project",
    ],
)
def test_app_page_loads_without_exception(page):
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()
    app.radio[0].set_value(page).run()
    assert not app.exception, [exception.message for exception in app.exception]


def test_streamlit_cloud_entrypoint_loads_complete_app():
    entrypoint = Path(__file__).resolve().parents[1] / "src" / "main.py"
    app = AppTest.from_file(entrypoint, default_timeout=20).run()
    assert not app.exception, [exception.message for exception in app.exception]
    assert "Reports" in app.radio[0].options
    app.radio[0].set_value("Reports").run()
    assert not app.exception, [exception.message for exception in app.exception]
    assert [title.value for title in app.title] == ["Scientific Reports"]


def test_comparison_to_downloadable_report_workflow():
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()
    app.session_state["gene_comparison"] = {
        "genes": ["GCK", "INS"],
        "sequence_type": "cds",
        "retrieved_at": "2026-12-12T10:00:00Z",
        "results": {
            "GCK": {"sequence_type": "cds", "dna": {"sequence_length": 1398, "gc_percent": 42, "at_percent": 58, "nucleotide_percentages": {"A": 25, "T": 33, "G": 21, "C": 21}}, "protein": {"accession": "P35557", "entry_type": "Reviewed", "sequence_length": 465, "molecular_weight_da": 52190, "theoretical_isoelectric_point": 6.2, "gravy": -0.1, "instability_index": 33}, "function": "Glucose sensing", "relationship": "MODY", "errors": {}},
            "INS": {"sequence_type": "cds", "dna": {"sequence_length": 333, "gc_percent": 48, "at_percent": 52, "nucleotide_percentages": {"A": 25, "T": 27, "G": 24, "C": 24}}, "protein": {"accession": "P01308", "entry_type": "Reviewed", "sequence_length": 110, "molecular_weight_da": 11984, "theoretical_isoelectric_point": 5.5, "gravy": -0.4, "instability_index": 38}, "function": "Insulin production", "relationship": "Monogenic diabetes", "errors": {}},
        },
    }
    app.radio[0].set_value("Reports").run()
    app.radio[0].set_value("Comparative genes").run()
    app.button[0].click().run()
    assert not app.exception, [exception.message for exception in app.exception]
    assert {button.label for button in app.get("download_button")} >= {
        "Download comparative PDF report",
        "Download comparison metrics CSV",
        "Download comparative JSON",
    }
