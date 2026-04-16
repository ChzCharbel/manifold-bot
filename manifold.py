import requests
import os

BASE_URL = "https://api.manifold.markets/v0"

def get_headers():
    return {"Authorization": f"Key {os.getenv('MANIFOLD_API_KEY')}"}

def get_me():
    """Get current user info (id, balance, etc.)."""
    r = requests.get(f"{BASE_URL}/me", headers=get_headers())
    r.raise_for_status()
    return r.json()

def get_my_balance():
    """Get current mana balance."""
    return get_me().get("balance", 0)

def get_markets(limit=100):
    """Fetch recent markets and filter to open binary markets."""
    from datetime import datetime, timezone
    params = {
        "limit": limit,
        "sort": "last-bet-time",
        "order": "desc",
    }
    r = requests.get(f"{BASE_URL}/markets", params=params)
    r.raise_for_status()
    markets = r.json()

    now_ms = datetime.now(timezone.utc).timestamp() * 1000

    filtered = [
        m for m in markets
        if m.get("outcomeType") == "BINARY"
        and not m.get("isResolved", False)
        and m.get("closeTime", now_ms + 1) > now_ms
        and "probability" in m
    ]
    return filtered

def get_market(market_id):
    """Get single market details."""
    r = requests.get(f"{BASE_URL}/market/{market_id}")
    r.raise_for_status()
    return r.json()

def place_bet(market_id, amount, outcome):
    """Place a bet. outcome = 'YES' or 'NO'."""
    payload = {
        "contractId": market_id,
        "amount": amount,
        "outcome": outcome,
    }
    r = requests.post(f"{BASE_URL}/bet", headers=get_headers(), json=payload)
    r.raise_for_status()
    return r.json()

def sell_shares(market_id, outcome, shares=None):
    """
    Sell shares in a market.
    outcome: 'YES' or 'NO'
    shares: number to sell (None = sell all)
    """
    payload = {"outcome": outcome}
    if shares is not None:
        payload["shares"] = shares
    r = requests.post(
        f"{BASE_URL}/market/{market_id}/sell",
        headers=get_headers(),
        json=payload
    )
    r.raise_for_status()
    return r.json()

def get_my_bets(limit=200):
    """Get recent bets placed by this bot account."""
    me = get_me()
    user_id = me["id"]
    r = requests.get(
        f"{BASE_URL}/bets",
        headers=get_headers(),
        params={"userId": user_id, "limit": limit}
    )
    r.raise_for_status()
    return r.json()
