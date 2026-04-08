from uuid import uuid4

def test_health(client_no_population):
    r = client_no_population.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_root_links(client_no_population):
    r = client_no_population.get("/")
    assert r.status_code == 200
    assert "Demo UI" in r.text
    assert "/ui/" in r.text


def test_demo_ui_index(client_no_population):
    r = client_no_population.get("/ui/")
    assert r.status_code == 200
    assert "Nexus prototype" in r.text or "classify" in r.text
    assert "POST /v1/classify" in r.text or "/v1/classify" in r.text


def test_classify_v1(client_no_population):
    body = {
        "variant": {
            "variant_id": "GRCh38:1:100:A:G",
            "assembly": "GRCh38",
            "gene_symbol": "GENE1",
            "chrom": "1",
            "pos": 100,
            "ref": "A",
            "alt": "G",
        },
        "hpo_terms": [],
        "context": "germline_hereditary",
        "request_id": str(uuid4()),
    }
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    data = r.json()
    assert "bundle" in data and "fusion" in data
    assert data["fusion"]["calibration_version"] == "v0"
