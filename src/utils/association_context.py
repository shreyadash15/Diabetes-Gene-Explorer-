"""Locally curated explanatory context, kept separate from retrieved evidence."""

from __future__ import annotations

from typing import TypedDict


class GeneContext(TypedDict):
    function: str
    relationship: str
    pathway: str
    evidence_note: str
    limitation: str


# Short educational summaries are curated locally; linked NCBI Gene, UniProt,
# PubMed, GWAS Catalog, Open Targets, and ClinVar records provide source leads.
# These summaries are not produced by or asserted by any single database.
CURATED_DIABETES_CONTEXT: dict[str, GeneContext] = {
    "INS": {
        "function": "Encodes preproinsulin, which is processed in pancreatic beta cells to produce insulin and C-peptide.",
        "relationship": "Rare pathogenic variants can impair insulin production and cause monogenic diabetes; insulin biology is also central to several diabetes subtypes.",
        "pathway": "Insulin biosynthesis, beta-cell secretion, and downstream insulin-receptor signaling.",
        "evidence_note": "Review variant-specific records and publications; gene-level biology does not establish the effect of an individual INS variant.",
        "limitation": "This gene summary does not imply that all diabetes is caused by altered INS sequence.",
    },
    "INSR": {
        "function": "Encodes the cell-surface insulin receptor, a receptor tyrosine kinase that initiates insulin signaling.",
        "relationship": "Rare pathogenic variants, particularly those disrupting both gene copies, can cause severe insulin-resistance syndromes.",
        "pathway": "Insulin receptor signaling and regulation of glucose and lipid metabolism.",
        "evidence_note": "Clinical interpretation depends on the specific variant, inheritance, phenotype, and reviewed evidence.",
        "limitation": "Insulin resistance is not equivalent to type 2 diabetes, and a gene-level association is not a personal risk estimate.",
    },
    "TCF7L2": {
        "function": "Encodes a transcription factor in the Wnt signaling pathway, with roles in gene regulation in metabolic tissues.",
        "relationship": "Common variants at TCF7L2 are among the well-established genetic associations with type 2 diabetes in many studied populations.",
        "pathway": "Wnt/beta-catenin transcriptional regulation and pancreatic islet / incretin-related biology.",
        "evidence_note": "GWAS associations are population and study specific; the associated marker need not itself be causal.",
        "limitation": "A common susceptibility association does not determine whether an individual will develop diabetes.",
    },
    "PPARG": {
        "function": "Encodes a nuclear receptor that regulates adipocyte differentiation and lipid storage.",
        "relationship": "Rare disruptive variants can cause severe insulin resistance and lipodystrophy; common variation has also been studied in type 2 diabetes.",
        "pathway": "Adipogenesis, lipid handling, and insulin sensitivity.",
        "evidence_note": "Rare Mendelian phenotypes and common-variant associations are different evidence types and should be interpreted separately.",
        "limitation": "A diabetes-associated observation does not imply that all PPARG variants have the same biological effect.",
    },
    "SLC30A8": {
        "function": "Encodes zinc transporter ZnT8, which contributes to zinc transport into insulin-containing secretory granules in beta cells.",
        "relationship": "Common and rare variants have been studied in relation to type 2 diabetes and beta-cell function.",
        "pathway": "Beta-cell granule biology, zinc transport, and insulin secretion.",
        "evidence_note": "Variant effects can differ; association evidence should be reviewed at the allele and study level.",
        "limitation": "A gene-level association does not mean every SLC30A8 variant increases diabetes susceptibility.",
    },
    "GCK": {
        "function": "Encodes glucokinase, an enzyme that helps pancreatic beta cells and hepatocytes sense glucose.",
        "relationship": "Heterozygous loss-of-function variants are associated with GCK-related MODY (often called MODY2); other variant classes can have distinct phenotypes.",
        "pathway": "Glucose phosphorylation, beta-cell glucose sensing, and hepatic glucose handling.",
        "evidence_note": "The clinical meaning depends on the specific variant and inheritance; ClinVar records are variant-level submissions.",
        "limitation": "A generic GCK association cannot distinguish monogenic hyperglycemia from common diabetes without variant-specific evidence.",
    },
    "KCNJ11": {
        "function": "Encodes the Kir6.2 pore-forming subunit of the ATP-sensitive potassium channel in pancreatic beta cells.",
        "relationship": "Specific activating variants can cause neonatal diabetes; common variation has also been investigated in type 2 diabetes.",
        "pathway": "Beta-cell KATP channel activity, membrane potential, and insulin secretion.",
        "evidence_note": "Activating and inactivating variants can have different effects, so variant-level evidence is essential.",
        "limitation": "The gene name alone does not identify variant mechanism or clinical significance.",
    },
    "HNF1A": {
        "function": "Encodes a transcription factor that regulates gene expression in liver, pancreas, kidney, and other tissues.",
        "relationship": "Pathogenic variants can cause HNF1A-related MODY (MODY3); common-locus associations and monogenic findings are separate evidence.",
        "pathway": "Transcriptional regulation of pancreatic beta-cell function and glucose metabolism.",
        "evidence_note": "ClinVar classifications are per variant and may differ among submitters; review status should be considered.",
        "limitation": "A variant in HNF1A is not automatically pathogenic; classification requires evidence for that specific variant.",
    },
    "HNF4A": {
        "function": "Encodes a nuclear receptor transcription factor involved in liver and pancreatic development and metabolic gene regulation.",
        "relationship": "Pathogenic variants can cause HNF4A-related MODY (MODY1) and can present with different features across life stages.",
        "pathway": "Transcriptional regulation in hepatocytes and pancreatic beta cells.",
        "evidence_note": "Monogenic variant evidence should be distinguished from statistical association at a locus.",
        "limitation": "Phenotype and variant interpretation require family, clinical, and laboratory context beyond this application.",
    },
    "IRS1": {
        "function": "Encodes an intracellular adaptor that relays signals from the insulin receptor to downstream pathways.",
        "relationship": "Common variants and altered insulin signaling involving IRS1 have been studied in relation to insulin resistance and type 2 diabetes.",
        "pathway": "Insulin receptor substrate signaling, including PI3K-AKT metabolic signaling.",
        "evidence_note": "Association at a locus does not by itself prove that IRS1 is the causal gene or that a specific variant is functional.",
        "limitation": "Insulin signaling involves many genes and environmental factors; this summary is not an individual-risk assessment.",
    },
}


def get_diabetes_context(symbol: str) -> GeneContext:
    """Return curated local interpretation for a supported gene."""

    try:
        return CURATED_DIABETES_CONTEXT[symbol.strip().upper()]
    except (AttributeError, KeyError) as exc:
        raise ValueError(f"No curated context is available for {symbol!r}.") from exc


def pubmed_diabetes_search_url(symbol: str) -> str:
    """Return a live PubMed search for literature mentioning gene and diabetes."""

    from urllib.parse import quote

    term = f'"{symbol.strip().upper()}"[Title/Abstract] AND diabetes[Title/Abstract]'
    return "https://pubmed.ncbi.nlm.nih.gov/?term=" + quote(term)


def uniprot_gene_search_url(symbol: str) -> str:
    """Return an exact human gene search on UniProtKB."""

    from urllib.parse import quote

    query = f"(gene_exact:{symbol.strip().upper()}) AND (organism_id:9606)"
    return "https://www.uniprot.org/uniprotkb?query=" + quote(query)
