"""
sync_positions.py
-----------------
Reconstruye positions.json desde tus bets existentes en Manifold.
Corre esto UNA VEZ para importar apuestas previas al bot.

Uso:
    python sync_positions.py
"""

import json
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

import manifold

POSITIONS_FILE = "positions.json"

def sync():
    print("Obteniendo tus bets desde Manifold...")
    bets = manifold.get_my_bets(limit=500)
    print(f"  {len(bets)} bets descargadas")

    # Agrupa shares por mercado y outcome, ignorando ventas y redemptions
    shares_by_market = {}
    for bet in bets:
        if bet.get("isRedemption"):
            continue

        cid = bet.get("contractId")
        if not cid:
            continue

        outcome = bet.get("outcome")  # "YES" or "NO"
        shares = bet.get("shares", 0)
        amount = bet.get("amount", 0)
        prob_before = bet.get("probBefore", 0.5)
        is_sold = bet.get("isSold", False)

        if cid not in shares_by_market:
            shares_by_market[cid] = {
                "YES": {"shares": 0, "total_amount": 0, "probs": []},
                "NO":  {"shares": 0, "total_amount": 0, "probs": []},
            }

        if is_sold:
            # Bet fue vendida — reduce shares
            shares_by_market[cid][outcome]["shares"] -= shares
        else:
            shares_by_market[cid][outcome]["shares"] += shares
            shares_by_market[cid][outcome]["total_amount"] += amount
            shares_by_market[cid][outcome]["probs"].append(prob_before)

    # Determina posición neta por mercado
    print("\nRevisando mercados con posición abierta...")
    positions = {}
    skipped = 0

    for cid, sides in shares_by_market.items():
        yes_shares = sides["YES"]["shares"]
        no_shares = sides["NO"]["shares"]

        # Umbral mínimo para considerar que hay posición abierta
        if yes_shares < 1 and no_shares < 1:
            skipped += 1
            continue

        # Determina lado dominante
        if yes_shares >= no_shares:
            outcome = "YES"
            net_shares = yes_shares
            probs = sides["YES"]["probs"]
            amount = sides["YES"]["total_amount"]
        else:
            outcome = "NO"
            net_shares = no_shares
            probs = sides["NO"]["probs"]
            amount = sides["NO"]["total_amount"]

        # Precio de entrada promedio
        entry_prob = sum(probs) / len(probs) if probs else 0.5

        # Verifica que el mercado siga abierto
        try:
            market = manifold.get_market(cid)
        except Exception as e:
            print(f"  [skip] {cid}: error al obtener mercado — {e}")
            continue

        if market.get("isResolved"):
            print(f"  [resolved] {market.get('question','')[:60]}")
            continue

        now_ms = datetime.now(timezone.utc).timestamp() * 1000
        if market.get("closeTime", now_ms + 1) <= now_ms:
            print(f"  [closed]   {market.get('question','')[:60]}")
            continue

        positions[cid] = {
            "outcome": outcome,
            "entry_prob": round(entry_prob, 4),
            "bet_amount": round(amount, 2),
            "net_shares": round(net_shares, 4),
            "opened_at": "imported",
            "question": market.get("question", "")[:80],
            "current_prob": round(market.get("probability", 0.5), 4),
        }

        print(f"  [open] {outcome:3s} @ {entry_prob:.0%} → now {market.get('probability',0):.0%}  | {market.get('question','')[:60]}")

    # Merge con positions.json existente (no sobreescribe entradas manuales)
    existing = {}
    if os.path.exists(POSITIONS_FILE):
        with open(POSITIONS_FILE) as f:
            existing = json.load(f)
        print(f"\nPositions.json existente tiene {len(existing)} entradas — haciendo merge.")

    merged = {**positions, **existing}  # existing tiene prioridad

    with open(POSITIONS_FILE, "w") as f:
        json.dump(merged, f, indent=2)

    print(f"\nListo. {len(merged)} posiciones guardadas en {POSITIONS_FILE}")
    print(f"  ({len(positions)} importadas, {len(existing)} ya existían, {skipped} cerradas/vacías ignoradas)")

if __name__ == "__main__":
    sync()
