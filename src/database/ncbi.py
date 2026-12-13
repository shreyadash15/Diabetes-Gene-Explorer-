"""NCBI Gene and ClinVar E-utilities clients."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, ncbi_params, retrieved_record

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
NCBI_GENE = "https://www.ncbi.nlm.nih.gov/gene"


def _first_text(root: ET.Element, path: str) -> str | None:
    node = root.find(path)
    return node.text.strip() if node is not None and node.text else None


class NCBIGeneService:
    """Retrieve a human NCBI Gene record by official symbol."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.34)

    def get_gene(self, symbol: str) -> RetrievedRecord:
        symbol = symbol.strip().upper()
        if not symbol or not symbol.isalnum():
            raise ValueError("Gene symbol must contain only letters and digits.")
        search_url = f"{EUTILS}/esearch.fcgi"
        params = {"db": "gene", "term": f'{symbol}[sym] AND "Homo sapiens"[orgn]', "retmode": "json", "retmax": "5", **ncbi_params()}
        search = self.client.get_json(search_url, params=params)
        try:
            ids = search["esearchresult"]["idlist"]
        except (TypeError, KeyError) as exc:
            raise DatabaseError("NCBI Gene search response had an unexpected structure.") from exc
        if not ids:
            raise DatabaseError(f"NCBI Gene has no human record for {symbol}.")

        fetch_url = f"{EUTILS}/efetch.fcgi"
        response = self.client.request(
            "GET", fetch_url,
            params={"db": "gene", "id": ids[0], "retmode": "xml", **ncbi_params()},
            headers={"Accept": "application/xml"},
        )
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise DatabaseError("NCBI Gene returned malformed XML.") from exc
        gene = root.find(".//Gene-ref")
        if gene is None:
            raise DatabaseError(f"NCBI Gene record {ids[0]} did not contain a Gene-ref.")
        official_symbol = _first_text(gene, "Gene-ref_locus")
        organism_tax = _first_text(root, ".//Org-ref_taxname")
        if official_symbol and official_symbol.upper() != symbol:
            raise DatabaseError(f"NCBI returned {official_symbol} for {symbol}; refusing an ambiguous match.")
        if organism_tax and organism_tax.casefold() != "homo sapiens":
            raise DatabaseError(f"NCBI record belongs to {organism_tax}, not Homo sapiens.")

        genome = root.find(".//Gene-commentary[Gene-commentary_heading='Assembly']/Gene-commentary_accession")
        coordinates: list[dict[str, Any]] = []
        for loc in root.findall(".//Entrezgene_locus/Gene-commentary"):
            accession = _first_text(loc, "Gene-commentary_accession")
            label = _first_text(loc, "Gene-commentary_label")
            intervals = []
            for interval in loc.findall(".//Seq-interval"):
                start = _first_text(interval, "Seq-interval_from")
                stop = _first_text(interval, "Seq-interval_to")
                if start is not None and stop is not None:
                    intervals.append({"start": int(start) + 1, "end": int(stop) + 1})
            if accession or intervals:
                coordinates.append({"accession": accession, "label": label, "intervals": intervals})

        dbxrefs = []
        for dbtag in gene.findall(".//Gene-ref_db/Gene-ref_dbtag"):
            db = _first_text(dbtag, "Dbtag_db")
            tag = dbtag.find("Dbtag_tag")
            value = (tag.findtext("Object-id/Object-id_str") or tag.findtext("Object-id/Object-id_id")) if tag is not None else None
            if db and value:
                dbxrefs.append({"database": db, "id": value})

        chromosome = None
        for commentary in root.findall(".//Gene-commentary"):
            heading = _first_text(commentary, "Gene-commentary_heading")
            if heading and heading.casefold() == "chromosome":
                chromosome = heading
                break

        data = {
            "gene_id": str(ids[0]),
            "symbol": official_symbol or symbol,
            "full_name": _first_text(gene, "Gene-ref_desc"),
            "description": _first_text(root, ".//Entrezgene_summary"),
            "organism": organism_tax or "Homo sapiens",
            "chromosome": chromosome,
            "genomic_locations": coordinates,
            "cross_references": dbxrefs,
            "record_url": f"{NCBI_GENE}/{quote(str(ids[0]))}",
            "retrieval_url": fetch_url,
        }
        return retrieved_record("NCBI Gene", data["record_url"], data)

    def search_diabetes_literature(self, symbol: str, *, retmax: int = 5) -> RetrievedRecord:
        """Search PubMed for literature mentioning a supported symbol and diabetes.

        Search results are leads for review, not an automated quality assessment
        or proof that each paper supports a particular interpretation.
        """

        symbol = symbol.strip().upper()
        if not 1 <= retmax <= 20:
            raise ValueError("PubMed literature result count must be between 1 and 20.")
        search_url = f"{EUTILS}/esearch.fcgi"
        term = f'"{symbol}"[Title/Abstract] AND diabetes[Title/Abstract]'
        response = self.client.get_json(search_url, params={
            "db": "pubmed", "term": term, "retmode": "json", "retmax": retmax,
            "sort": "relevance", **ncbi_params(),
        })
        try:
            ids = response["esearchresult"]["idlist"]
        except (TypeError, KeyError) as exc:
            raise DatabaseError("PubMed search response had an unexpected structure.") from exc
        articles: list[dict[str, Any]] = []
        retrieval_url = search_url
        if ids:
            summary_url = f"{EUTILS}/esummary.fcgi"
            summaries = self.client.get_json(summary_url, params={"db": "pubmed", "id": ",".join(ids), "retmode": "json", **ncbi_params()})
            try:
                summary_data = summaries["result"]
                for pmid in summary_data["uids"]:
                    item = summary_data.get(str(pmid), {})
                    articles.append({
                        "pubmed_id": str(pmid), "title": item.get("title"),
                        "journal": item.get("fulljournalname") or item.get("source"),
                        "publication_date": item.get("pubdate"),
                        "authors": [author.get("name") for author in item.get("authors", []) if author.get("name")],
                        "record_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    })
            except (TypeError, KeyError) as exc:
                raise DatabaseError("PubMed summary response had an unexpected structure.") from exc
            retrieval_url = summary_url
        data: dict[str, Any] = {"gene_symbol": symbol, "search_term": term, "articles": articles, "count": len(articles), "retrieval_url": retrieval_url}
        return retrieved_record("PubMed", f"https://pubmed.ncbi.nlm.nih.gov/?term={quote(term)}", data)
