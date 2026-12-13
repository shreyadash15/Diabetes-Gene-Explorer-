"""UniProtKB gene-to-protein mapping and retrieval."""

from __future__ import annotations

from typing import Any

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, retrieved_record

BASE_URL = "https://rest.uniprot.org/uniprotkb/search"


class UniProtService:
    """Find exact human gene matches, preferring reviewed UniProtKB entries."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.1)

    def get_protein(self, symbol: str) -> RetrievedRecord:
        symbol = symbol.strip().upper()
        params = {
            "query": f"(gene_exact:{symbol}) AND (organism_id:9606)",
            "format": "json", "size": 100,
            "fields": "accession,protein_name,gene_names,organism_name,organism_id,sequence,cc_function,ft_helix,ft_strand",
        }
        payload = self.client.get_json(BASE_URL, params={**params, "query": f"({params['query']}) AND (reviewed:true)"})
        results = payload.get("results") if isinstance(payload, dict) else None
        reviewed = True
        if not isinstance(results, list):
            raise DatabaseError("UniProt returned an unexpected search response.")
        if not results:
            payload = self.client.get_json(BASE_URL, params=params)
            results = payload.get("results") if isinstance(payload, dict) else None
            reviewed = False
        if not isinstance(results, list):
            raise DatabaseError("UniProt returned an unexpected search response.")

        candidates: list[dict[str, Any]] = []
        for entry in results:
            if not isinstance(entry, dict):
                continue
            genes = entry.get("genes", [])
            names = {str(item.get("geneName", {}).get("value", "")).upper() for item in genes if isinstance(item, dict)}
            organism = entry.get("organism", {})
            if symbol not in names or organism.get("taxonId") != 9606:
                continue
            candidates.append(entry)
        if not candidates:
            raise DatabaseError(f"UniProt has no exact human protein entry for {symbol}.")
        # Search order from the API is retained; prefer a full sequence if multiple isoforms are returned.
        entry = next((item for item in candidates if (item.get("sequence") or {}).get("value")), candidates[0])
        seq = entry.get("sequence") or {}
        protein = entry.get("proteinDescription") or {}
        recommended = protein.get("recommendedName") or {}
        full_name = (recommended.get("fullName") or {}).get("value")
        if not full_name:
            full_name = (((protein.get("submissionNames") or [{}])[0]).get("fullName") or {}).get("value")
        data = {
            "accession": entry.get("primaryAccession"), "protein_name": full_name,
            "sequence": seq.get("value"), "length": seq.get("length"),
            "organism": (entry.get("organism") or {}).get("scientificName"),
            "taxon_id": (entry.get("organism") or {}).get("taxonId"),
            "reviewed": reviewed, "entry_type": "Swiss-Prot reviewed" if reviewed else "TrEMBL unreviewed",
            "function_comments": [
                comment.get("texts", [{}])[0].get("value")
                for comment in entry.get("comments", [])
                if comment.get("commentType") == "FUNCTION" and comment.get("texts")
            ],
            "record_url": f"https://www.uniprot.org/uniprotkb/{entry.get('primaryAccession')}" if entry.get("primaryAccession") else None,
            "retrieval_url": BASE_URL,
        }
        if not data["accession"] or not data["sequence"]:
            raise DatabaseError("The matched UniProt entry did not include an accession and protein sequence.")
        return retrieved_record("UniProtKB", data["record_url"] or BASE_URL, data)
