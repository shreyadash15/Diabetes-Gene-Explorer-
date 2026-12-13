"""GWAS Catalog REST API v2 client."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, retrieved_record

BASE_URL = "https://www.ebi.ac.uk/gwas/rest/api/v2"


class GWASCatalogService:
    """Retrieve Catalog associations mapped to a gene using documented v2 filters."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.65)

    def get_gene_associations(self, symbol: str, *, size: int = 100, page: int = 0) -> RetrievedRecord:
        if not 1 <= size <= 100 or page < 0:
            raise ValueError("GWAS Catalog page must be non-negative and page size between 1 and 100.")
        symbol = symbol.strip().upper()
        url = f"{BASE_URL}/associations"
        query_params = {"mapped_gene": symbol, "extended_geneset": "false", "page": page, "size": size}
        payload = self.client.get_json(url, params=query_params)
        if not isinstance(payload, dict):
            raise DatabaseError("GWAS Catalog returned an unexpected response.")
        rows = payload.get("content")
        if rows is None and isinstance(payload.get("_embedded"), dict):
            rows = payload["_embedded"].get("associations")
        if rows is None:
            rows = payload.get("associations")
        if not isinstance(rows, list):
            raise DatabaseError("GWAS Catalog v2 association response did not contain an association list.")
        # Keep raw source records intact: Catalog response fields evolve and are source evidence.
        page_info = payload.get("page") or {}
        data: dict[str, Any] = {
            "gene_symbol": symbol, "associations": rows,
            "count": page_info.get("totalElements", payload.get("totalElements", payload.get("count", len(rows)))),
            "page_size": size, "page": page_info.get("number", page),
            "total_pages": page_info.get("totalPages"),
            "next_url": (payload.get("_links") or {}).get("next", {}).get("href"),
            "retrieval_url": f"{url}?{urlencode(query_params)}",
        }
        return retrieved_record("GWAS Catalog", data["retrieval_url"], data)


    def get_study(self, accession_id: str) -> RetrievedRecord:
        """Retrieve study sample and ancestry details for an association record."""

        if not accession_id.startswith("GCST"):
            raise ValueError("GWAS Catalog study accession must start with GCST.")
        url = f"{BASE_URL}/studies/{accession_id}"
        payload = self.client.get_json(url)
        if not isinstance(payload, dict) or payload.get("accession_id") != accession_id:
            raise DatabaseError(f"GWAS Catalog returned no valid study record for {accession_id}.")
        return retrieved_record("GWAS Catalog", url, payload)
