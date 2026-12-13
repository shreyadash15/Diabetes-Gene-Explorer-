"""Streamlit entry point for Diabetes Gene Explorer."""

from __future__ import annotations

import json
import streamlit as st
import plotly.express as px
import pandas as pd
import textwrap
from datetime import datetime, timezone

from src.database import (
    ClinVarService,
    EnsemblService,
    GWASCatalogService,
    NCBIGeneService,
    OpenTargetsService,
    UniProtService,
)
from src.database.common import DatabaseError, RetrievedRecord
from src.analysis.dna_analysis import SequenceValidationError, analyze_dna_sequence
from src.analysis.protein_analysis import ProteinValidationError, analyze_protein_sequence
from src.analysis.gene_comparison import build_evidence_table, build_measurement_table, validate_gene_selection
from src.reports import build_comparative_report_pdf, build_gene_report_pdf, json_export, key_value_csv, rows_to_csv
from src.analysis.association_analysis import (
    DIABETES_SUBTYPES,
    apply_subtype_filter,
    normalize_clinvar_variants,
    normalize_gwas_associations,
    normalize_opentarget_associations,
    relevant_diabetes_rows,
)
from src.utils.config import GENES, GENE_SYMBOLS, HUMAN_TAXON_ID, ORGANISM
from src.utils.association_context import get_diabetes_context, pubmed_diabetes_search_url, uniprot_gene_search_url


st.set_page_config(
    page_title="Diabetes Gene Explorer",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      :root { --navy: #10243a; --teal: #168b8c; --muted: #5d6b78; }
      .stApp { background: #f5f8fa; }
      .block-container { padding-top: 2rem; max-width: 1440px; }
      [data-testid="stSidebar"] { background: #10243a; }
      [data-testid="stSidebar"] * { color: #f4f8fb; }
      .hero { padding: 1.7rem 2rem; border-radius: 16px; color: white;
        background: linear-gradient(115deg, #10243a 0%, #164e64 70%, #168b8c 100%); }
      .hero p { color: #e2f1f3; max-width: 850px; font-size: 1.05rem; }
      .eyebrow { text-transform: uppercase; letter-spacing: .12em; font-size: .75rem;
        font-weight: 700; color: #9fe0d8; }
      .section-note { color: #5d6b78; }
    </style>
    """,
    unsafe_allow_html=True,
)

PAGES = (
    "Home / Dashboard",
    "Gene Explorer",
    "DNA Sequence Analysis",
    "Protein Analysis",
    "Diabetes Associations",
    "Gene Comparison",
    "Reports",
    "About the Project",
)

with st.sidebar:
    st.markdown("## 🧬 DGE")
    st.caption("Diabetes Gene Explorer")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption(f"Reference organism · {ORGANISM}")
    st.caption("Research and education only")


def render_home() -> None:
    """Render the project dashboard and current foundation status."""

    st.markdown(
        """
        <section class="hero">
          <div class="eyebrow">Genomics · Evidence · Learning</div>
          <h1>Diabetes Gene Explorer</h1>
          <p>Explore selected human genes involved in glucose regulation and
          diabetes research through live public database records, transparent
          sequence analysis, association evidence, comparisons, and reports.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    c1, c2, c3 = st.columns(3)
    c1.metric("Supported genes", len(GENES))
    c2.metric("Reference organism", ORGANISM)
    c3.metric("NCBI taxonomy ID", HUMAN_TAXON_ID)

    st.subheader("Explore the platform")
    st.markdown(
        "Search a curated set of genes, review live sequence properties and "
        "database records, examine published association evidence, compare "
        "measurements, and export source-attributed reports. All project phases "
        "are implemented; data retrieval depends on the availability of public services."
    )
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("#### Gene set")
        st.write(" · ".join(GENE_SYMBOLS))
        st.markdown("#### Available analysis")
        st.write("Live gene records · DNA and protein analyses · association evidence · comparisons · reports")
    with col_b:
        st.markdown("#### Database connectivity")
        st.info("Six public database services are available on demand from Gene Explorer. Records are retrieved only when requested, and individual service failures are shown with an explanation.")

    st.warning(
        "Educational and research use only. Gene-level associations do not diagnose diabetes or determine an individual's disease risk."
    )


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_record(source: str, symbol: str) -> RetrievedRecord:
    """Cache successful source records for an hour to avoid repeat requests."""

    service = {
        "NCBI Gene": NCBIGeneService,
        "Ensembl": EnsemblService,
        "UniProtKB": UniProtService,
        "GWAS Catalog": GWASCatalogService,
        "Open Targets": OpenTargetsService,
        "ClinVar": ClinVarService,
    }[source]()
    if source == "NCBI Gene":
        return service.get_gene(symbol)
    if source == "Ensembl":
        return service.get_gene_by_symbol(symbol)
    if source == "UniProtKB":
        return service.get_protein(symbol)
    if source == "GWAS Catalog":
        return service.get_gene_associations(symbol)
    if source == "Open Targets":
        return service.get_gene_associations(symbol)
    return service.get_gene_variants(symbol)


def render_gene_explorer() -> None:
    st.title("Gene Explorer")
    st.write("Retrieve a live record from one public database. Each result includes its source URL and retrieval time.")
    left, right = st.columns([1, 1])
    with left:
        symbol = st.selectbox("Supported gene", GENE_SYMBOLS, key="gene_explorer_symbol")
    with right:
        source = st.selectbox("Database", ("NCBI Gene", "Ensembl", "UniProtKB", "GWAS Catalog", "Open Targets", "ClinVar"))
    if st.button("Retrieve database record", type="primary"):
        try:
            with st.spinner(f"Retrieving {symbol} from {source}…"):
                record = retrieve_record(source, symbol)
            st.session_state["last_database_record"] = record
        except (DatabaseError, ValueError) as exc:
            st.error(str(exc))
            return
    record = st.session_state.get("last_database_record")
    if not record:
        st.info("Choose a gene and source, then retrieve a record. Database results are not fabricated or substituted when unavailable.")
        return
    if record.source != source or record.data.get("symbol", record.data.get("gene_symbol", symbol)) != symbol:
        st.caption("The displayed record is the most recently retrieved result. Retrieve again to load the current selection.")
    st.caption(f"Source: [{record.source}]({record.source_url}) · Retrieved: {record.retrieved_at}")
    data = record.data
    display_source = record.source
    if display_source == "NCBI Gene":
        a, b, c = st.columns(3)
        a.metric("Official symbol", data.get("symbol", "Unavailable"))
        b.metric("NCBI Gene ID", data.get("gene_id", "Unavailable"))
        c.metric("Organism", data.get("organism", "Unavailable"))
        st.markdown(f"**Full name:** {data.get('full_name') or 'Unavailable in record'}")
        st.markdown(f"**Description:** {data.get('description') or 'Unavailable in record'}")
    elif display_source == "Ensembl":
        a, b, c = st.columns(3)
        a.metric("Ensembl Gene ID", data.get("gene_id", "Unavailable"))
        b.metric("Chromosome", data.get("chromosome", "Unavailable"))
        c.metric("Strand", data.get("strand", "Unavailable"))
        st.write(f"Coordinates: {data.get('start', 'Unavailable')}–{data.get('end', 'Unavailable')}")
        st.write(f"Transcripts returned: {len(data.get('transcripts', []))}")
    elif display_source == "UniProtKB":
        a, b, c = st.columns(3)
        a.metric("UniProt accession", data.get("accession", "Unavailable"))
        b.metric("Protein length", data.get("length", "Unavailable"))
        c.metric("Entry status", data.get("entry_type", "Unavailable"))
        st.markdown(f"**Protein:** {data.get('protein_name') or 'Unavailable in record'}")
    else:
        rows_key = "associations" if display_source in {"GWAS Catalog", "Open Targets"} else "variants"
        st.metric("Records returned", len(data.get(rows_key, [])))
        st.caption("Association and variant records remain source-level evidence; they do not establish causation or individual risk.")
    with st.expander("Retrieved record data"):
        st.json(data)


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_ensembl_gene(symbol: str) -> RetrievedRecord:
    return EnsemblService().get_gene_by_symbol(symbol)


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_ensembl_sequence(stable_id: str, sequence_type: str) -> RetrievedRecord:
    return EnsemblService().get_sequence(stable_id, sequence_type)


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_gwas_study(accession_id: str) -> RetrievedRecord:
    return GWASCatalogService().get_study(accession_id)


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_gwas_page(symbol: str, page: int) -> RetrievedRecord:
    return GWASCatalogService().get_gene_associations(symbol, size=100, page=page)


@st.cache_data(ttl=3600, show_spinner=False)
def retrieve_gene_diabetes_literature(symbol: str) -> RetrievedRecord:
    return NCBIGeneService().search_diabetes_literature(symbol, retmax=5)


def _sequence_symbol(record: RetrievedRecord, symbol: str) -> str:
    """Format a source-attributed FASTA header for local download."""

    data = record.data
    return f">{symbol}|{data.get('sequence_type', 'protein')}|{data.get('stable_id', data.get('accession', 'unknown'))}\n{textwrap.fill(data['sequence'], 70)}\n"


def render_dna_analysis() -> None:
    st.title("DNA Sequence Analysis")
    st.write("Retrieve genomic DNA, cDNA, or a coding sequence from Ensembl and inspect its composition. CDS is selected by default.")
    symbol = st.selectbox("Supported gene", GENE_SYMBOLS, key="dna_gene_symbol")
    seq_label = st.selectbox("Sequence type", ("CDS", "cDNA", "Genomic DNA"), help="CDS and cDNA use the selected Ensembl transcript. Genomic DNA uses the gene stable ID.")
    kind = {"CDS": "cds", "cDNA": "cdna", "Genomic DNA": "genomic"}[seq_label]

    reading_frame = 0
    translation_table = 1
    if kind == "cds":
        with st.expander("Translation settings (CDS only)"):
            reading_frame = st.selectbox("Reading frame", (0, 1, 2), format_func=lambda frame: f"Frame {frame + 1}", help="Frame 1 is the default CDS frame; frames 2 and 3 are offsets of one or two nucleotides.")
            table_options = {"Standard genetic code (table 1)": 1, "Vertebrate mitochondrial code (table 2)": 2, "Bacterial, archaeal, plant plastid code (table 11)": 11}
            table_label = st.selectbox("Translation table", tuple(table_options), help="The selected genes are human nuclear genes, so table 1 is the usual choice. Choose another code only when appropriate for the sequence source.")
            translation_table = table_options[table_label]

    if st.button("Load gene and transcript options", key="load_dna_transcripts"):
        try:
            with st.spinner(f"Loading Ensembl transcripts for {symbol}…"):
                st.session_state["dna_gene_record"] = retrieve_ensembl_gene(symbol)
        except DatabaseError as exc:
            st.error(str(exc))
            return
    gene_record = st.session_state.get("dna_gene_record")
    if not gene_record or gene_record.data.get("symbol") != symbol:
        st.info("Load the Ensembl gene record to view available transcripts and retrieve sequence data.")
        return

    transcript_items = gene_record.data.get("transcripts", [])
    transcript_ids = [item["transcript_id"] for item in transcript_items if item.get("transcript_id")]
    canonical_ids = [item["transcript_id"] for item in transcript_items if item.get("is_canonical") and item.get("transcript_id")]
    default_transcript = (canonical_ids or transcript_ids or [None])[0]
    transcript_id = None
    if kind != "genomic":
        if not transcript_ids:
            st.warning("Ensembl did not return transcript identifiers for this gene, so transcript sequence retrieval is unavailable.")
            return
        transcript_id = st.selectbox(
            "Transcript", transcript_ids,
            index=transcript_ids.index(default_transcript) if default_transcript in transcript_ids else 0,
            format_func=lambda tid: tid + (" · canonical" if tid in canonical_ids else ""),
        )
        st.caption("The canonical transcript is preselected when Ensembl marks one. Other transcripts can be selected for comparison.")
    else:
        st.caption("Ensembl genomic sequence is requested using the gene stable ID. It can include introns and must not be translated as CDS.")

    if st.button("Retrieve and analyse sequence", type="primary", key="retrieve_dna"):
        stable_id = gene_record.data["gene_id"] if kind == "genomic" else transcript_id
        try:
            with st.spinner(f"Retrieving {seq_label} for {symbol} from Ensembl…"):
                dna_record = retrieve_ensembl_sequence(stable_id, kind)
            analysis = analyze_dna_sequence(dna_record.data["sequence"], sequence_type=kind, reading_frame=reading_frame, translation_table=translation_table)
            st.session_state["dna_result"] = (symbol, dna_record, analysis)
            lengths = st.session_state.setdefault("dna_lengths", {})
            lengths.setdefault(symbol, {})[kind] = analysis["sequence_length"]
        except (DatabaseError, SequenceValidationError, ValueError) as exc:
            st.error(str(exc))
            return

    stored = st.session_state.get("dna_result")
    if not stored:
        return
    result_symbol, dna_record, analysis = stored
    if result_symbol != symbol:
        st.caption("The displayed analysis belongs to the previously selected gene. Retrieve a sequence for the current gene to update it.")
    sequence = dna_record.data["sequence"]
    st.caption(f"Source: [{dna_record.source}]({dna_record.source_url}) · Retrieved: {dna_record.retrieved_at} · Transcript/feature: {dna_record.data.get('stable_id')} · Sequence: {dna_record.data.get('sequence_type', '').upper()}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sequence length", f"{analysis['sequence_length']:,} nt")
    c2.metric("GC content", f"{analysis['gc_percent']:.2f}%")
    c3.metric("AT content", f"{analysis['at_percent']:.2f}%")
    c4.metric("Ambiguous nucleotides", f"{analysis['ambiguous_nucleotide_count']:,}")
    counts = analysis["nucleotide_counts"]
    st.markdown("**Nucleotide counts** · " + " · ".join(f"{base}: {counts[base]:,}" for base in ("A", "T", "G", "C")))
    chart_left, chart_right = st.columns(2)
    with chart_left:
        pie_data = pd.DataFrame({"Symbol": list(analysis["nucleotide_percentages"]), "Percent": list(analysis["nucleotide_percentages"].values())})
        st.plotly_chart(px.pie(pie_data, names="Symbol", values="Percent", title="Nucleotide composition"), width="stretch")
    with chart_right:
        bar_data = pd.DataFrame({"Nucleotide": list(analysis["nucleotide_percentages"]), "Percent": list(analysis["nucleotide_percentages"].values())})
        st.plotly_chart(px.bar(bar_data, x="Nucleotide", y="Percent", title="Nucleotide percentages", color="Nucleotide"), width="stretch")
    lengths = st.session_state.get("dna_lengths", {}).get(result_symbol, {})
    if len(lengths) > 1:
        length_frame = pd.DataFrame({"Sequence type": list(lengths), "Length (nt)": list(lengths.values())})
        st.plotly_chart(px.bar(length_frame, x="Sequence type", y="Length (nt)", title=f"Retrieved sequence lengths for {result_symbol}"), width="stretch")
        st.caption("Length bars are labelled by sequence type; genomic DNA, cDNA, and CDS represent different biological molecules and should not be treated as interchangeable measurements.")
    if analysis["translation"]:
        translated = analysis["translation"]
        st.subheader("CDS translation")
        st.write(f"Reading frame {translated['reading_frame']} · translation table {translated['translation_table']} · {translated['amino_acid_count_excluding_stop']:,} amino acids · {translated['stop_codon_count']} stop codons")
        st.code(textwrap.fill(translated["peptide"], 70)[:7000] or "(empty translation)", language=None)
    for note in analysis["limitations"]:
        st.caption(note)
    with st.expander("Sequence operations"):
        st.markdown("**Complement** preserves the sequence direction. **Reverse complement** reverses it and substitutes each nucleotide with its complement.")
        st.code(f"Complement\n{textwrap.fill(analysis['complement'], 70)[:1400]}\n\nReverse complement\n{textwrap.fill(analysis['reverse_complement'], 70)[:1400]}")
    with st.expander("Retrieved sequence"):
        st.code(textwrap.fill(sequence, 70)[:7000] + ("\n… display truncated; download for the complete sequence." if len(sequence) > 7000 else ""))
    st.download_button("Download sequence as FASTA", _sequence_symbol(dna_record, result_symbol), file_name=f"{result_symbol}_{kind}.fasta", mime="text/plain")
    with st.expander("What these values mean"):
        st.markdown("**GC content** is the fraction of all sequence positions that are G or C; ambiguous positions remain in the denominator but are not assigned to G/C. **Nucleotide composition** reports each canonical base and the ambiguous-symbol fraction. **CDS** is the spliced coding region of a transcript; genomic DNA may contain introns, while cDNA represents a transcript-derived sequence. Only CDS is translated here.")


def render_protein_analysis() -> None:
    st.title("Protein Analysis")
    st.write("Retrieve the exact human gene-matched UniProtKB entry, then calculate sequence properties with Biopython.")
    symbol = st.selectbox("Supported gene", GENE_SYMBOLS, key="protein_gene_symbol")
    if st.button("Retrieve and analyse protein", type="primary", key="retrieve_protein"):
        try:
            with st.spinner(f"Retrieving UniProtKB protein for {symbol}…"):
                record = retrieve_record("UniProtKB", symbol)
            analysis = analyze_protein_sequence(record.data["sequence"])
            st.session_state["protein_result"] = (symbol, record, analysis)
        except (DatabaseError, ProteinValidationError, ValueError) as exc:
            st.error(str(exc))
            return
    stored = st.session_state.get("protein_result")
    if not stored:
        st.info("Choose a gene and retrieve its protein entry to calculate properties.")
        return
    result_symbol, record, analysis = stored
    if result_symbol != symbol:
        st.caption("The displayed protein analysis belongs to the previously selected gene. Retrieve the current gene to update it.")
    data = record.data
    st.caption(f"Source: [{record.source}]({record.source_url}) · Retrieved: {record.retrieved_at} · {data.get('entry_type', 'Entry type unavailable')}")
    st.markdown(f"**Protein:** {data.get('protein_name') or 'Name unavailable'} · **Organism:** {data.get('organism') or 'Unavailable'}")
    a, b, c, d, e = st.columns(5)
    a.metric("UniProt accession", data.get("accession", "Unavailable"))
    b.metric("Length", f"{analysis['sequence_length']:,} aa")
    c.metric("Molecular weight", f"{analysis['molecular_weight_da']:,.1f} Da" if analysis["molecular_weight_da"] is not None else "Unavailable")
    d.metric("Theoretical pI", f"{analysis['theoretical_isoelectric_point']:.2f}" if analysis["theoretical_isoelectric_point"] is not None else "Unavailable")
    e.metric("GRAVY", f"{analysis['gravy']:.3f}" if analysis["gravy"] is not None else "Unavailable")
    st.metric("Instability index", f"{analysis['instability_index']:.2f}" if analysis["instability_index"] is not None else "Unavailable")
    if analysis["limitations"]:
        for note in analysis["limitations"]:
            st.warning(note)
    percentages = analysis["amino_acid_percentages"]
    nonstandard_percentages = analysis["nonstandard_residue_percentages"]
    labels = list(percentages) + [f"{aa} (non-standard)" for aa in nonstandard_percentages]
    values = list(percentages.values()) + list(nonstandard_percentages.values())
    counts = list(analysis["amino_acid_counts"].values()) + list(analysis["nonstandard_residue_counts"].values())
    aa_frame = pd.DataFrame({"Amino acid": labels, "Percent of full sequence": values, "Count": counts})
    st.plotly_chart(px.bar(aa_frame, x="Amino acid", y="Percent of full sequence", hover_data=["Count"], title="Amino acid composition"), width="stretch")
    if data.get("function_comments"):
        with st.expander("UniProt functional annotation"):
            for comment in data["function_comments"]:
                st.write(comment)
    with st.expander("Retrieved amino acid sequence"):
        st.code(textwrap.fill(data["sequence"], 70)[:7000] + ("\n… display truncated; download for the complete sequence." if len(data["sequence"]) > 7000 else ""))
    fasta = f">{result_symbol}|{data.get('accession')}|{data.get('entry_type')}\n{textwrap.fill(data['sequence'], 70)}\n"
    st.download_button("Download protein FASTA", fasta, file_name=f"{result_symbol}_{data.get('accession')}.fasta", mime="text/plain")
    with st.expander("How to interpret the estimates"):
        st.markdown("**Molecular weight** is the sequence-derived mass estimate in daltons. **Theoretical pI** estimates the pH at which the protein has no net charge. **GRAVY** is the average hydropathy; more positive values indicate greater hydrophobic character. **Instability index** is a sequence-based heuristic, not an experimental stability measurement. Composition percentages use the full sequence length, including any non-standard residues. All properties are computational estimates, not laboratory measurements.")


def render_diabetes_associations() -> None:
    st.title("Diabetes Association Explorer")
    st.write("Review gene-level GWAS and target-disease evidence alongside ClinVar variant records. Evidence types are kept separate and are not interpreted as personal risk.")
    symbol = st.selectbox("Supported gene", GENE_SYMBOLS, key="association_gene_symbol")
    filter_options = ("All diabetes-related evidence", "All returned records", *DIABETES_SUBTYPES)
    selected_filter = st.selectbox("Diabetes subtype filter", filter_options, help="Subtype labels are assigned from database trait text. Glycemic traits that do not name a diabetes subtype appear under Other diabetes-related traits.")

    if st.button("Retrieve association evidence", type="primary", key="retrieve_association_evidence"):
        records: dict[str, RetrievedRecord] = {}
        errors: dict[str, str] = {}
        studies: dict[str, dict] = {}
        study_errors: list[str] = []
        for source in ("NCBI Gene", "GWAS Catalog", "Open Targets", "ClinVar"):
            try:
                with st.spinner(f"Retrieving {source} evidence for {symbol}…"):
                    records[source] = retrieve_record(source, symbol)
            except (DatabaseError, ValueError) as exc:
                errors[source] = str(exc)
        try:
            records["PubMed"] = retrieve_gene_diabetes_literature(symbol)
        except (DatabaseError, ValueError) as exc:
            errors["PubMed"] = str(exc)
        gwas_record = records.get("GWAS Catalog")
        if gwas_record:
            preliminary = relevant_diabetes_rows(normalize_gwas_associations(gwas_record.data.get("associations", [])))
            study_ids = list(dict.fromkeys(row["study_accession"] for row in preliminary if row.get("study_accession")))[:5]
            for accession in study_ids:
                try:
                    studies[accession] = retrieve_gwas_study(accession).data
                except (DatabaseError, ValueError) as exc:
                    study_errors.append(f"{accession}: {exc}")
        st.session_state["association_bundle"] = {
            "symbol": symbol, "records": records, "errors": errors,
            "studies": studies, "study_errors": study_errors,
            "gwas_pages": {0: records["GWAS Catalog"].data} if "GWAS Catalog" in records else {},
        }

    bundle = st.session_state.get("association_bundle")
    if not bundle:
        st.info("Retrieve source records for a gene to view its association evidence.")
        return
    if bundle["symbol"] != symbol:
        st.caption("The displayed evidence belongs to the previously selected gene. Retrieve the current gene to refresh the evidence.")
    if bundle["errors"]:
        for source, error in bundle["errors"].items():
            st.warning(f"{source} unavailable: {error}")
    records = bundle["records"]

    st.subheader("Curated biological context")
    st.caption("The explanation below is a locally curated educational summary. It is separate from the retrieved association records.")
    context = get_diabetes_context(bundle["symbol"])
    st.markdown(f"**Biological function:** {context['function']}")
    st.markdown(f"**Relationship to diabetes:** {context['relationship']}")
    st.markdown(f"**Relevant pathway:** {context['pathway']}")
    st.markdown(f"**Evidence interpretation:** {context['evidence_note']}")
    st.warning(context["limitation"])
    ref_left, ref_middle, ref_right = st.columns(3)
    if "NCBI Gene" in records:
        ref_left.markdown(f"[NCBI Gene record]({records['NCBI Gene'].source_url}) · retrieved {records['NCBI Gene'].retrieved_at}")
    ref_middle.markdown(f"[UniProtKB human gene search]({uniprot_gene_search_url(bundle['symbol'])})")
    ref_right.markdown(f"[PubMed gene + diabetes literature search]({records['PubMed'].source_url if 'PubMed' in records else pubmed_diabetes_search_url(bundle['symbol'])})")
    if "PubMed" in records:
        articles = records["PubMed"].data.get("articles", [])
        if articles:
            st.markdown("**PubMed matches** · Search results are literature leads; relevance should be assessed from each paper.")
            for article in articles:
                title = article.get("title") or "Title unavailable"
                year = (article.get("publication_date") or "").split()[0]
                st.markdown(f"- [{title}]({article.get('record_url')}) — {article.get('journal') or 'Journal unavailable'} ({year or 'date unavailable'}) · PMID {article.get('pubmed_id')}")
        else:
            st.caption("PubMed returned no matches for this gene symbol and diabetes search.")

    if "GWAS Catalog" in records:
        st.subheader("GWAS Catalog associations")
        gwas_pages = bundle.setdefault("gwas_pages", {0: records["GWAS Catalog"].data})
        loaded_pages = sorted(gwas_pages)
        gwas_data = gwas_pages[loaded_pages[0]]
        source_rows = [row for page in loaded_pages for row in gwas_pages[page].get("associations", [])]
        gwas_rows = normalize_gwas_associations(source_rows, studies=bundle["studies"])
        retrieved_count = len(gwas_rows)
        if selected_filter == "All returned records":
            visible_gwas = gwas_rows
        elif selected_filter == "All diabetes-related evidence":
            visible_gwas = relevant_diabetes_rows(gwas_rows)
        else:
            visible_gwas = apply_subtype_filter(gwas_rows, selected_filter)
        st.caption(f"Retrieved {records['GWAS Catalog'].retrieved_at} · showing {retrieved_count} records from {len(loaded_pages)} loaded page(s); {gwas_data.get('count', retrieved_count):,} records are reported across all pages.")
        if visible_gwas:
            table = pd.DataFrame([{
                "Trait": row["trait"], "Subtype": row["subtype"], "P-value": row["p_value"],
                "Odds ratio": row["odds_ratio"], "Beta": row["beta"], "Sample size": row["sample_size"],
                "Replication sample size": row["replication_sample_size"], "Ancestry": row["ancestry"], "Variant": row["variant"], "First author": row["first_author"],
                "PubMed record": f"https://pubmed.ncbi.nlm.nih.gov/{row['pubmed_id']}/" if row["pubmed_id"] else None,
                "Study": row["study_accession"], "Evidence record": row["source_link"],
            } for row in visible_gwas])
            st.dataframe(table, width="stretch", hide_index=True, column_config={
                "Evidence record": st.column_config.LinkColumn("Evidence record", display_text="Open"),
                "PubMed record": st.column_config.LinkColumn("Publication", display_text="Open PubMed"),
            })
        else:
            st.info("No records on the retrieved page matched this diabetes subtype filter.")
        if bundle["study_errors"]:
            st.caption("Study-level sample or ancestry metadata could not be retrieved for: " + "; ".join(bundle["study_errors"]))
        st.caption("The GWAS Catalog contains literature-curated associations. Missing odds ratios, beta coefficients, sample sizes, or ancestry are shown as unavailable rather than inferred.")
        next_page = max(loaded_pages) + 1
        total_pages = gwas_data.get("total_pages")
        if total_pages and next_page < total_pages and st.button("Load next 100 GWAS associations", key=f"load_gwas_page_{bundle['symbol']}_{next_page}"):
            try:
                with st.spinner(f"Loading GWAS Catalog page {next_page + 1}…"):
                    page_record = retrieve_gwas_page(bundle["symbol"], next_page)
                    gwas_pages[next_page] = page_record.data
                    new_rows = relevant_diabetes_rows(normalize_gwas_associations(page_record.data.get("associations", [])))
                    new_study_ids = list(dict.fromkeys(row["study_accession"] for row in new_rows if row.get("study_accession")))[:5]
                    for accession in new_study_ids:
                        try:
                            bundle["studies"][accession] = retrieve_gwas_study(accession).data
                        except (DatabaseError, ValueError) as exc:
                            bundle["study_errors"].append(f"{accession}: {exc}")
                st.session_state["association_bundle"] = bundle
                st.rerun()
            except (DatabaseError, ValueError) as exc:
                st.error(f"GWAS Catalog page unavailable: {exc}")

    if "Open Targets" in records:
        st.subheader("Open Targets target–disease associations")
        ot_data = records["Open Targets"].data
        ot_rows = normalize_opentarget_associations(ot_data.get("associations", []))
        if selected_filter == "All returned records":
            visible_ot = ot_rows
        elif selected_filter == "All diabetes-related evidence":
            visible_ot = relevant_diabetes_rows(ot_rows)
        else:
            visible_ot = apply_subtype_filter(ot_rows, selected_filter)
        st.caption(f"Source: [Open Targets target record]({records['Open Targets'].source_url}) · retrieved {records['Open Targets'].retrieved_at} · target {ot_data.get('target_id')} · {len(ot_data.get('associations', []))} rows loaded from {ot_data.get('count', 0):,} associated diseases.")
        if visible_ot:
            ot_table = pd.DataFrame([{
                "Disease / trait": row["trait"], "Subtype": row["subtype"],
                "Association score (source scale)": row["association_score"],
                "Evidence data sources": row["supporting_sources"], "Disease identifier": row["disease_id"],
            } for row in visible_ot])
            st.dataframe(ot_table, width="stretch", hide_index=True)
        else:
            st.info("No Open Targets rows on the retrieved page matched this filter.")
        st.caption("Open Targets scores summarize target–disease evidence in that platform; they are not probabilities or individual disease-risk estimates.")

    if "ClinVar" in records:
        st.subheader("ClinVar variant records")
        clinvar_data = records["ClinVar"].data
        clinvar_rows = normalize_clinvar_variants(clinvar_data.get("variants", []))
        if selected_filter == "All returned records":
            visible_variants = clinvar_rows
        elif selected_filter == "All diabetes-related evidence":
            visible_variants = relevant_diabetes_rows(clinvar_rows)
        else:
            visible_variants = apply_subtype_filter(clinvar_rows, selected_filter)
        st.caption(f"Retrieved {records['ClinVar'].retrieved_at} · {len(clinvar_rows)} ClinVar variant records retrieved for {bundle['symbol']}.")
        if visible_variants:
            variant_table = pd.DataFrame([{
                "Variant": row["variant"], "Condition": row["conditions"], "Subtype": row["subtype"],
                "Clinical significance": row["clinical_significance"], "Review status": row["review_status"],
                "Molecular consequence": row["molecular_consequences"], "Protein change": row["protein_change"],
                "ClinVar record": row["source_link"],
            } for row in visible_variants])
            st.dataframe(variant_table, width="stretch", hide_index=True, column_config={
                "ClinVar record": st.column_config.LinkColumn("ClinVar record", display_text="Open")
            })
        else:
            st.info("No ClinVar records on the retrieved page matched this filter.")
        st.warning("ClinVar entries are variant-level interpretations. A record for one variant does not classify every variant in the gene; review status and conflicting submissions matter.")


def render_gene_comparison() -> None:
    st.title("Gene Comparison")
    st.write("Compare two to five genes using the same DNA sequence type, one Ensembl canonical transcript per gene where available, and UniProtKB protein records.")
    selected_genes = st.multiselect(
        "Select 2–5 genes", GENE_SYMBOLS, default=list(GENE_SYMBOLS[:2]), max_selections=5,
        help="Comparative DNA length is only shown for the one sequence type selected below.",
    )
    sequence_choice = st.selectbox("DNA sequence type for every selected gene", ("CDS", "cDNA", "Genomic DNA"), index=0)
    sequence_kind = {"CDS": "cds", "cDNA": "cdna", "Genomic DNA": "genomic"}[sequence_choice]
    if len(selected_genes) < 2:
        st.warning("Select at least two genes to compare.")
        return

    try:
        selected_genes = list(validate_gene_selection(selected_genes))
    except ValueError as exc:
        st.error(str(exc))
        return

    if st.button("Retrieve comparable data", type="primary", key="retrieve_comparison"):
        comparison: dict[str, dict] = {}
        progress = st.progress(0.0)
        status = st.empty()
        for index, symbol in enumerate(selected_genes, start=1):
            status.info(f"Retrieving comparable records for {symbol} ({index}/{len(selected_genes)})…")
            item: dict = {
                "symbol": symbol, "sequence_type": sequence_kind,
                "function": get_diabetes_context(symbol)["function"],
                "relationship": get_diabetes_context(symbol)["relationship"],
                "pathway": get_diabetes_context(symbol)["pathway"],
                "errors": {}, "gwas_associations": [], "opentarget_associations": [],
            }
            try:
                ensembl = retrieve_ensembl_gene(symbol)
                transcripts = ensembl.data.get("transcripts", [])
                canonical = [tx for tx in transcripts if tx.get("is_canonical") and tx.get("transcript_id")]
                coding = [tx for tx in transcripts if tx.get("transcript_id") and tx.get("biotype") == "protein_coding"]
                transcript = (canonical or coding or transcripts)
                transcript_id = transcript[0].get("transcript_id") if transcript else None
                item["ensembl_gene_id"] = ensembl.data.get("gene_id")
                item["transcript_id"] = transcript_id if sequence_kind != "genomic" else None
                item["gene_source"] = ensembl.source_url
                item["transcript_selection_note"] = "Canonical" if canonical else "First protein-coding transcript; Ensembl did not mark a canonical transcript" if coding else "No transcript choice available"
                sequence_id = ensembl.data.get("gene_id") if sequence_kind == "genomic" else transcript_id
                if sequence_id:
                    dna_record = retrieve_ensembl_sequence(sequence_id, sequence_kind)
                    item["dna"] = analyze_dna_sequence(dna_record.data["sequence"], sequence_type=sequence_kind)
                    item["dna_source"] = dna_record.source_url
                    item["dna_retrieved_at"] = dna_record.retrieved_at
                else:
                    item["errors"]["Ensembl sequence"] = "No transcript identifier was returned for this gene."
            except (DatabaseError, ValueError, SequenceValidationError) as exc:
                item["errors"]["Ensembl / DNA"] = str(exc)

            try:
                protein_record = retrieve_record("UniProtKB", symbol)
                item["protein"] = analyze_protein_sequence(protein_record.data["sequence"])
                item["protein"].update({"accession": protein_record.data.get("accession"), "entry_type": protein_record.data.get("entry_type")})
                item["protein_source"] = protein_record.source_url
                item["protein_retrieved_at"] = protein_record.retrieved_at
                item["protein_name"] = protein_record.data.get("protein_name")
                item["protein_organism"] = protein_record.data.get("organism")
            except (DatabaseError, ValueError, ProteinValidationError) as exc:
                item["errors"]["UniProtKB / protein"] = str(exc)

            try:
                gwas_record = retrieve_record("GWAS Catalog", symbol)
                gwas_rows = normalize_gwas_associations(gwas_record.data.get("associations", []))
                item["gwas_associations"] = relevant_diabetes_rows(gwas_rows)
                item["gwas_source"] = gwas_record.source_url
                item["gwas_retrieved_at"] = gwas_record.retrieved_at
                item["gwas_count"] = gwas_record.data.get("count")
                item["gwas_loaded_count"] = len(gwas_record.data.get("associations", []))
            except (DatabaseError, ValueError) as exc:
                item["errors"]["GWAS Catalog"] = str(exc)

            try:
                ot_record = retrieve_record("Open Targets", symbol)
                ot_rows = normalize_opentarget_associations(ot_record.data.get("associations", []))
                item["opentarget_associations"] = relevant_diabetes_rows(ot_rows)
                item["opentarget_source"] = ot_record.source_url
                item["opentarget_retrieved_at"] = ot_record.retrieved_at
                item["opentarget_count"] = ot_record.data.get("count")
                item["opentarget_loaded_count"] = len(ot_record.data.get("associations", []))
            except (DatabaseError, ValueError) as exc:
                item["errors"]["Open Targets"] = str(exc)

            comparison[symbol] = item
            progress.progress(index / len(selected_genes))
        status.success("Comparison data retrieval finished. Any unavailable source is listed by gene below.")
        st.session_state["gene_comparison"] = {
            "genes": selected_genes, "sequence_type": sequence_kind,
            "retrieved_at": datetime.now(timezone.utc).isoformat(), "results": comparison,
        }

    bundle = st.session_state.get("gene_comparison")
    if not bundle:
        st.info("Select genes and retrieve comparable records to populate tables and charts.")
        return
    if bundle["genes"] != selected_genes or bundle["sequence_type"] != sequence_kind:
        st.caption("The displayed comparison belongs to the previous selection. Retrieve data again to update it.")
    results = bundle["results"]
    try:
        measurement_rows = build_measurement_table(results)
    except ValueError as exc:
        st.error(f"The saved comparison cannot be shown for this selection: {exc}")
        return
    display_measurements = pd.DataFrame(measurement_rows)
    for column in display_measurements.columns:
        if column in {"Ensembl gene record", "DNA source", "Protein source"}:
            display_measurements[column] = display_measurements[column].map(lambda value: "" if pd.isna(value) else str(value))
        else:
            display_measurements[column] = display_measurements[column].map(lambda value: "Unavailable" if pd.isna(value) else str(value))
    st.caption(f"Retrieved {bundle['retrieved_at']} · DNA sequence type: {bundle['sequence_type'].upper()} for every selected gene.")
    for symbol, item in results.items():
        for source, message in item.get("errors", {}).items():
            st.warning(f"{symbol} · {source} unavailable: {message}")

    st.subheader("Comparable measurements")
    st.dataframe(display_measurements, width="stretch", hide_index=True, column_config={
        "DNA source": st.column_config.LinkColumn("DNA source", display_text="Open"),
        "Protein source": st.column_config.LinkColumn("Protein source", display_text="Open"),
        "Ensembl gene record": st.column_config.LinkColumn("Ensembl gene record", display_text="Open"),
    })
    available_dna = [row for row in measurement_rows if isinstance(row.get("DNA length (nt)"), (int, float))]
    if available_dna:
        dna_frame = pd.DataFrame(available_dna)
        left, right = st.columns(2)
        with left:
            st.plotly_chart(px.bar(dna_frame, x="Gene", y="DNA length (nt)", title=f"{sequence_choice} length", category_orders={"Gene": selected_genes}), width="stretch")
        with right:
            st.plotly_chart(px.bar(dna_frame, x="Gene", y="GC (%)", title=f"GC content · {sequence_choice}", category_orders={"Gene": selected_genes}), width="stretch")
        composition_rows = [
            {"Gene": row["Gene"], "Nucleotide": nucleotide, "Percent": row.get(f"{nucleotide} (%)")}
            for row in available_dna for nucleotide in ("A", "T", "G", "C")
            if isinstance(row.get(f"{nucleotide} (%)"), (int, float))
        ]
        st.plotly_chart(px.bar(pd.DataFrame(composition_rows), x="Gene", y="Percent", color="Nucleotide", barmode="group", title=f"Nucleotide composition · {sequence_choice}", category_orders={"Gene": selected_genes}), width="stretch")
    else:
        st.info("No DNA sequences were available for the selected genes, so DNA comparison charts are unavailable.")

    st.subheader("Protein property comparisons")
    protein_rows = [row for row in measurement_rows if isinstance(row.get("Protein length (aa)"), (int, float))]
    if protein_rows:
        protein_frame = pd.DataFrame(protein_rows)
        charts = (
            ("Protein length (aa)", "Protein length"),
            ("Molecular weight (Da)", "Estimated molecular weight"),
            ("Theoretical pI", "Theoretical isoelectric point"),
            ("GRAVY", "Grand average of hydropathicity"),
        )
        chart_columns = st.columns(2)
        for index, (metric, title) in enumerate(charts):
            available = protein_frame.dropna(subset=[metric])
            with chart_columns[index % 2]:
                if not available.empty:
                    st.plotly_chart(px.bar(available, x="Gene", y=metric, title=title, category_orders={"Gene": selected_genes}), width="stretch")
                else:
                    st.caption(f"{title} is unavailable because no selected sequence supports this estimate.")
    else:
        st.info("No protein sequences were available for the selected genes, so protein comparison charts are unavailable.")
    st.caption("Molecular weight, pI, GRAVY, and instability index are computational estimates. Protein accessions are shown because records may represent different isoforms; interpret length differences with the accession and sequence record.")

    st.subheader("Diabetes-related association evidence")
    evidence_filter = st.selectbox("Evidence subtype", ("All diabetes-related evidence", *DIABETES_SUBTYPES), key="comparison_evidence_filter")
    evidence_rows = build_evidence_table(results)
    if evidence_filter != "All diabetes-related evidence":
        evidence_rows = apply_subtype_filter(evidence_rows, evidence_filter)
    if evidence_rows:
        evidence_table = pd.DataFrame(evidence_rows)
        for column in evidence_table.columns:
            if column == "Source record":
                evidence_table[column] = evidence_table[column].map(lambda value: "" if pd.isna(value) else str(value))
            else:
                evidence_table[column] = evidence_table[column].map(lambda value: "Unavailable" if pd.isna(value) else str(value))
        st.dataframe(evidence_table, width="stretch", hide_index=True, column_config={
            "Source record": st.column_config.LinkColumn("Source record", display_text="Open")
        })
    else:
        st.info("No diabetes-related association rows matched this filter in the retrieved source pages.")
    st.caption("Traits and evidence are shown per source. No single gene ranking or combined diabetes score is calculated.")

    export_payload = {
        "project": "Diabetes Gene Explorer",
        "retrieved_at": bundle["retrieved_at"],
        "dna_sequence_type": bundle["sequence_type"],
        "genes": bundle["genes"],
        "measurements": measurement_rows,
        "association_evidence": evidence_rows,
        "source_provenance": {
            symbol: {
                key: value for key, value in item.items()
                if key.endswith("_source") or key.endswith("_retrieved_at") or key == "errors"
            }
            for symbol, item in results.items()
        },
    }
    st.download_button("Download comparison CSV", display_measurements.to_csv(index=False), file_name="diabetes_gene_comparison.csv", mime="text/csv")
    if evidence_rows:
        st.download_button("Download association evidence CSV", evidence_table.to_csv(index=False), file_name="diabetes_gene_comparison_evidence.csv", mime="text/csv")
    st.download_button("Download comparison JSON", json.dumps(export_payload, indent=2, ensure_ascii=False), file_name="diabetes_gene_comparison.json", mime="application/json")


def build_individual_report_data(symbol: str) -> dict:
    """Retrieve a source-attributed individual report bundle with per-source failures."""

    data: dict = {
        "symbol": symbol,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "context": get_diabetes_context(symbol),
        "sources": {},
        "errors": {},
        "gwas_associations": [],
        "opentarget_associations": [],
        "clinvar_variants": [],
        "literature": [],
        "studies": {},
    }

    def add_source(label: str, record: RetrievedRecord) -> None:
        data["sources"][label] = {"url": record.source_url, "retrieved_at": record.retrieved_at}

    try:
        record = retrieve_record("NCBI Gene", symbol)
        data["gene_record"] = record.data
        add_source("NCBI Gene", record)
    except (DatabaseError, ValueError) as exc:
        data["errors"]["NCBI Gene"] = str(exc)

    try:
        record = retrieve_ensembl_gene(symbol)
        data["ensembl_gene"] = record.data
        add_source("Ensembl gene", record)
        transcript_rows = record.data.get("transcripts", [])
        canonical = [row for row in transcript_rows if row.get("is_canonical") and row.get("transcript_id")]
        protein_coding = [row for row in transcript_rows if row.get("transcript_id") and row.get("biotype") == "protein_coding"]
        transcripts = canonical or protein_coding or transcript_rows
        transcript_id = transcripts[0].get("transcript_id") if transcripts else None
        data["dna_metadata"] = {"sequence_type": "CDS", "stable_id": transcript_id}
        if not transcript_id:
            raise DatabaseError("Ensembl returned no transcript identifier for CDS retrieval.")
        dna_record = retrieve_ensembl_sequence(transcript_id, "cds")
        data["dna_metadata"].update({"stable_id": transcript_id, "gene_id": record.data.get("gene_id")})
        data["dna_analysis"] = analyze_dna_sequence(dna_record.data["sequence"], sequence_type="cds")
        data["dna_sequence"] = dna_record.data["sequence"]
        add_source("Ensembl CDS", dna_record)
    except (DatabaseError, ValueError, SequenceValidationError) as exc:
        data["errors"]["Ensembl / DNA"] = str(exc)

    try:
        record = retrieve_record("UniProtKB", symbol)
        protein_analysis = analyze_protein_sequence(record.data["sequence"])
        protein_analysis.update({"accession": record.data.get("accession"), "entry_type": record.data.get("entry_type")})
        data["protein_analysis"] = protein_analysis
        data["protein_metadata"] = {
            "accession": record.data.get("accession"), "entry_type": record.data.get("entry_type"),
            "protein_name": record.data.get("protein_name"), "organism": record.data.get("organism"),
            "function_comments": record.data.get("function_comments", []),
        }
        data["protein_sequence"] = record.data["sequence"]
        add_source("UniProtKB", record)
    except (DatabaseError, ValueError, ProteinValidationError) as exc:
        data["errors"]["UniProtKB / protein"] = str(exc)

    try:
        record = retrieve_record("GWAS Catalog", symbol)
        raw_rows = record.data.get("associations", [])
        prelim = relevant_diabetes_rows(normalize_gwas_associations(raw_rows))
        study_ids = list(dict.fromkeys(row["study_accession"] for row in prelim if row.get("study_accession")))[:5]
        study_errors = []
        for accession in study_ids:
            try:
                data["studies"][accession] = retrieve_gwas_study(accession).data
            except (DatabaseError, ValueError) as exc:
                study_errors.append(f"{accession}: {exc}")
        data["gwas_associations"] = relevant_diabetes_rows(normalize_gwas_associations(raw_rows, studies=data["studies"]))
        data["gwas_total_count"] = record.data.get("count")
        data["gwas_loaded_count"] = len(raw_rows)
        add_source("GWAS Catalog", record)
        for index, row in enumerate(data["gwas_associations"], start=1):
            if row.get("source_link"):
                data["sources"][f"GWAS association {index}"] = {"url": row["source_link"], "retrieved_at": record.retrieved_at}
        if study_errors:
            data["errors"]["GWAS study details"] = "; ".join(study_errors)
    except (DatabaseError, ValueError) as exc:
        data["errors"]["GWAS Catalog"] = str(exc)

    try:
        record = retrieve_record("Open Targets", symbol)
        data["opentarget_associations"] = relevant_diabetes_rows(normalize_opentarget_associations(record.data.get("associations", [])))
        data["opentarget_total_count"] = record.data.get("count")
        add_source("Open Targets", record)
    except (DatabaseError, ValueError) as exc:
        data["errors"]["Open Targets"] = str(exc)

    try:
        record = retrieve_record("ClinVar", symbol)
        data["clinvar_variants"] = relevant_diabetes_rows(normalize_clinvar_variants(record.data.get("variants", [])))
        add_source("ClinVar", record)
        for index, row in enumerate(data["clinvar_variants"], start=1):
            if row.get("source_link"):
                data["sources"][f"ClinVar variant {index}"] = {"url": row["source_link"], "retrieved_at": record.retrieved_at}
    except (DatabaseError, ValueError) as exc:
        data["errors"]["ClinVar"] = str(exc)

    try:
        record = retrieve_gene_diabetes_literature(symbol)
        data["literature"] = record.data.get("articles", [])
        add_source("PubMed search", record)
        for article in data["literature"]:
            if article.get("record_url"):
                data["sources"][f"PubMed {article.get('pubmed_id', '')}"] = {"url": article["record_url"], "retrieved_at": record.retrieved_at}
    except (DatabaseError, ValueError) as exc:
        data["errors"]["PubMed"] = str(exc)
    return data


def render_reports() -> None:
    st.title("Scientific Reports")
    st.write("Generate source-attributed individual or comparative reports from the live records retrieved in this session.")
    report_type = st.radio("Report type", ("Individual gene", "Comparative genes"), horizontal=True, key="report_type")
    if report_type == "Individual gene":
        symbol = st.selectbox("Gene", GENE_SYMBOLS, key="individual_report_symbol")
        if st.button("Generate individual report", type="primary", key="generate_individual_report"):
            try:
                with st.spinner(f"Retrieving data and assembling the {symbol} report…"):
                    data = build_individual_report_data(symbol)
                    pdf = build_gene_report_pdf(data)
                overview = data.get("gene_record", {})
                dna = data.get("dna_analysis", {})
                protein = data.get("protein_analysis", {})
                summary = {
                    "Gene symbol": symbol, "Full name": overview.get("full_name"),
                    "NCBI Gene ID": overview.get("gene_id"), "Ensembl Gene ID": (data.get("ensembl_gene") or {}).get("gene_id"),
                    "Sequence type": (data.get("dna_metadata") or {}).get("sequence_type"),
                    "Transcript ID": (data.get("dna_metadata") or {}).get("stable_id"),
                    "DNA length (nt)": dna.get("sequence_length"), "GC (%)": dna.get("gc_percent"),
                    "AT (%)": dna.get("at_percent"), "UniProt accession": protein.get("accession"),
                    "Protein length (aa)": protein.get("sequence_length"), "Molecular weight (Da)": protein.get("molecular_weight_da"),
                    "Theoretical pI": protein.get("theoretical_isoelectric_point"), "GRAVY": protein.get("gravy"),
                    "Instability index": protein.get("instability_index"),
                }
                evidence = []
                for row in data.get("gwas_associations", []):
                    evidence.append({"Gene": symbol, "Source": "GWAS Catalog", **row})
                for row in data.get("opentarget_associations", []):
                    evidence.append({"Gene": symbol, "Source": "Open Targets", **row})
                for row in data.get("clinvar_variants", []):
                    evidence.append({"Gene": symbol, "Source": "ClinVar", **row})
                export_data = {**data, "summary": summary, "evidence": evidence}
                fasta = ""
                if data.get("dna_sequence"):
                    fasta += f">{symbol}|CDS|{(data.get('dna_metadata') or {}).get('stable_id')}\n{textwrap.fill(data['dna_sequence'], 70)}\n"
                if data.get("protein_sequence"):
                    fasta += f">{symbol}|{(data.get('protein_metadata') or {}).get('accession')}|protein\n{textwrap.fill(data['protein_sequence'], 70)}\n"
                st.session_state["individual_report_output"] = {
                    "symbol": symbol, "pdf": pdf, "json": json_export(export_data),
                    "summary_csv": key_value_csv(summary), "evidence_csv": rows_to_csv(evidence),
                    "fasta": fasta, "errors": data.get("errors", {}),
                }
            except Exception as exc:
                st.error(f"Report generation failed: {exc}")
                return
        output = st.session_state.get("individual_report_output")
        if output and output.get("symbol") == symbol:
            if output["errors"]:
                st.warning("Some sources were unavailable and are marked in the report: " + "; ".join(output["errors"]))
            st.success("Individual report is ready. Each missing source is identified in the PDF and JSON.")
            st.download_button("Download individual PDF report", output["pdf"], file_name=f"{symbol}_gene_report.pdf", mime="application/pdf")
            st.download_button("Download report summary CSV", output["summary_csv"], file_name=f"{symbol}_report_summary.csv", mime="text/csv")
            if output["evidence_csv"]:
                st.download_button("Download evidence CSV", output["evidence_csv"], file_name=f"{symbol}_report_evidence.csv", mime="text/csv")
            st.download_button("Download structured JSON", output["json"], file_name=f"{symbol}_gene_report.json", mime="application/json")
            if output["fasta"]:
                st.download_button("Download report sequences as FASTA", output["fasta"], file_name=f"{symbol}_report_sequences.fasta", mime="text/plain")
    else:
        bundle = st.session_state.get("gene_comparison")
        if not bundle:
            st.info("First open Gene Comparison, select two to five genes, and retrieve comparable data. Return here to generate the comparative report.")
            return
        st.markdown(f"**Available comparison:** {', '.join(bundle['genes'])} · {bundle['sequence_type'].upper()}")
        if st.button("Generate comparative report", type="primary", key="generate_comparative_report"):
            try:
                measurements = build_measurement_table(bundle["results"])
                evidence = build_evidence_table(bundle["results"])
                errors = {
                    f"{symbol} - {source}": message
                    for symbol, result in bundle["results"].items()
                    for source, message in result.get("errors", {}).items()
                }
                comparison_data = {
                    "retrieved_at": bundle["retrieved_at"], "sequence_type": bundle["sequence_type"],
                    "genes": bundle["genes"], "measurements": measurements,
                    "association_evidence": evidence,
                    "source_provenance": {
                        symbol: {key: value for key, value in item.items() if key.endswith("_source") or key.endswith("_retrieved_at") or key == "errors"}
                        for symbol, item in bundle["results"].items()
                    },
                    "errors": errors,
                }
                pdf = build_comparative_report_pdf(comparison_data)
                st.session_state["comparative_report_output"] = {
                    "genes": bundle["genes"], "pdf": pdf,
                    "json": json_export(comparison_data),
                    "metrics_csv": rows_to_csv(measurements),
                    "evidence_csv": rows_to_csv(evidence),
                    "errors": errors,
                }
            except Exception as exc:
                st.error(f"Comparative report generation failed: {exc}")
                return
        output = st.session_state.get("comparative_report_output")
        if output and output.get("genes") == bundle["genes"]:
            if output["errors"]:
                st.warning("Some database results were unavailable: " + "; ".join(output["errors"]))
            st.success("Comparative report is ready with the selected sequence type, measurements, evidence rows, and source provenance.")
            st.download_button("Download comparative PDF report", output["pdf"], file_name="diabetes_gene_comparison_report.pdf", mime="application/pdf")
            st.download_button("Download comparison metrics CSV", output["metrics_csv"], file_name="diabetes_gene_comparison_metrics.csv", mime="text/csv")
            if output["evidence_csv"]:
                st.download_button("Download comparison evidence CSV", output["evidence_csv"], file_name="diabetes_gene_comparison_evidence.csv", mime="text/csv")
            st.download_button("Download comparative JSON", output["json"], file_name="diabetes_gene_comparison_report.json", mime="application/json")


if page == "Home / Dashboard":
    render_home()
elif page == "Gene Explorer":
    render_gene_explorer()
elif page == "DNA Sequence Analysis":
    render_dna_analysis()
elif page == "Protein Analysis":
    render_protein_analysis()
elif page == "Diabetes Associations":
    render_diabetes_associations()
elif page == "Gene Comparison":
    render_gene_comparison()
elif page == "Reports":
    render_reports()
elif page == "About the Project":
    st.title("About the Project")
    st.markdown(
        "Diabetes Gene Explorer is an educational bioinformatics application "
        "for exploring ten selected human genes. Retrieved records retain "
        "source links and retrieval metadata. Curated context is labelled "
        "separately from source database evidence. The application includes "
        "live database lookup, DNA and protein analysis, association review, "
        "gene comparison, and source-attributed exports."
    )
    st.warning("This project is not a clinical tool and does not provide diagnosis or personal risk prediction.")
