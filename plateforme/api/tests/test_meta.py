def test_sante(client):
    r = client.get("/api/v1/sante")
    assert r.status_code == 200
    assert r.json() == {"statut": "ok", "base": "ok", "version_modele": "1.0"}
