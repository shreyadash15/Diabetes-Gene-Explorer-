"""ClinVar E-utilities client for gene-related variant evidence."""

from __future__ import annotations

from typing import Any

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, ncbi_params, retrieved_record
from .ncbi import EUTILS


class ClinVarService:
    """Retrieve ClinVar variant summaries linked to a human gene symbol."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.34)

    def get_gene_variants(self, symbol: str, *, retmax: int = 100) -> RetrievedRecord:
        symbol = symbol.strip().upper()
        if not 1 <= retmax <= 500:
            raise ValueError("ClinVar result count must be between 1 and 500.")
        search_url = f"{EUTILS}/esearch.fcgi"
        search = self.client.get_json(search_url, params={
            "db": "clinvar", "term": f'{symbol}[gene] AND "Homo sapiens"[orgn]',
            "retmode": "json", "retmax": retmax, **ncbi_params(),
        })
        try:
            ids = search["esearchresult"]["idlist"]
        except (TypeError, KeyError) as exc:
            raise DatabaseError("ClinVar search response had an unexpected structure.") from exc
        if not ids:
            data: dict[str, Any] = {"gene_symbol": symbol, "variants": [], "count": 0}
            return retrieved_record("ClinVar", f"{EUTILS}/esearch.fcgi", data)
        summary_url = f"{EUTILS}/esummary.fcgi"
        payload = self.client.get_json(summary_url, params={"db": "clinvar", "id": ",".join(ids), "retmode": "json", **ncbi_params()})
        result = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(result, dict) or not isinstance(result.get("uids"), list):
            raise DatabaseError("ClinVar returned an unexpected summary response.")
        variants = []
        for uid in result["uids"]:
            item = result.get(str(uid))
            if not isinstance(item, dict):
                continue
            classification = item.get("germline_classification") or item.get("clinical_significance") or {}
            trait_set = classification.get("trait_set") or item.get("trait_set") or []
            conditions = [
                trait.get("trait_name") or trait.get("trait") or trait.get("name")
                if isinstance(trait, dict) else str(trait)
                for trait in trait_set
            ]
            variation = (item.get("variation_set") or [{}])[0]
            current_locations = [
                {key: location.get(key) for key in ("assembly_name", "chr", "start", "stop", "band") if location.get(key)}
                for location in variation.get("variation_loc", [])
                if location.get("status") == "current"
            ]
            accession = item.get("accession")
            variants.append({
                "uid": str(uid), "accession": accession,
                "title": item.get("title") or variation.get("variation_name"),
                "variant_type": item.get("obj_type") or variation.get("variant_type"),
                "clinical_significance": classification.get("description"),
                "conditions": conditions,
                "review_status": classification.get("review_status"),
                "molecular_consequences": item.get("molecular_consequence_list", []),
                "protein_change": item.get("protein_change"),
                "locations": current_locations,
                "record_url": f"https://www.ncbi.nlm.nih.gov/clinvar/{accession}" if accession else None,
            })
        data = {"gene_symbol": symbol, "variants": variants, "count": len(variants)}
        data["retrieval_url"] = summary_url
        return retrieved_record("ClinVar", f"https://www.ncbi.nlm.nih.gov/clinvar/?term={symbol}%5Bgene%5D", data)
