MIN_EDGE = 0.12          # Mínimo de diferencia entre tu prob y el mercado (12%)
MIN_CONFIDENCE = "medium" # No apostar en low confidence
MAX_BET_FRACTION = 0.05  # Máximo 5% del bankroll por apuesta
KELLY_FRACTION = 0.25    # Fractional Kelly (conservador)
MIN_BET = 10             # Mínimo de mana por apuesta
MAX_BET = 100            # Máximo de mana por apuesta
MIN_LIQUIDITY = 500      # Liquidez mínima en mana para evitar slippage excesivo

SELL_PROFIT_THRESHOLD = 0.15  # Vender cuando el mercado se movió 15pp a nuestro favor
STOP_LOSS_THRESHOLD = -0.20   # Vender si el mercado se movió 20pp en contra
MIN_DAYS_TO_CLOSE_SELL = 3    # Vender si el mercado cierra en ≤3 días y hay ganancia

CONFIDENCE_ORDER = {"low": 0, "medium": 1, "high": 2}

def kelly_bet(p_estimate, market_prob, bankroll, outcome):
    """
    Calculate fractional Kelly bet size.

    p_estimate: our estimated probability of YES
    market_prob: current market probability
    bankroll: current mana balance
    outcome: 'YES' or 'NO'
    """
    if outcome == "YES":
        p = p_estimate
        b = (1 - market_prob) / market_prob  # odds netas de YES
    else:
        p = 1 - p_estimate
        b = market_prob / (1 - market_prob)  # odds netas de NO

    q = 1 - p

    if b <= 0:
        return 0

    kelly = (p * b - q) / b

    if kelly <= 0:
        return 0

    fractional = kelly * KELLY_FRACTION
    bet = bankroll * fractional

    bet = max(MIN_BET, min(MAX_BET, bet))
    return round(bet)

def should_bet(estimation, market_prob):
    """
    Decide if we should bet based on edge and confidence.
    Returns (should_bet: bool, outcome: str, edge: float)
    """
    prob = estimation.get("probability")
    confidence = estimation.get("confidence", "low")

    if prob is None:
        return False, None, 0

    if CONFIDENCE_ORDER.get(confidence, 0) < CONFIDENCE_ORDER.get(MIN_CONFIDENCE, 1):
        return False, None, 0

    edge_yes = prob - market_prob
    edge_no = (1 - prob) - (1 - market_prob)  # = market_prob - prob

    if edge_yes >= MIN_EDGE:
        return True, "YES", edge_yes
    elif edge_no >= MIN_EDGE:
        return True, "NO", edge_no

    return False, None, max(abs(edge_yes), abs(edge_no))

def should_sell(outcome, entry_prob, current_prob, days_to_close=None):
    """
    Decide si vender una posición abierta.
    outcome: 'YES' o 'NO'
    entry_prob: probabilidad del mercado cuando entramos
    current_prob: probabilidad actual del mercado
    days_to_close: días hasta que cierra el mercado

    Returns (sell: bool, reason: str)
    """
    if outcome == "YES":
        profit_move = current_prob - entry_prob
    else:
        profit_move = entry_prob - current_prob  # NO sube cuando prob baja

    # Take profit
    if profit_move >= SELL_PROFIT_THRESHOLD:
        return True, f"take_profit ({profit_move:+.1%})"

    # Stop loss
    if profit_move <= STOP_LOSS_THRESHOLD:
        return True, f"stop_loss ({profit_move:+.1%})"

    # Cierre próximo con ganancia: asegurar profit
    if days_to_close is not None and days_to_close <= MIN_DAYS_TO_CLOSE_SELL and profit_move > 0:
        return True, f"close_soon_profit ({profit_move:+.1%})"

    return False, f"hold ({profit_move:+.1%})"

def filter_markets(markets):
    """
    Pre-filter markets before sending to LLM (save tokens).
    Removes markets that are too close to resolving or too illiquid.
    """
    from datetime import datetime, timezone
    filtered = []

    for m in markets:
        if "probability" not in m:
            continue

        prob = m["probability"]

        # Skip near-certain markets (already priced in)
        if prob < 0.05 or prob > 0.95:
            continue

        # Skip markets closing very soon (< 2 days)
        close_ms = m.get("closeTime")
        if close_ms:
            close_dt = datetime.fromtimestamp(close_ms / 1000, tz=timezone.utc)
            days_left = (close_dt - datetime.now(timezone.utc)).days
            if days_left < 2:
                continue

        # Skip illiquid markets (high slippage on entry AND exit)
        liquidity = m.get("totalLiquidity", 0)
        if liquidity < MIN_LIQUIDITY:
            continue

        filtered.append(m)

    return filtered
