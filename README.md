# Risk Exposure Dashboard

Real-time risk exposure aggregation system for trading desks.  
Built as a portfolio project simulating backend infrastructure used in financial platforms.

## Overview

The system aggregates positions across multiple trading desks, calculates real-time
market exposure using live price feeds, and serves results through a cached REST API.

**Key technical highlights:**
- `LATERAL JOIN` queries for efficient latest-price lookups per position
- Redis cache-aside pattern reducing repeated query load by ~70%
- Background price simulator mimicking a market data feed
- Automatic cache invalidation on every price update
- Full async stack: FastAPI + SQLAlchemy 2.0 async + asyncpg

**Related project:** [Trade Reconciliation Automation](https://github.com/gennadii97/trade-reconciliation-automation)

---

## Architecture

```
HTTP Clients
     │
  FastAPI
     │
  ┌──┴──────────────┐
  │                 │
PostgreSQL        Redis
(source of        (cache layer,
  truth)           TTL = 30s)
  │
Price Simulator
(background task,
 updates every 10s)
```

**Request flow:**
1. Request hits `/api/v1/exposure/desks`
2. App checks Redis → cache hit → returns in ~2ms
3. Cache miss → runs `LATERAL JOIN` query against PostgreSQL → stores result in Redis
4. Price simulator runs every 10s → writes new prices → invalidates `exposure:*` keys

---

## Data Model

| Table | Description |
|---|---|
| `trading_desks` | Desks with risk limits (e.g. Equities EU, Fixed Income) |
| `instruments` | Financial instruments: equities, bonds, FX, commodities |
| `positions` | Desk positions: quantity + entry price per instrument |
| `market_prices` | Price history — appended on every simulator tick |

**Exposure formula:**
```
market_value     = quantity × current_market_price
total_exposure   = Σ ABS(market_value) per desk
risk_utilization = total_exposure / risk_limit × 100%
unrealized_pnl   = Σ (current_price − entry_price) × quantity
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Runtime | Python 3.12 |
| Framework | FastAPI |
| ORM | SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 |
| Cache | Redis 7 |
| Migrations | Alembic |
| Package manager | uv |
| Containerisation | Docker Compose |

---

## Project Structure

```
risk-exposure-dashboard/
├── app/
│   ├── api/v1/          # HTTP endpoints
│   ├── models/          # SQLAlchemy ORM models
│   ├── repositories/    # SQL queries (LATERAL JOIN, DISTINCT ON)
│   ├── schemas/         # Pydantic request/response schemas
│   ├── services/        # Business logic + cache-aside pattern
│   │   ├── exposure_service.py   # Redis caching layer
│   │   └── price_simulator.py    # Background market feed
│   ├── config.py        # Pydantic Settings
│   ├── database.py      # Async SQLAlchemy engine
│   └── redis_client.py  # Redis connection + CacheService
├── alembic/             # Database migrations
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

---

## Getting Started

**Prerequisites:** Docker, Docker Compose, uv

```bash
# Clone and enter
git clone https://github.com/gennadii97/risk-exposure-dashboard
cd risk-exposure-dashboard

# Install dependencies locally (for editor support and alembic)
uv sync

# Copy environment config
cp .env.example .env

# Start all services
docker compose up -d

# Apply migrations
uv run alembic upgrade head

# Seed the database
docker compose exec app uv run python -m app.scripts.seed_data
```

---

## API Reference

Base URL: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

### `GET /api/v1/exposure/desks`
Aggregated risk exposure across all trading desks.  
Cached in Redis for 30 seconds. Response includes `cached: true/false`.

**Example response:**
```json
{
  "desks": [
    {
      "desk_id": 3,
      "desk_name": "FX & Commodities",
      "risk_limit": "75000000.00",
      "total_exposure": "77673800.88",
      "risk_utilization_pct": "103.57",
      "unrealized_pnl": "33007.27"
    }
  ],
  "total_desks": 4,
  "breached_desks": 3,
  "cached": false
}
```

### `GET /api/v1/exposure/desks/{desk_id}`
Position-level breakdown for a single desk.

### `GET /api/v1/instruments/prices`
Latest market price for every instrument. Updated every 10 seconds by the simulator.

### `POST /api/v1/exposure/cache/invalidate`
Force cache invalidation. Useful for debugging.

---

## Development Workflow

```bash
# All services in background
docker compose up -d

# Follow app logs
docker compose logs -f app

# Create a new migration after model changes
uv run alembic revision --autogenerate -m "description"
uv run alembic upgrade head

# Re-seed (idempotent — skips if data exists)
docker compose exec app uv run python -m app.scripts.seed_data

# Stop everything
docker compose down
```

---

## Key SQL Patterns

**LATERAL JOIN** — fetches the latest price per position efficiently:
```sql
JOIN LATERAL (
    SELECT price
    FROM market_prices
    WHERE instrument_id = p.instrument_id
    ORDER BY recorded_at DESC
    LIMIT 1
) latest ON true
```

**DISTINCT ON** — PostgreSQL-native way to get one row per group:
```sql
SELECT DISTINCT ON (instrument_id)
    instrument_id, price, recorded_at
FROM market_prices
ORDER BY instrument_id, recorded_at DESC
```

---

## License

MIT