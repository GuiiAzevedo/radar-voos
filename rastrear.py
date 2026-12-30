import json, os, sys, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KEY = os.environ.get("SERPAPI_KEY")
NTFY = os.environ.get("NTFY_TOPIC")
HOJE = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()


def ler(arquivo, padrao):
    try:
        with open(arquivo, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao


def buscar(r):
    q = {"engine": "google_flights", "departure_id": r["de"], "arrival_id": r["para"],
         "outbound_date": r["ida"], "type": "1" if r.get("volta") else "2",
         "currency": "BRL", "hl": "pt-br", "gl": "br", "api_key": KEY}
    if r.get("volta"):
        q["return_date"] = r["volta"]
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=90) as resp:
        d = json.load(resp)
    if d.get("error"):
        raise RuntimeError(d["error"])
    voos = [v for v in d.get("best_flights", []) + d.get("other_flights", []) if v.get("price")]
    if not voos:
        return None
    v = min(voos, key=lambda x: x["price"])
    return {"data": HOJE, "preco": v["price"], "cia": v["flights"][0].get("airline", ""),
            "faixa": d.get("price_insights", {}).get("typical_price_range")}


def avisar(texto):
    if NTFY:
        req = urllib.request.Request("https://ntfy.sh/" + NTFY, data=texto.encode(),
                                     headers={"Title": "Radar de Voos"})
        urllib.request.urlopen(req, timeout=30)


def main():
    if not KEY:
        sys.exit("Falta o secret SERPAPI_KEY")
    hist = ler("historico.json", {})
    falhas = 0
    ativas = [r for r in ler("rotas.json", []) if r["ida"] >= HOJE]
    for r in ativas[:8]:
        chave = "|".join([r["de"], r["para"], r["ida"], r.get("volta") or ""])
        try:
            item = buscar(r)
            if not item:
                print(chave, "sem resultados")
                continue
            h = [x for x in hist.get(chave, []) if x["data"] != HOJE]
            hist[chave] = (h + [item])[-180:]
            print(chave, item["preco"])
            if r.get("alvo") and item["preco"] <= r["alvo"]:
                avisar(f"{r['de']} > {r['para']} {r['ida']}: R$ {item['preco']} (alvo R$ {r['alvo']})")
        except Exception as e:
            falhas += 1
            print(chave, "erro:", str(e).replace(KEY, "***"))
    with open("historico.json", "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=1)
    if falhas:
        sys.exit(1)


if __name__ == "__main__":
    main()
