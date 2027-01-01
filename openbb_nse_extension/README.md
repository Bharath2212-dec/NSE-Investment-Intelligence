# NSE NEXUS OpenBB connector

A free, read-only OpenBB extension that exposes the existing NSE NEXUS datasets through OpenBB's Python interface, REST API and MCP server. It reuses the NSE NEXUS data pipeline; it does not introduce a paid data vendor or a second market-data source.

## What it exposes

| OpenBB namespace | Endpoint | Purpose |
|---|---|---|
| `obb.nse.health()` | `GET /api/v1/nse/health` | Data availability and as-of date |
| `obb.nse.futures(...)` | `GET /api/v1/nse/futures` | NSE stock/index futures, expiry, price and OI positioning |
| `obb.nse.futures_summary()` | `GET /api/v1/nse/futures/summary` | Long/short build-up counts by contract class |
| `obb.nse.options_open_interest(...)` | `GET /api/v1/nse/options/open-interest` | Option OI by strike and expiry |
| `obb.nse.market_universe(...)` | `GET /api/v1/nse/market/universe` | NSE equity, ETF and futures instrument catalogue |
| `obb.nse.company_research(symbol)` | `GET /api/v1/nse/research/company/{symbol}` | Published fundamentals record |

The router reads the public Pages JSON payloads by default. For a local generated snapshot, set `NSE_DATA_DIR` to the folder containing the terminal JSON files. Set `NSE_TERMINAL_BASE_URL` only if the Pages location changes.

## Windows setup

Run in PowerShell from the repository root:

```powershell
py -3.12 -m venv .venv-openbb
.\.venv-openbb\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .\openbb_nse_extension
python -m pip install openbb-platform-api openbb-mcp-server
openbb-build
```

Terminal 1 — REST API:

```powershell
openbb-api --host 127.0.0.1 --port 6900
```

Terminal 2 — MCP server:

```powershell
openbb-mcp
```

The MCP server exposes the installed NSE commands to compatible AI clients. Use the local MCP URL printed by the server in the client's MCP connection settings. Keep the API bound to localhost unless you deliberately configure authentication and a secure network boundary.

## Python examples

```python
from openbb import obb

print(obb.nse.health().results)
futures = obb.nse.futures(symbol="RELIANCE", limit=50)
print(futures.to_dataframe())
print(obb.nse.futures_summary().results)
```

## Data and safety boundaries

- Official NSE EOD UDiFF F&O bhavcopy remains the futures/options source of record.
- Futures positioning is an EOD interpretation of price change and open-interest change, not live order flow.
- No live quotes, broker connection, order placement, paid provider, or paid API is added.
- This connector cannot turn a public static website into a hosted live API. The API/MCP processes run on the user's computer or another host they control.
- The extension only reads published NSE NEXUS payloads; it does not change or write to the production site.
