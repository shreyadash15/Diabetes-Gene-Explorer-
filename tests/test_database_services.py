"""Unit tests for database clients using small mocked API responses."""

from __future__ import annotations

import pytest

from src.database.clinvar import ClinVarService
from src.database.common import DatabaseError, RateLimitedClient
from src.database.ensembl import EnsemblService
from src.database.gwas import GWASCatalogService
from src.database.ncbi import NCBIGeneService
from src.database.opentargets import OpenTargetsService
from src.database.uniprot import UniProtService


class FakeResponse:
    def __init__(self, payload=None, text="", content=None):
        self._payload = payload
        self.text = text
        self.content = content if content is not None else text.encode()

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get_json(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return self.responses.pop(0)

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        response = self.responses.pop(0)
        return response if isinstance(response, FakeResponse) else FakeResponse(payload=response)


def test_rate_limited_client_reports_http_errors():
    # Use an injected session with a deterministic transport.
    import requests
    from requests.adapters import BaseAdapter

    class ErrorAdapter(BaseAdapter):
        def send(self, request, **kwargs):
            response = requests.Response()
            response.status_code = 503
            response.url = request.url
            response.request = request
            return response

        def close(self):
            pass

    session = requests.Session()
    session.mount("https://", ErrorAdapter())
    client = RateLimitedClient(session=session)
    with pytest.raises(DatabaseError, match="request failed"):
        client.get_json("https://example.org/data")


def test_ncbi_gene_normalizes_search_and_xml_record():
    xml = """<Entrezgene-Set><Entrezgene><Entrezgene_gene><Gene-ref>
    <Gene-ref_locus>GCK</Gene-ref_locus><Gene-ref_desc>glucokinase</Gene-ref_desc>
    </Gene-ref></Entrezgene_gene><Entrezgene_source><BioSource><BioSource_org>
    <Org-ref><Org-ref_taxname>Homo sapiens</Org-ref_taxname></Org-ref>
    </BioSource_org></BioSource></Entrezgene_source><Entrezgene_summary>Glucose phosphorylation.</Entrezgene_summary>
    </Entrezgene></Entrezgene-Set>"""
    client = FakeClient([
        {"esearchresult": {"idlist": ["2645"]}},
        FakeResponse(text=xml),
    ])
    result = NCBIGeneService(client).get_gene("gck")
    assert result.data["gene_id"] == "2645"
    assert result.data["symbol"] == "GCK"
    assert result.data["organism"] == "Homo sapiens"
    assert result.data["description"] == "Glucose phosphorylation."
    assert "retrieved_at" in result.__dataclass_fields__


def test_ncbi_empty_search_is_clear():
    with pytest.raises(DatabaseError, match="no human record"):
        NCBIGeneService(FakeClient([{"esearchresult": {"idlist": []}}])).get_gene("ZZZ")


def test_ensembl_validates_species_and_normalizes_transcripts():
    payload = {
        "id": "ENSG00000106633", "object_type": "Gene", "species": "homo_sapiens",
        "seq_region_name": "7", "start": 44140000, "end": 44160000, "strand": 1,
        "Transcript": [{"id": "ENST00000296896", "is_canonical": 1, "biotype": "protein_coding", "Translation": {"id": "ENSP00000296896"}}],
    }
    result = EnsemblService(FakeClient([payload])).get_gene_by_symbol("INSR")
    assert result.data["gene_id"].startswith("ENSG")
    assert result.data["transcripts"][0]["is_canonical"] is True


def test_ensembl_sequence_strips_whitespace_and_tracks_type():
    result = EnsemblService(FakeClient([FakeResponse(text="atg\nccn\n")])).get_sequence("ENST1", "cds")
    assert result.data["sequence"] == "ATGCCN"
    assert result.data["sequence_type"] == "cds"
    with pytest.raises(DatabaseError, match="invalid cds sequence"):
        EnsemblService(FakeClient([FakeResponse(text="not-a-sequence")])).get_sequence("ENST1", "cds")


def test_uniprot_falls_back_to_unreviewed_and_checks_taxon_and_gene():
    entry = {
        "primaryAccession": "Q9Y6K9", "genes": [{"geneName": {"value": "GCK"}}],
        "organism": {"scientificName": "Homo sapiens", "taxonId": 9606},
        "sequence": {"value": "MABCDE", "length": 6}, "proteinDescription": {"recommendedName": {"fullName": {"value": "Glucokinase"}}},
        "comments": [],
    }
    client = FakeClient([{"results": []}, {"results": [entry]}])
    result = UniProtService(client).get_protein("GCK")
    assert result.data["accession"] == "Q9Y6K9"
    assert result.data["reviewed"] is False
    assert result.data["sequence"] == "MABCDE"


def test_gwas_catalog_keeps_raw_association_payload():
    row = {"p_value": "1e-8", "trait": {"trait": "type 2 diabetes"}}
    result = GWASCatalogService(FakeClient([{"content": [row], "totalElements": 1}])).get_gene_associations("TCF7L2")
    assert result.data["associations"] == [row]
    assert result.data["count"] == 1


def test_gwas_catalog_rejects_unexpected_response():
    with pytest.raises(DatabaseError, match="association list"):
        GWASCatalogService(FakeClient([{"unexpected": []}])).get_gene_associations("INS")


def test_gwas_catalog_reads_v2_pagination_metadata():
    payload = {"_embedded": {"associations": [{"association_id": 42}]}, "page": {"number": 1, "size": 1, "totalElements": 25, "totalPages": 25}, "_links": {"next": {"href": "https://example.org/next"}}}
    result = GWASCatalogService(FakeClient([payload])).get_gene_associations("GCK", size=1, page=1)
    assert result.data["count"] == 25
    assert result.data["total_pages"] == 25
    assert result.data["next_url"] == "https://example.org/next"


def test_gwas_catalog_get_study_normalizes_source_record():
    payload = {"accession_id": "GCST123", "initial_sample_size": "3,000 European ancestry individuals", "discovery_ancestry": ["European"]}
    result = GWASCatalogService(FakeClient([payload])).get_study("GCST123")
    assert result.data["initial_sample_size"].startswith("3,000")


def test_pubmed_diabetes_literature_search_returns_real_record_fields():
    summaries = {"result": {"uids": ["123456"], "123456": {"title": "Study of a diabetes gene", "fulljournalname": "Example Journal", "pubdate": "2024 Jan", "authors": [{"name": "A Researcher"}]}}}
    client = FakeClient([{"esearchresult": {"idlist": ["123456"]}}, summaries])
    result = NCBIGeneService(client).search_diabetes_literature("GCK")
    assert result.data["articles"][0]["title"] == "Study of a diabetes gene"
    assert result.data["articles"][0]["record_url"].endswith("/123456/")


def test_open_targets_resolves_exact_symbol_and_associations():
    client = FakeClient([
        {"data": {"search": {"hits": [{"id": "ENSG00000148737", "entity": "target", "name": "INS"}]}}},
        {"data": {"target": {"id": "ENSG00000148737", "approvedSymbol": "INS", "associatedDiseases": {"count": 1, "rows": [{"disease": {"id": "MONDO:0005148", "name": "diabetes mellitus"}, "score": 0.8, "datasourceScores": []}]}}}},
    ])
    result = OpenTargetsService(client).get_gene_associations("INS")
    assert result.data["target_id"] == "ENSG00000148737"
    assert result.data["count"] == 1
    assert client.calls[0][0] == "POST"


def test_open_targets_surfaces_graphql_errors():
    client = FakeClient([{"errors": [{"message": "bad query"}]}])
    with pytest.raises(DatabaseError, match="bad query"):
        OpenTargetsService(client).get_gene_associations("INS")


def test_clinvar_returns_empty_when_no_records():
    result = ClinVarService(FakeClient([{"esearchresult": {"idlist": []}}])).get_gene_variants("IRS1")
    assert result.data["variants"] == []
    assert result.data["count"] == 0


def test_clinvar_normalizes_variant_summary():
    payload = {"result": {"uids": ["123"], "123": {"accession": "VCV000000123", "title": "Example variant", "clinical_significance": {"description": "Uncertain significance"}, "trait_set": [], "review_status": "criteria provided"}}}
    client = FakeClient([{"esearchresult": {"idlist": ["123"]}}, payload])
    result = ClinVarService(client).get_gene_variants("GCK")
    assert result.data["variants"][0]["accession"] == "VCV000000123"


def test_clinvar_current_germline_classification_fields_are_normalized():
    payload = {"result": {"uids": ["123"], "123": {
        "accession": "VCV005039219", "title": "HNF1A variant",
        "germline_classification": {"description": "Uncertain significance", "review_status": "criteria provided, single submitter", "trait_set": [{"trait_name": "MODY"}]},
        "variation_set": [{"variation_name": "HNF1A variant", "variation_loc": [{"status": "current", "assembly_name": "GRCh38", "chr": "12", "start": "120", "stop": "120"}]}],
        "molecular_consequence_list": ["missense variant"], "protein_change": "G296R",
    }}}
    result = ClinVarService(FakeClient([{"esearchresult": {"idlist": ["123"]}}, payload])).get_gene_variants("HNF1A")
    row = result.data["variants"][0]
    assert row["clinical_significance"] == "Uncertain significance"
    assert row["review_status"] == "criteria provided, single submitter"
    assert row["conditions"] == ["MODY"]
    assert row["locations"][0]["assembly_name"] == "GRCh38"

