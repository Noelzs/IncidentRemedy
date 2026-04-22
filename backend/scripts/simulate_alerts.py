import json
import time
import httpx

with open("alerts.json") as f:
    alerts = json.load(f)

print(f"🚀 Sending {len(alerts)} alerts with staggered timing...\n")

for i, alert in enumerate(alerts, 1):
    r = httpx.post("http://127.0.0.1:8000/api/alerts", json=alert)
    result = r.json()
    print(f"  [{i:2d}] Alert #{result.get('alert_id')} | {alert['service']} | {alert.get('title', 'N/A')}")
    time.sleep(3)  # 3 second gap between alerts
    
print(f"\n✅ All {len(alerts)} alerts sent!")