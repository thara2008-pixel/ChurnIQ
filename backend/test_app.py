from app import create_app
import ml

def test_flow(tmp_path):
    c = create_app(f"sqlite:///{tmp_path}/t.db", "test-secret-0123456789").test_client()
    assert c.get("/api/stats").status_code == 401
    who = {"email": "a@b.co", "password": "password123"}
    h = {"Authorization": "Bearer " + c.post("/api/register", json=who).json["token"]}
    assert c.post("/api/register", json=who).status_code == 403
    assert c.post("/api/login", json={**who, "password": "wrongpass1"}).status_code == 401
    d = {k: v[0] for k, v in ml.CATS.items()} | {"code": "T-1", "tenure": 2, "MonthlyCharges": 70, "TotalCharges": 140}
    r = c.post("/api/customers", json=d, headers=h)
    assert r.status_code == 201 and 0 <= r.json["probability"] <= 1
    cid = r.json["id"]
    assert c.post("/api/customers", json=d, headers=h).status_code == 409
    assert c.post("/api/predict", json={**d, "tenure": -1}, headers=h).status_code == 400
    assert c.put(f"/api/customers/{cid}", json={**d, "tenure": 60}, headers=h).status_code == 200
    assert c.get("/api/customers?search=T-&sort=tenure", headers=h).json["items"][0]["tenure"] == 60
    assert c.get("/api/stats", headers=h).json["total"] == 1
    assert "T-1" in c.get("/api/report.csv", headers=h).text
    assert c.delete(f"/api/customers/{cid}", headers=h).status_code == 200
