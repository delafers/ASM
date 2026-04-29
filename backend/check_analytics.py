import urllib.request, json

login_req = urllib.request.Request(
    "http://localhost:8000/api/v1/auth/login",
    data=b"username=vinodel2001%40mail.ru&password=Alpine12",
    headers={"Content-Type": "application/x-www-form-urlencoded"},
)
token = json.loads(urllib.request.urlopen(login_req).read())["access_token"]

req = urllib.request.Request(
    "http://localhost:8000/api/v1/analytics/processes/3c0a3e1b-e51d-43c2-bdef-009f741def30/funnel",
    headers={"Authorization": f"Bearer {token}"},
)
r = json.loads(urllib.request.urlopen(req).read())

print(f"P1={r['P1']}%  P2={r['P2']}%  a1={r['a1']}  a2={r['a2']}%")
print(f"Субъектов: {r['total_subjects']}, этапов: {r['n_stages']}")
print(f"Узкое место: {r['bottleneck_stage_name']} ({r['bottleneck_efficiency_pct']}%)")
print()
for s in r["stages"]:
    conv = f"  конв. {s['conversion_from_prev_pct']}%" if s["conversion_from_prev_pct"] else ""
    print(f"  [{s['order_index']}] {s['stage_name']:<45} {s['efficiency_pct']:6.2f}%{conv}")
