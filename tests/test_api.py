from fastapi.testclient import TestClient
from app.main import app

def test_health():
 with TestClient(app) as c: assert c.get('/health').json()['status']=='ok'
def test_frontend_route():
 with TestClient(app) as c: assert c.get('/').status_code==200 and 'ClaimWise' in c.get('/').text
def test_version():
 with TestClient(app) as c: assert 'commit_sha' in c.get('/version').json()
def test_invalid_claim():
 with TestClient(app) as c: assert c.post('/claims/decide',json={'claim_id':'x'}).status_code==422
