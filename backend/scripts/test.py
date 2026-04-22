import json
import httpx

with open("alerts.json") as f:
    alerts = json.load(f)

for alert in alerts:
    r = httpx.post("http://127.0.0.1:8000/api/alerts", json=alert)
    print(r.json())