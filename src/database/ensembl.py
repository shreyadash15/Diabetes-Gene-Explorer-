"""Ensembl REST lookup and sequence client."""

from __future__ import annotations

from typing import Any

from .common import DatabaseError, RateLimitedClient, RetrievedRecord, retrieved_record

BASE_URL = "https://rest.ensembl.org"


class EnsemblService:
    """Look up human genes, transcripts, and sequence by Ensembl stable ID."""

    def __init__(self, client: RateLimitedClient | None = None) -> None:
        self.client = client or RateLimitedClient(min_interval=0.05)

    def get_gene_by_symbol(self, symbol: str) -> RetrievedRecord:
        symbol = symbol.strip().upper()
        url = f"{BASE_URL}/lookup/symbol/homo_sapiens/{symbol}"
        payload = self.client.get_json(url, params={"expand": 1}, headers={"Content-Type": "application/json"})
        if not isinstance(payload, dict) or payload.get("object_type") != "Gene" or not payload.get("id"):
            raise DatabaseError(f"Ensembl did not return a valid human gene for {symbol}.")
        if payload.get("species", "homo_sapiens").replace("_", " ").casefold() != "homo sapiens":
            raise DatabaseError("Ensembl returned a record from an unexpected species.")
        transcripts = payload.get("Transcript", [])
        if not isinstance(transcripts, list):
            raise DatabaseError("Ensembl transcript data had an unexpected structure.")
        normalized = {
            "gene_id": payload["id"], "symbol": symbol, "organism": "Homo sapiens",
            "chromosome": payload.get("seq_region_name"), "start": payload.get("start"),
            "end": payload.get("end"), "strand": payload.get("strand"),
            "biotype": payload.get("biotype"),
            "transcripts": [
                {"transcript_id": tx.get("id"), "is_canonical": tx.get("is_canonical") == 1,
                 "biotype": tx.get("biotype"), "translation_id": (tx.get("Translation") or {}).get("id")}
                for tx in transcripts if isinstance(tx, dict) and tx.get("id")
            ],
            "record_url": f"https://www.ensembl.org/Homo_sapiens/Gene/Summary?g={payload['id']}",
            "retrieval_url": url,
        }
        return retrieved_record("Ensembl", normalized["record_url"], normalized)

    def get_sequence(self, stable_id: str, sequence_type: str = "cds") -> RetrievedRecord:
        if sequence_type not in {"genomic", "cdna", "cds", "protein"}:
            raise ValueError("Sequence type must be genomic, cdna, cds, or protein.")
        url = f"{BASE_URL}/sequence/id/{stable_id}"
        response = self.client.request(
            "GET", url, params={"type": sequence_type},
            headers={"Content-Type": "text/plain", "Accept": "text/plain"},
        )
        sequence = "".join(response.text.split()).upper()
        allowed = set("ACGTRYSWKMBDHVN") if sequence_type != "protein" else set("ACDEFGHIKLMNPQRSTVWYBJXZUO")
        if not sequence or any(residue not in allowed for residue in sequence):
            raise DatabaseError(f"Ensembl returned an invalid {sequence_type} sequence for {stable_id}.")
        data: dict[str, Any] = {"stable_id": stable_id, "sequence_type": sequence_type, "sequence": sequence, "length": len(sequence), "retrieval_url": url}
        return retrieved_record("Ensembl", f"https://www.ensembl.org/id/{stable_id}", data)
