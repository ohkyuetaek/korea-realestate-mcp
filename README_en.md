# korea-realestate-mcp

MCP (Model Context Protocol) server for querying and analyzing South Korean real estate (apartment) transaction data.

AI agents (Claude Desktop, Cursor, Claude Code, etc.) can look up apartment sale/rent prices and run market analysis using natural language.

> The **first MCP server** for South Korean real estate data.

## Available Tools

| Tool | Description |
|------|-------------|
| `realestate_search_apt_trade` | Search apartment sale transactions |
| `realestate_search_apt_rent` | Search apartment rent (jeonse/monthly) transactions |
| `realestate_get_region_code` | Look up region codes by name (fuzzy matching) |
| `realestate_analyze_price_trend` | Analyze price trends (monthly stats, % change) |
| `realestate_compare_regions` | Compare prices across 2-5 regions |
| `realestate_analyze_rent_ratio` | Analyze jeonse-to-sale price ratio |
| `realestate_get_apt_summary` | Get comprehensive summary for a specific apartment complex |

## Installation

### uvx (recommended)

```bash
uvx korea-realestate-mcp
```

### pip

```bash
pip install korea-realestate-mcp
```

## Setup

### 1. Get an API Key

Sign up at [data.go.kr](https://www.data.go.kr) (Korea Open Data Portal) and apply for:

- **MOLIT Apartment Sale Transaction Data** ([link](https://www.data.go.kr/data/15126469/openapi.do))
- **MOLIT Apartment Rent Transaction Data** ([link](https://www.data.go.kr/data/15126471/openapi.do))

Approval is instant. Copy your **Service Key (Decoding)** from the portal.

### 2. Claude Desktop Configuration

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "korea-realestate": {
      "command": "uvx",
      "args": ["korea-realestate-mcp"],
      "env": {
        "PUBLIC_DATA_API_KEY": "<YOUR_SERVICE_KEY>"
      }
    }
  }
}
```

### 3. Claude Code Configuration

```bash
export PUBLIC_DATA_API_KEY="<YOUR_SERVICE_KEY>"
claude mcp add korea-realestate -- uvx korea-realestate-mcp
```

## Usage Examples

### Search Recent Transactions

> "Show me recent apartment prices in Gangnam-gu"

### Analyze Price Trends

> "Show me the price trend for Raemian Daechi Palace 84sqm over the last year"

### Compare Regions

> "Compare apartment prices: Bundang vs Ilsan"

### Rent Ratio Analysis

> "What's the jeonse-to-sale ratio in Bundang?"

### Apartment Summary

> "Give me a summary of Hillstate in Pangyo"

## Data Source

All data comes from the **Ministry of Land, Infrastructure and Transport (MOLIT)** via the [Korea Open Data Portal API](https://www.data.go.kr). This includes officially reported transaction prices for apartment sales and rentals across South Korea.

## Tech Stack

- Python 3.10+
- [FastMCP](https://github.com/modelcontextprotocol/python-sdk) (MCP Python SDK)
- httpx (async HTTP)
- SQLite cache (aiosqlite)
- pandas (data analysis)

## License

[MIT](LICENSE)
