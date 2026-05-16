# 🔍 Etsy Trend Finder

**AI-powered Etsy product trend analysis and market intelligence platform.**

Find trending products, analyze market opportunities, and get AI-generated insights to dominate your Etsy niche.

---

## ✨ Features

- **Smart Product Search** — Enter any keyword, niche, or skill to discover trending Etsy products
- **Google Trends Integration** — Real-time trend direction analysis (rising/stable/declining)
- **Multi-Signal Scoring** — Products ranked by trend momentum, demand, competition, and profit opportunity
- **AI-Powered Insights** — Claude AI generates market analysis, winning tags, pricing strategies, and recommendations
- **Data Export** — Download results as CSV or JSON for further analysis
- **Playwright Fallback** — Automatic web scraping when API results are insufficient
- **Result Caching** — 6-hour SQLite cache to minimize API calls

---

## 🏗️ Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python 3.11+, FastAPI, async/await |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| Charts | Recharts |
| Database | SQLite (SQLAlchemy ORM) |
| Etsy Data | Etsy Open API v3 + Playwright scraping |
| Trends | pytrends (Google Trends) |
| AI | Anthropic / OpenRouter / Amazon Bedrock (pick one) |
| Export | pandas (CSV), json (JSON) |

---

## 📁 Project Structure

```
etsy-trend-finder/
├── backend/
│   ├── main.py              # FastAPI app with all endpoints
│   ├── etsy_client.py       # Etsy Open API v3 client
│   ├── scraper.py           # Playwright fallback scraper
│   ├── trends.py            # Google Trends client (pytrends)
│   ├── scorer.py            # Product scoring engine
│   ├── ai_analyzer.py       # Claude AI market analyzer
│   ├── exporter.py          # CSV/JSON export module
│   ├── models.py            # Pydantic data models
│   ├── database.py          # SQLAlchemy ORM + caching
│   └── requirements.txt     # Python dependencies
├── frontend/
│   ├── app/
│   │   ├── layout.tsx        # Root layout with dark theme
│   │   ├── page.tsx          # Main dashboard page
│   │   └── api/search/       # API proxy route
│   ├── components/
│   │   ├── SearchBar.tsx     # Search input with loading state
│   │   ├── ProductTable.tsx  # Sortable results table
│   │   ├── TrendChart.tsx    # Recharts area chart
│   │   ├── InsightCard.tsx   # AI insight display card
│   │   └── ExportButton.tsx  # CSV/JSON download buttons
│   └── types/index.ts       # TypeScript interfaces
├── tests/
│   ├── test_scorer.py        # Scoring engine tests
│   ├── test_etsy_client.py   # Etsy API client tests
│   └── test_ai_analyzer.py   # AI analyzer tests
├── .env.example              # Environment variable template
└── README.md                 # This file
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **Etsy API Key** — [Register an app at developers.etsy.com](https://developers.etsy.com/)
- **AI Provider** — one of:
  - **Anthropic** — [console.anthropic.com](https://console.anthropic.com/)
  - **OpenRouter** — [openrouter.ai](https://openrouter.ai/) (access 200+ models)
  - **Amazon Bedrock** — [AWS Console](https://console.aws.amazon.com/bedrock/)

### 1. Clone & Configure

```bash
# Copy environment template
cp .env.example .env

# Edit .env — set your Etsy key and pick an AI provider:
# ETSY_API_KEY=your_key_here
# AI_PROVIDER=anthropic          # or "openrouter" or "bedrock"
# ANTHROPIC_API_KEY=your_key     # if using anthropic
# OPENROUTER_API_KEY=your_key    # if using openrouter
# AWS_ACCESS_KEY_ID=your_key     # if using bedrock
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate    # Linux/Mac
venv\Scripts\activate       # Windows

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser (for scraping fallback)
playwright install chromium

# Start the API server
python main.py
# → API running at http://localhost:8000
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start the dev server
npm run dev
# → App running at http://localhost:3000
```

### 4. Open the App

Visit **http://localhost:3000** and start searching!

---

## 🔧 Environment Variables

### Core

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ETSY_API_KEY` | ✅ Yes | — | Etsy Open API v3 key |
| `AI_PROVIDER` | ❌ No | `anthropic` | AI provider: `anthropic`, `openrouter`, or `bedrock` |
| `DATABASE_URL` | ❌ No | `sqlite:///./etsy_trends.db` | Database connection string |
| `CACHE_TTL_HOURS` | ❌ No | `6` | Cache duration in hours |
| `MAX_LISTINGS_PER_SEARCH` | ❌ No | `20` | Max listings per search |
| `LOG_LEVEL` | ❌ No | `INFO` | Logging level |

### AI Provider Keys (set the ones matching your `AI_PROVIDER`)

| Variable | Provider | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | `anthropic` | Anthropic API key |
| `OPENROUTER_API_KEY` | `openrouter` | OpenRouter API key |
| `OPENROUTER_MODEL` | `openrouter` | Model to use (default: `anthropic/claude-sonnet-4-20250514`) |
| `AWS_ACCESS_KEY_ID` | `bedrock` | AWS access key |
| `AWS_SECRET_ACCESS_KEY` | `bedrock` | AWS secret key |
| `AWS_REGION` | `bedrock` | AWS region (default: `us-east-1`) |
| `BEDROCK_MODEL_ID` | `bedrock` | Bedrock model ID |

---

## 📡 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check — returns service status |
| `POST` | `/api/search` | Search & analyze trending products |
| `GET` | `/api/export/{keyword}?format=csv\|json` | Download results as CSV or JSON |
| `GET` | `/api/history` | List past searches |

### POST /api/search

**Request:**
```json
{
  "keyword": "macramé",
  "niche": "home decor",
  "limit": 20
}
```

**Response:**
```json
{
  "keyword": "macramé",
  "results": [
    {
      "listing": { "listing_id": "...", "title": "...", "price": 45.0, ... },
      "score": { "trend_score": 75, "demand_score": 60, "opportunity_score": 68, ... },
      "insight": { "summary": "...", "winning_tags": [...], "saturation_level": "medium", ... }
    }
  ],
  "trend_data": { "trend_direction": "rising", "interest_over_time": [...], ... },
  "total_results": 20,
  "cached": false
}
```

---

## 🧪 Running Tests

```bash
# From the project root
cd backend
pip install -r requirements.txt
python -m pytest ../tests/ -v

# Run specific test files
python -m pytest ../tests/test_scorer.py -v
python -m pytest ../tests/test_etsy_client.py -v
python -m pytest ../tests/test_ai_analyzer.py -v
```

---

## 📊 Scoring Algorithm

Products are scored on four dimensions (0–100 each):

| Score | Weight | Signal |
|-------|--------|--------|
| **Trend** | 35% | Google Trends direction + recent interest level |
| **Demand** | 30% | Favorites and views (log scale) |
| **Competition** | 35% | Listing count (inverse) + price variance |
| **Opportunity** | — | Weighted composite of the above |

- 🟢 **70+** — Strong opportunity
- 🟡 **40–70** — Moderate opportunity  
- 🔴 **<40** — Weak opportunity

---

## 📝 License

MIT License. Built for educational and research purposes.
