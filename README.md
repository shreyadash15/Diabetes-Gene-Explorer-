# Diabetes Gene Explorer

Interactive educational bioinformatics dashboard for ten human diabetes-related genes.

**Genes:** INS, INSR, TCF7L2, PPARG, SLC30A8, GCK, KCNJ11, HNF1A, HNF4A, IRS1.

**Features:** gene summaries, NCBI Gene and Ensembl lookups, UniProt protein sequence retrieval, protein statistics using Biopython, gene comparison, Plotly visualisations, CSV/PDF downloads.

## Run on macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run src/main.py
```
Open the local URL printed by Streamlit (usually http://localhost:8501).

## Deploy
Push this folder to GitHub. On Streamlit Community Cloud, choose the repository and set the app entry point to `src/main.py`.

This is an educational research tool, not a clinical diagnostic application. Live lookups require internet access.
