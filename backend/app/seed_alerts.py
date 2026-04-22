# seed_alerts.py
import json
import time
import httpx

print("🚀 Seeding alerts to Incident Management System")
print("=" * 50)

with open("alerts.json") as f:
    alerts = json.load(f)

for i, alert in enumerate(alerts, 1):
    print(f"\n📤 Sending alert {i}/{len(alerts)}: {alert['service']}")
    print(f"   Message: {alert['message'][:50]}...")
    
    try:
        r = httpx.post("http://127.0.0.1:8000/api/alerts", json=alert, timeout=10)
        result = r.json()
        print(f"   ✅ Alert ID: {result.get('alert_id')} - {result.get('ok', 'OK')}")
        
        # Small delay to make it look nice
        time.sleep(0.5)
        
    except Exception as e:
        print(f"   ❌ Failed: {e}")

print("\n" + "=" * 50)
print("✅ All alerts sent!")
print("📊 Check http://localhost:5173 for the dashboard")
print("\n💡 Expected behavior:")
print("   • Infra alerts (api-gateway, db-primary, k8s, redis) should auto-remediate")
print("   • DB alerts with 'db' in name will escalate after 15s")
print("   • App alerts (checkout, payment, search) will need manual resolution")
print("   • Duplicate alerts will be grouped together")