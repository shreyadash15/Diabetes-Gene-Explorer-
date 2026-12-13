"""Curated metadata and configuration for the supported human genes.

This module contains only identifiers and brief educational context. Database
identifiers, sequences, genomic positions, and association statistics are
intentionally retrieved from their source services in later project phases.
"""

from dataclasses import dataclass


HUMAN_TAXON_ID = 9606
ORGANISM = "Homo sapiens"


@dataclass(frozen=True, slots=True)
class GeneDefinition:
    """Locally curated, non-quantitative metadata for a gene."""

    symbol: str
    full_name: str
    biological_relevance: str


GENES: tuple[GeneDefinition, ...] = (
    GeneDefinition("INS", "Insulin", "Encodes insulin, a hormone central to glucose regulation."),
    GeneDefinition("INSR", "Insulin receptor", "Encodes the receptor that mediates cellular responses to insulin."),
    GeneDefinition("TCF7L2", "Transcription factor 7 like 2", "A transcriptional regulator with strong reported links to type 2 diabetes susceptibility."),
    GeneDefinition("PPARG", "Peroxisome proliferator activated receptor gamma", "A nuclear receptor involved in adipocyte differentiation and metabolic regulation."),
    GeneDefinition("SLC30A8", "Solute carrier family 30 member 8", "Encodes a zinc transporter involved in pancreatic beta-cell granules."),
    GeneDefinition("GCK", "Glucokinase", "Encodes an enzyme that helps cells sense and metabolise glucose."),
    GeneDefinition("KCNJ11", "Potassium inwardly rectifying channel subfamily J member 11", "Encodes a component of the beta-cell ATP-sensitive potassium channel."),
    GeneDefinition("HNF1A", "HNF1 homeobox A", "Encodes a transcription factor; certain variants cause monogenic diabetes, including HNF1A-MODY."),
    GeneDefinition("HNF4A", "HNF4A nuclear receptor", "Encodes a transcription factor; certain variants cause monogenic diabetes, including HNF4A-MODY."),
    GeneDefinition("IRS1", "Insulin receptor substrate 1", "Encodes a signalling adaptor involved in insulin action."),
)

GENES_BY_SYMBOL = {gene.symbol: gene for gene in GENES}
GENE_SYMBOLS = tuple(gene.symbol for gene in GENES)


def get_gene(symbol: str) -> GeneDefinition:
    """Return a supported gene definition, normalising symbol case."""

    try:
        return GENES_BY_SYMBOL[symbol.strip().upper()]
    except (AttributeError, KeyError) as exc:
        raise ValueError(f"Unsupported gene symbol: {symbol!r}") from exc
