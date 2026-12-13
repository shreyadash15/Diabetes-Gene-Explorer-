"""Open Targets Platform GraphQL client."""

from __future__ import annotations

from typing import Any

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, retrieved_record

GRAPHQL_URL = "https://api.platform.opentargets.org/graphql"


class OpenTargetsService:
    """Resolve a target by approved symbol and retrieve its associated diseases."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.1)

    def _graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        response = self.client.request("POST", GRAPHQL_URL, json={"query": query, "variables": variables})
        try:
            payload = response.json()
        except ValueError as exc:
            raise DatabaseError("Open Targets returned invalid JSON.") from exc
        if not isinstance(payload, dict):
            raise DatabaseError("Open Targets returned an unexpected GraphQL response.")
        if payload.get("errors"):
            raise DatabaseError(f"Open Targets GraphQL error: {payload['errors'][0].get('message', 'unknown error')}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise DatabaseError("Open Targets response did not contain GraphQL data.")
        return data

    def get_gene_associations(self, symbol: str, *, page_size: int = 100) -> RetrievedRecord:
        symbol = symbol.strip().upper()
        search_query = """
        query FindTarget($queryString: String!, $entityNames: [String!]!) {
          search(queryString: $queryString, entityNames: $entityNames) {
            hits { id name entity }
          }
        }
        """
        search_data = self._graphql(search_query, {"queryString": symbol, "entityNames": ["target"]})
        hits = (search_data.get("search") or {}).get("hits", [])
        target = next((hit for hit in hits if hit.get("entity") == "target" and hit.get("name", "").upper() == symbol and str(hit.get("id", "")).startswith("ENSG")), None)
        if target is None:
            raise DatabaseError(f"Open Targets has no exact target match for {symbol}.")
        assoc_query = """
        query TargetDiseases($ensemblId: String!, $page: Page!) {
          target(ensemblId: $ensemblId) {
            id approvedSymbol
            associatedDiseases(page: $page) {
              count rows {
                disease { id name }
                score datasourceScores { id score }
              }
            }
          }
        }
        """
        assoc_data = self._graphql(assoc_query, {"ensemblId": target["id"], "page": {"index": 0, "size": page_size}})
        record = assoc_data.get("target")
        if not isinstance(record, dict) or record.get("id") != target["id"]:
            raise DatabaseError("Open Targets did not return a target record for the resolved gene.")
        assoc = record.get("associatedDiseases") or {}
        rows = assoc.get("rows")
        if not isinstance(rows, list):
            raise DatabaseError("Open Targets association response did not contain rows.")
        data: dict[str, Any] = {"target_id": record["id"], "gene_symbol": record.get("approvedSymbol"), "associations": rows, "count": assoc.get("count", len(rows)), "record_url": f"https://platform.opentargets.org/target/{record['id']}/associations"}
        return retrieved_record("Open Targets", data["record_url"], data)
