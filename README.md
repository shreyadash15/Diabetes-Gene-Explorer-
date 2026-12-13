# Diabetes Gene Explorer

An educational Streamlit application for exploring ten human genes relevant to diabetes research. It connects public database records with sequence analysis, association evidence, gene comparison, and downloadable reports.

> **Research and education only.** The application does not diagnose diabetes, estimate an individual's disease risk, or replace clinical interpretation. A gene-level association is not a clinical conclusion.

## Status

All seven development phases are complete. The application can retrieve public records on demand, analyze DNA and protein sequences, review diabetes-related association evidence, compare two to five genes, and generate individual or comparative reports. External data availability and API schemas are controlled by the source services.

## Supported gene set

INS, INSR, TCF7L2, PPARG, SLC30A8, GCK, KCNJ11, HNF1A, HNF4A, and IRS1. The default organism is *Homo sapiens* (NCBI taxonomy ID 9606). Curated gene descriptions are in `src/utils/config.py`; identifiers, sequence records, coordinates, and association statistics are retrieved from source databases.

## Biological background

These genes cover several parts of glucose regulation: insulin production and secretion (INS, KCNJ11, GCK, SLC30A8), insulin response (INSR, IRS1, PPARG), and transcriptional regulation (TCF7L2, HNF1A, HNF4A). Some genes are studied in common diabetes association research; certain variants in HNF1A, HNF4A, and GCK are also associated with monogenic forms of diabetes. These brief descriptions are context for exploration and do not interpret an individual's genotype.

## Technologies

Python and Streamlit provide the application; Requests handles HTTP and GraphQL calls; Biopython validates sequences and computes protein properties; Pandas and NumPy support tabular analysis; Plotly provides interactive charts; ReportLab generates PDF reports; pytest runs automated tests.

## Run locally

Requirements: Python 3.10 or newer and an internet connection for live database retrieval.

```bash
cd "/Users/shreyadash/Documents/ChatGPT/Diabetes Gene Explorer"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit prints a local URL, normally `http://localhost:8501`.

### Deploy to Streamlit Community Cloud

For this repository's existing Cloud app configuration, use branch `main` and main file `src/main.py`. That file forwards to the full application in the repository root (`app.py`), so the existing deployment continues to work while including all application pages. The repository also contains the standard root entrypoint for local use.

NCBI credentials are optional. To configure them, copy `.env.example` to `.env` and set `NCBI_EMAIL` and/or `NCBI_API_KEY`. Keep `.env` private. NCBI E-utilities can be used without an API key under lower request limits.

## Application pages

- **Gene Explorer:** retrieve a record from NCBI Gene, Ensembl, UniProtKB, GWAS Catalog, Open Targets, or ClinVar.
- **DNA Sequence Analysis:** retrieve CDS, cDNA, or genomic DNA from Ensembl; inspect nucleotide composition and calculate a translation for CDS.
- **Protein Analysis:** retrieve a human gene-matched UniProtKB protein, inspect amino acid composition and sequence-derived properties, and download FASTA.
- **Diabetes Associations:** review GWAS Catalog and Open Targets associations, ClinVar variant records, and PubMed literature leads. Evidence remains attached to its source and type.
- **Gene Comparison:** compare two to five genes using one Ensembl sequence type across all selected genes, with UniProtKB measurements and source-organized association evidence.
- **Scientific Reports:** create an individual gene report or report on a comparison already loaded in the session. Downloads include PDF, CSV, JSON, and, for individual reports, combined DNA/protein FASTA.

## Data sources and interpretation

Each database client is in `src/database/` and uses a shared HTTP layer with timeouts, transient retries, request pacing, response checks, and retrieval provenance.

- NCBI Gene, ClinVar, and PubMed use NCBI E-utilities.
- Ensembl provides gene records, transcripts, and genomic, cDNA, and CDS sequences.
- UniProtKB lookup prefers reviewed Swiss-Prot entries and uses an exact unreviewed match if needed.
- GWAS Catalog API v2 supplies mapped-gene associations; it is not a full summary-statistics service.
- Open Targets supplies target-disease associations and platform evidence scores.

The application reports unavailable values and source failures rather than filling them in. GWAS p-values, Open Targets scores, variant classifications, and literature matches are different evidence types and should not be treated as interchangeable. No combined gene score or ranking is calculated. Sequence-derived protein properties are computational estimates. Database coverage and records can change.

Official references: [GWAS Catalog REST API](https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/), [Open Targets GraphQL API](https://platform-docs.opentargets.org/data-access/graphql-api), [ClinVar review status definitions](https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/).

## Project structure

```text
app.py                    Streamlit pages and application flow
src/database/              Public database clients and shared HTTP handling
src/analysis/              DNA, protein, association, and comparison logic
src/reports/               PDF, CSV, and JSON export helpers
src/utils/                 Supported gene data and association context
tests/                     Mocked service and analysis tests
requirements.txt           Runtime and test dependencies
.env.example               Optional NCBI configuration template
```

The Streamlit interface and workflow coordination live in `app.py`. Database request and response handling is separated under `src/database/`; sequence and evidence calculations live under `src/analysis/`; file generation is under `src/reports/`; and gene definitions and curated explanations are under `src/utils/`.

## Scientific methodology

- DNA base percentages use total sequence length as the denominator. IUPAC ambiguity symbols are preserved and reported separately. Only CDS is translated; incomplete trailing codons are disclosed.
- Protein composition uses the full sequence length. Molecular weight, theoretical pI, GRAVY, and instability index are computed estimates. These properties are left unavailable when non-standard residues prevent a supported calculation.
- Diabetes trait subtype labels are text-based display categories. GWAS Catalog, Open Targets, ClinVar, and PubMed records remain identifiable as separate evidence sources.
- Comparisons use the same selected Ensembl sequence type for every selected gene. They do not combine unlike evidence scores or rank genes.
- Retrieved records include source URLs and retrieval timestamps where provided. Missing values are not inferred.

## Tests

Tests use mocked database responses and do not need live external services. They cover sequence calculations, service response handling, evidence normalization, report exports, and Streamlit page/workflow smoke checks.

```bash
source .venv/bin/activate
python -m pytest -q
```

## Development phases

1. Foundation and dashboard — complete.
2. Public database services — complete.
3. DNA and protein retrieval and analysis — complete.
4. Diabetes association evidence and interpretation — complete.
5. Multi-gene comparison — complete.
6. PDF, CSV, JSON, and FASTA exports — complete.
7. Integration, tests, and documentation — complete.

## Limitations and future improvements

Association endpoints may expose only a subset of published or summary-statistic data. Results depend on upstream database coverage and API availability. PubMed search matches are literature leads that require human review. Ensembl's canonical transcript is used for default comparisons when marked by the source. Future work could add stronger transcript-to-protein cross-validation, configurable evidence query ranges, and automated live-service schema monitoring; these are not required for the current offline test suite.

## References

- [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/)
- [Ensembl REST API](https://rest.ensembl.org/)
- [UniProt REST API](https://www.uniprot.org/help/api)
- [GWAS Catalog REST API](https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/)
- [Open Targets GraphQL API](https://platform-docs.opentargets.org/data-access/graphql-api)
- [ClinVar review status definitions](https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/)
- [Biopython documentation](https://biopython.org/docs/latest/)
