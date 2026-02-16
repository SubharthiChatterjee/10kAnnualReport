# SEC 10-K Report Fetcher

Automated tool that fetches the latest 10-K annual reports from the SEC EDGAR API for major public companies and converts them to professionally styled PDF documents.

## Quick Start

```bash
./run.sh
```

Or manually:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

## How It Works

1. **Loads companies** from `config/companies.json` (Apple, Meta, Alphabet, Amazon, Netflix, Goldman Sachs)
2. **Queries SEC EDGAR** submissions API to find the latest 10-K filing for each company
3. **Retrieves the primary document** using a 4-strategy fallback approach:
   - `primaryDocument` field from SEC submissions JSON
   - Filing index HTML table parsing (`{accession}-index.html`)
   - Directory listing analysis (ticker-date filename patterns)
   - Common filename patterns as last resort
4. **Generates PDFs** with professional styling (header, metadata, formatted content) using ReportLab

## Project Structure

```
├── main.py                  # Entry point and orchestration
├── src/
│   ├── sec_client.py        # SEC EDGAR API client (rate limiting, retries, 4-strategy document discovery)
│   ├── document_fetcher.py  # Coordinates filing lookup and document retrieval
│   └── pdf_converter.py     # PDF generation with ReportLab (pure Python, no system deps)
├── config/
│   └── companies.json       # Company names, CIK numbers, tickers
├── test_suite.py            # Unit tests
├── test_single.py           # Single-company integration test
├── requirements.txt         # Python dependencies
├── run.sh                   # One-command setup and run
├── output/                  # Generated PDF reports
└── logs/                    # Timestamped execution logs
```

## Configuration

Edit `config/companies.json` to add or change companies:

```json
{
  "companies": [
    { "name": "Apple", "cik": "0000320193", "ticker": "AAPL" }
  ]
}
```

Look up CIK numbers at https://www.sec.gov/cgi-bin/browse-edgar

## Key Features

- **SEC EDGAR API compliance** — proper `User-Agent` header, ≤10 requests/second rate limiting
- **Retry with exponential backoff** — up to 3 attempts per request
- **4-strategy document discovery** — reliably finds the primary 10-K document across different filing formats
- **Pure-Python PDF generation** — ReportLab, no system dependencies required
- **Detailed logging** — timestamped logs for every run in `logs/`
- **Batch processing** — fetches all companies in a single run with per-company status reporting

## Running Tests

```bash
source venv/bin/activate

# Unit tests
python test_suite.py

# Single-company integration test (Apple)
python test_single.py
```

## Requirements

- Python 3.8+
- Internet connection (SEC EDGAR API)

## References

- [SEC EDGAR API Documentation](https://www.sec.gov/edgar/sec-api-documentation)
- [Accessing EDGAR Data](https://www.sec.gov/os/accessing-edgar-data)
