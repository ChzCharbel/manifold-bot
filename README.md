# Manifold Trading Bot

An automated trading bot for [Manifold Markets](https://manifold.markets/) that uses AI-powered probability estimation to identify and place value bets on prediction markets.

## Features

- **AI-Powered Analysis**: Uses Anthropic's Claude Haiku 4.5 to estimate event probabilities
- **Kelly Criterion Betting**: Implements fractional Kelly criterion for optimal position sizing
- **Edge Detection**: Only places bets when there's sufficient edge between AI estimates and market prices
- **Risk Management**: Configurable bet limits, confidence thresholds, and bankroll management
- **Automated Trading**: Runs continuously with configurable intervals
- **Detailed Logging**: JSON-based logging of all decisions and actions

## How It Works

1. **Market Scanning**: Fetches open binary markets from Manifold, sorted by last bet time
2. **Pre-filtering**: Removes markets that are too certain (>95% or <5%), closing too soon (<2 days), or lack probability data
3. **AI Estimation**: Uses Claude Haiku 4.5 to estimate the true probability of each event
4. **Edge Calculation**: Compares AI estimate vs market price to find mispriced markets
5. **Position Sizing**: Uses fractional Kelly criterion to determine optimal bet size
6. **Execution**: Places bets when edge exceeds threshold and confidence is sufficient

## Setup

### Prerequisites

- Python 3.8+
- Manifold Markets account and API key
- Anthropic API key (for Claude)

### Installation

1. Clone or download this repository

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

Or manually:
```bash
pip install requests python-dotenv
```

4. Create a `.env` file with your API keys:
```
MANIFOLD_API_KEY=your_manifold_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

### Getting API Keys

- **Manifold API Key**: Get from [Manifold Markets Settings](https://manifold.markets/profile)
- **Anthropic API Key**: Get from [Anthropic Console](https://console.anthropic.com/)

## Configuration

Edit [strategy.py](strategy.py) to adjust trading parameters:

```python
MIN_EDGE = 0.12          # Minimum 12% edge required to bet
MIN_CONFIDENCE = "medium" # Don't bet on low confidence estimates
MAX_BET_FRACTION = 0.05  # Max 5% of bankroll per bet
KELLY_FRACTION = 0.25    # Use 25% of full Kelly (conservative)
MIN_BET = 10             # Minimum bet size in mana
MAX_BET = 100            # Maximum bet size in mana
```

## Usage

### Dry Run Mode (Recommended First)

Test the bot without placing real bets:

```python
# In main.py
DRY_RUN = True
```

```bash
python main.py
```

### Live Trading

Once you're comfortable with the bot's behavior:

```python
# In main.py
DRY_RUN = False
```

```bash
python main.py
```

The bot will:
- Run every 30 minutes (configurable)
- Analyze up to 30 markets per cycle
- Place up to 10 bets per cycle
- Log all activity to `bot_log.jsonl`

## Project Structure

- [main.py](main.py) - Main bot loop and orchestration
- [manifold.py](manifold.py) - Manifold Markets API wrapper
- [estimator.py](estimator.py) - Gemini-based probability estimation
- [strategy.py](strategy.py) - Betting strategy and risk management
- [config.py](config.py) - Configuration (currently minimal)
- `bot_log.jsonl` - Detailed execution logs (created on first run)

## Risk Warnings

- **This is experimental software**: Use at your own risk
- **Start with small amounts**: Test thoroughly in dry-run mode first
- **Monitor regularly**: Check logs and performance frequently
- **API costs**: Claude Haiku API calls cost money (though Haiku is inexpensive)
- **Market risk**: Prediction markets are speculative; losses are possible

## Logging

All bot activity is logged to `bot_log.jsonl` in JSON Lines format. Each log entry includes:

- Timestamp
- Event type (start, estimation, bet_decision, bet_placed, error, etc.)
- Relevant data (market info, probabilities, bet amounts, etc.)

Example log entry:
```json
{"event": "bet_decision", "question": "Will X happen by Y?", "outcome": "YES", "edge": 0.15, "amount": 45, "dry_run": false, "timestamp": "2026-04-15T10:30:00Z"}
```

## Strategy Details

### Market Filtering

The bot filters out:
- Markets with probability < 5% or > 95% (too certain)
- Markets closing in < 2 days (too little time)
- Non-binary markets

### Edge Detection

Edge is calculated as:
- **YES edge**: `AI_probability - market_probability`
- **NO edge**: `(1 - AI_probability) - (1 - market_probability)`

Only bets when edge exceeds `MIN_EDGE` (default 12%)

### Position Sizing

Uses fractional Kelly criterion:
```
kelly_fraction = (p * b - q) / b × KELLY_FRACTION
bet_size = bankroll × kelly_fraction
```

Where:
- `p` = estimated probability of winning
- `q` = 1 - p
- `b` = net odds

## License

This project is provided as-is for educational purposes.

## Disclaimer

This bot is for educational and research purposes. Trading on prediction markets involves risk. The author is not responsible for any financial losses incurred through use of this software.
