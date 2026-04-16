import time
import json
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

import manifold
import estimator
import strategy

LOG_FILE = "bot_log.jsonl"
POSITIONS_FILE = "positions.json"
DRY_RUN = False  # ← Cambia a True para simular sin apostar real

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────

def log(entry):
    entry["timestamp"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(entry, ensure_ascii=False))
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

# ─────────────────────────────────────────────
# Position tracking (persisted in positions.json)
# ─────────────────────────────────────────────

def load_positions():
    """Load open positions from disk."""
    if os.path.exists(POSITIONS_FILE):
        with open(POSITIONS_FILE) as f:
            return json.load(f)
    return {}

def save_positions(positions):
    """Persist open positions to disk."""
    with open(POSITIONS_FILE, "w") as f:
        json.dump(positions, f, indent=2)

def add_position(positions, market_id, outcome, entry_prob, bet_amount):
    """Record a new open position."""
    positions[market_id] = {
        "outcome": outcome,
        "entry_prob": entry_prob,
        "bet_amount": bet_amount,
        "opened_at": datetime.now(timezone.utc).isoformat(),
    }

# ─────────────────────────────────────────────
# Position management (sell logic)
# ─────────────────────────────────────────────

def manage_positions(positions):
    """
    Check all open positions. Sell those that hit profit target,
    stop-loss, or are near expiry with a gain.
    Mutates and returns the updated positions dict.
    """
    if not positions:
        return positions

    to_remove = []

    for market_id, pos in list(positions.items()):
        try:
            market = manifold.get_market(market_id)
        except Exception as e:
            log({"event": "error", "step": "get_market_for_position",
                 "market_id": market_id, "error": str(e)})
            continue

        # Already resolved — remove from tracking
        if market.get("isResolved"):
            to_remove.append(market_id)
            log({
                "event": "position_resolved",
                "market_id": market_id,
                "resolution": market.get("resolution"),
                "question": market.get("question", "")[:60],
            })
            continue

        current_prob = market.get("probability", 0.5)
        entry_prob = pos["entry_prob"]
        outcome = pos["outcome"]

        # Days until market closes
        close_ms = market.get("closeTime")
        days_to_close = None
        if close_ms:
            close_dt = datetime.fromtimestamp(close_ms / 1000, tz=timezone.utc)
            days_to_close = max(0, (close_dt - datetime.now(timezone.utc)).days)

        do_sell, reason = strategy.should_sell(outcome, entry_prob, current_prob, days_to_close)

        log({
            "event": "position_check",
            "market_id": market_id,
            "question": market.get("question", "")[:60],
            "outcome": outcome,
            "entry_prob": round(entry_prob, 3),
            "current_prob": round(current_prob, 3),
            "days_to_close": days_to_close,
            "do_sell": do_sell,
            "reason": reason,
        })

        if do_sell:
            if not DRY_RUN:
                try:
                    result = manifold.sell_shares(market_id, outcome)
                    log({
                        "event": "sold",
                        "market_id": market_id,
                        "question": market.get("question", "")[:60],
                        "outcome": outcome,
                        "reason": reason,
                        "sale_result": result,
                    })
                    to_remove.append(market_id)
                except Exception as e:
                    log({"event": "error", "step": "sell_shares",
                         "market_id": market_id, "error": str(e)})
            else:
                log({"event": "dry_sell", "market_id": market_id,
                     "outcome": outcome, "reason": reason})
                to_remove.append(market_id)

        time.sleep(0.3)

    for market_id in to_remove:
        positions.pop(market_id, None)

    return positions

# ─────────────────────────────────────────────
# Main cycle
# ─────────────────────────────────────────────

def run_once():
    # 0. Load positions from last cycle
    positions = load_positions()

    # 1. Balance actual
    try:
        balance = manifold.get_my_balance()
    except Exception as e:
        log({"event": "error", "step": "get_balance", "error": str(e)})
        return

    log({"event": "start", "balance": balance, "open_positions": len(positions)})

    # 2. Manage existing positions (sell if profitable / stop-loss)
    positions = manage_positions(positions)
    save_positions(positions)

    # 3. Fetch markets
    try:
        markets = manifold.get_markets(limit=50)
    except Exception as e:
        log({"event": "error", "step": "get_markets", "error": str(e)})
        return

    # 4. Filter candidates
    candidates = strategy.filter_markets(markets)

    # Skip markets we're already in
    candidates = [m for m in candidates if m["id"] not in positions]

    log({"event": "filtered", "total": len(markets),
         "candidates": len(candidates), "already_in": len(positions)})

    bets_placed = 0

    for market in candidates[:10]:  # Max 10 por ciclo
        question = market.get("question", "")
        market_prob = market.get("probability", 0.5)
        market_id = market["id"]
        close_ms = market.get("closeTime")
        close_str = None
        if close_ms:
            close_str = datetime.fromtimestamp(close_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")

        # 5. Estimate with Claude Haiku
        estimation = estimator.estimate_probability(question, market_prob, close_str)

        log({
            "event": "estimation",
            "question": question[:80],
            "market_prob": round(market_prob, 3),
            "our_prob": estimation.get("probability"),
            "confidence": estimation.get("confidence"),
            "reasoning": estimation.get("reasoning", "")[:100],
        })

        # 6. Decide whether to bet
        do_bet, outcome, edge = strategy.should_bet(estimation, market_prob)

        if not do_bet:
            log({"event": "skip", "question": question[:60], "edge": round(edge, 3)})
            time.sleep(0.5)
            continue

        # 7. Kelly sizing
        bet_amount = strategy.kelly_bet(
            estimation["probability"], market_prob, balance, outcome
        )

        log({
            "event": "bet_decision",
            "question": question[:80],
            "outcome": outcome,
            "edge": round(edge, 3),
            "amount": bet_amount,
            "dry_run": DRY_RUN,
        })

        # 8. Execute (or simulate)
        if not DRY_RUN:
            try:
                result = manifold.place_bet(market_id, bet_amount, outcome)
                log({
                    "event": "bet_placed",
                    "bet_id": result.get("betId"),
                    "market_id": market_id,
                    "amount": bet_amount,
                    "outcome": outcome,
                })
                add_position(positions, market_id, outcome, market_prob, bet_amount)
                save_positions(positions)
                balance -= bet_amount
                bets_placed += 1
            except Exception as e:
                log({"event": "error", "step": "place_bet", "error": str(e)})
        else:
            add_position(positions, market_id, outcome, market_prob, bet_amount)
            save_positions(positions)
            bets_placed += 1

        time.sleep(1)

    log({"event": "cycle_done", "bets_placed": bets_placed,
         "open_positions": len(positions), "dry_run": DRY_RUN})

# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def main():
    INTERVAL_MINUTES = 15

    print(f"Bot iniciado — DRY_RUN={DRY_RUN}")
    print(f"  Intervalo: cada {INTERVAL_MINUTES} minutos")
    print(f"  Log: {LOG_FILE}  |  Posiciones: {POSITIONS_FILE}")
    print("  Ctrl+C para detener\n")

    while True:
        try:
            run_once()
        except KeyboardInterrupt:
            print("\nBot detenido.")
            break
        except Exception as e:
            log({"event": "error", "step": "run_once", "error": str(e)})

        print(f"\nEsperando {INTERVAL_MINUTES} min...\n")
        time.sleep(INTERVAL_MINUTES * 60)

if __name__ == "__main__":
    main()
