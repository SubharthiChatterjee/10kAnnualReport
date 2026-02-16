"""
SEC EDGAR API Client
Handles all interactions with the SEC EDGAR API.

Document discovery strategy (in priority order):
  1. primaryDocument field from submissions JSON (most reliable)
  2. Parse the filing index HTML table (structured, official)
  3. Parse the filing directory listing for ticker-date patterns
  4. Try common filename patterns as last resort

References:
  - https://www.sec.gov/edgar/sec-api-documentation
  - https://www.sec.gov/os/accessing-edgar-data
"""
import re
import time
import logging
import requests
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class SECClient:
    """Client for interacting with SEC EDGAR API"""

    SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
    ARCHIVES_BASE = "https://www.sec.gov/Archives/edgar/data"

    # SEC mandates <= 10 requests/second
    REQUEST_INTERVAL = 0.12  # ~8 req/s to stay safely under limit

    def __init__(self, user_agent="Quartr Data Automation (info@quartr.com)"):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self._last_request_time = 0.0

    # ------------------------------------------------------------------
    # Low-level helpers
    # ------------------------------------------------------------------

    def _rate_limit(self):
        """Enforce SEC rate limiting between requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.REQUEST_INTERVAL:
            time.sleep(self.REQUEST_INTERVAL - elapsed)
        self._last_request_time = time.time()

    def _get_json(self, url, retries=3):
        """GET request expecting JSON, with rate limiting and retries."""
        for attempt in range(retries):
            try:
                self._rate_limit()
                resp = self.session.get(url, timeout=30)
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as exc:
                logger.warning(f"Request failed (attempt {attempt+1}/{retries}): {exc}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    logger.error(f"Failed to fetch {url} after {retries} attempts")
                    return None
            except ValueError as exc:
                logger.error(f"Invalid JSON from {url}: {exc}")
                return None

    def _get_text(self, url, retries=2):
        """GET request expecting text/HTML, with rate limiting and retries."""
        for attempt in range(retries):
            try:
                self._rate_limit()
                resp = self.session.get(url, timeout=30, allow_redirects=True)
                if resp.status_code == 200 and len(resp.text) > 100:
                    return resp.text
                logger.debug(f"GET {url} -> {resp.status_code} ({len(resp.text)} bytes)")
                return None
            except requests.RequestException as exc:
                logger.debug(f"GET {url} failed (attempt {attempt+1}): {exc}")
                if attempt < retries - 1:
                    time.sleep(1)
        return None

    # ------------------------------------------------------------------
    # Submissions API
    # ------------------------------------------------------------------

    def get_company_submissions(self, cik):
        """Fetch company submissions JSON from SEC EDGAR."""
        cik_padded = cik.lstrip("0").zfill(10)
        url = self.SUBMISSIONS_URL.format(cik=cik_padded)
        logger.info(f"Fetching submissions for CIK {cik_padded}")
        return self._get_json(url)

    def get_latest_10k_filing(self, cik):
        """
        Find the latest 10-K filing from the submissions JSON.

        Returns dict with keys:
            accessionNumber, filingDate, form, primaryDocument
        """
        submissions = self.get_company_submissions(cik)
        if not submissions or not isinstance(submissions, dict):
            logger.error(f"No submissions found for CIK {cik}")
            return None

        recent = submissions.get("filings", {}).get("recent", {})
        if not isinstance(recent, dict) or not recent:
            logger.error(f"No recent filings for CIK {cik}")
            return None

        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        dates = recent.get("filingDate", [])
        primary_docs = recent.get("primaryDocument", [])

        for i, form in enumerate(forms):
            if form == "10-K":
                filing = {
                    "accessionNumber": accessions[i] if i < len(accessions) else None,
                    "filingDate": dates[i] if i < len(dates) else None,
                    "form": form,
                    "primaryDocument": primary_docs[i] if i < len(primary_docs) else None,
                }
                logger.info(
                    f"Found 10-K: accession={filing['accessionNumber']}, "
                    f"primaryDoc={filing['primaryDocument']}"
                )
                return filing

        logger.warning(f"No 10-K filing found for CIK {cik}")
        return None

    # ------------------------------------------------------------------
    # Filing base URL helper
    # ------------------------------------------------------------------

    def _filing_base_url(self, cik, accession_number):
        """
        Build the Archives base URL for a filing.

        Format: https://www.sec.gov/Archives/edgar/data/{CIK}/{ACCESSION_NODASH}/
        CIK in the URL path has NO leading zeros (SEC convention).
        """
        cik_clean = cik.lstrip("0") or "0"
        accession_clean = accession_number.replace("-", "")
        return f"{self.ARCHIVES_BASE}/{cik_clean}/{accession_clean}"

    # ------------------------------------------------------------------
    # Strategy 1: primaryDocument from submissions JSON
    # ------------------------------------------------------------------

    def _fetch_primary_document(self, base_url, primary_doc):
        """Fetch the document using the primaryDocument filename."""
        if not primary_doc or not primary_doc.strip():
            return None

        url = f"{base_url}/{primary_doc}"
        logger.debug(f"Strategy 1: trying primaryDocument: {primary_doc}")
        text = self._get_text(url)
        if text:
            logger.info(f"Retrieved via primaryDocument: {primary_doc} ({len(text):,} bytes)")
        return text

    # ------------------------------------------------------------------
    # Strategy 2: Parse the filing index HTML table
    # ------------------------------------------------------------------

    def _fetch_via_index_page(self, base_url, accession_number):
        """
        Fetch the filing index HTML page ({accession}-index.html),
        parse the <table class="tableFile"> to find the primary 10-K doc,
        then fetch that document.

        The index table has columns: Seq | Description | Document | Type | Size
        We look for the first row where Type == '10-K' (not exhibits).
        """
        # Try the standard index URL first
        index_url = f"{base_url}/{accession_number}-index.html"
        logger.debug(f"Strategy 2: fetching index page: {index_url}")

        index_html = self._get_text(index_url)
        if not index_html:
            # Some older filings use index.html instead
            index_html = self._get_text(f"{base_url}/index.html")
        if not index_html:
            logger.debug("Strategy 2: index page not available")
            return None

        # Find the "Document Format Files" table (first tableFile)
        table_match = re.search(
            r'<table[^>]*class="tableFile"[^>]*summary="Document Format Files"[^>]*>(.*?)</table>',
            index_html,
            re.DOTALL | re.IGNORECASE,
        )
        if not table_match:
            # Fallback: try any tableFile
            table_match = re.search(
                r'<table[^>]*class="tableFile"[^>]*>(.*?)</table>',
                index_html,
                re.DOTALL | re.IGNORECASE,
            )
        if not table_match:
            logger.debug("Strategy 2: no tableFile found in index page")
            return None

        table_html = table_match.group(1)

        # Extract rows
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', table_html, re.DOTALL | re.IGNORECASE)

        for row in rows:
            # Extract all <td> cell contents
            cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL | re.IGNORECASE)
            if len(cells) < 4:
                continue

            # Cells layout: [Seq, Description, Document, Type, Size]
            doc_type = re.sub(r'<[^>]+>', '', cells[3]).strip()  # Type column

            # We want the primary 10-K document (not exhibits like EX-21)
            if doc_type == "10-K":
                # Extract href from the Document column
                href_match = re.search(r'href="([^"]+)"', cells[2])
                if href_match:
                    href = href_match.group(1)
                    # href might be absolute (/Archives/...) or just a filename
                    filename = href.split("/")[-1]
                    logger.info(f"Found primary doc via index: {filename} (type={doc_type})")

                    # Fetch the actual document
                    doc_url = f"{base_url}/{filename}"
                    text = self._get_text(doc_url)
                    if text:
                        logger.info(f"Retrieved via index: {filename} ({len(text):,} bytes)")
                        return text

        logger.debug("Strategy 2: no 10-K document found in index table")
        return None

    # ------------------------------------------------------------------
    # Strategy 3: Parse the directory listing
    # ------------------------------------------------------------------

    def _fetch_via_directory_listing(self, base_url):
        """
        Fetch the filing directory listing and find the primary 10-K
        document by matching typical naming patterns:
          - ticker-YYYYMMDD.htm  (e.g. aapl-20250927.htm)
          - form10-k.htm

        Excludes: R*.htm (XBRL), exhibit files, index files, XML/XSD.
        """
        logger.debug(f"Strategy 3: fetching directory listing: {base_url}/")
        dir_html = self._get_text(f"{base_url}/")
        if not dir_html:
            logger.debug("Strategy 3: directory listing not available")
            return None

        # Extract all href filenames
        hrefs = re.findall(r'href="([^"]+)"', dir_html)

        # Filter to .htm/.html files in this directory
        htm_files = []
        for href in hrefs:
            filename = href.split("/")[-1].lower()
            if not (filename.endswith(".htm") or filename.endswith(".html")):
                continue
            # Skip XBRL reports (R1.htm, R2.htm, etc.)
            if re.match(r'^r\d+\.htm', filename):
                continue
            # Skip index files
            if filename.startswith("index") or filename.endswith("-index.html"):
                continue
            # Skip header index files
            if "index-headers" in filename:
                continue
            htm_files.append(href.split("/")[-1])  # Keep original case

        logger.debug(f"Strategy 3: found {len(htm_files)} candidate .htm files: {htm_files}")

        # Prioritize: ticker-date pattern first, then form10-k
        priority = []
        others = []
        for f in htm_files:
            fl = f.lower()
            # ticker-YYYYMMDD.htm pattern (e.g. aapl-20250927.htm)
            if re.match(r'^[a-z]+-\d{8}\.htm', fl):
                priority.insert(0, f)
            elif "form10-k" in fl or "10-k" in fl:
                priority.append(f)
            elif not fl.startswith("a10-k") and "exhibit" not in fl:
                # Exclude exhibit files (a10-kexhibit*.htm)
                others.append(f)

        candidates = priority + others

        for filename in candidates:
            url = f"{base_url}/{filename}"
            text = self._get_text(url)
            if text and len(text) > 10000:  # Real 10-K should be substantial
                logger.info(f"Retrieved via directory: {filename} ({len(text):,} bytes)")
                return text

        logger.debug("Strategy 3: no suitable document found in directory")
        return None

    # ------------------------------------------------------------------
    # Strategy 4: Try common filename patterns
    # ------------------------------------------------------------------

    def _fetch_via_common_patterns(self, base_url, accession_clean):
        """Try well-known 10-K filename patterns as a last resort."""
        patterns = [
            "form10-k.htm",
            "form10-k.html",
            "form10-k.txt",
            "10-k.htm",
            "10k.htm",
            f"{accession_clean}.txt",
        ]

        logger.debug(f"Strategy 4: trying {len(patterns)} common patterns")
        for filename in patterns:
            url = f"{base_url}/{filename}"
            text = self._get_text(url)
            if text and len(text) > 500:
                logger.info(f"Retrieved via pattern: {filename} ({len(text):,} bytes)")
                return text

        logger.debug("Strategy 4: no common patterns matched")
        return None

    # ------------------------------------------------------------------
    # Main document retrieval method
    # ------------------------------------------------------------------

    def get_filing_html(self, cik, accession_number, primary_doc=None):
        """
        Retrieve the primary 10-K filing document from SEC Archives.

        Tries four strategies in order:
          1. primaryDocument from submissions JSON
          2. Parse the filing index HTML table
          3. Parse the filing directory listing
          4. Try common filename patterns

        Args:
            cik: Company CIK number
            accession_number: Filing accession number (with dashes)
            primary_doc: primaryDocument filename from submissions JSON

        Returns:
            Document HTML/text content, or None if all strategies fail
        """
        accession_clean = accession_number.replace("-", "")
        base_url = self._filing_base_url(cik, accession_number)

        logger.info(
            f"Fetching 10-K for CIK {cik.lstrip('0')}, "
            f"accession {accession_number}"
        )

        # Strategy 1: primaryDocument
        text = self._fetch_primary_document(base_url, primary_doc)
        if text:
            return text

        # Strategy 2: Filing index table
        text = self._fetch_via_index_page(base_url, accession_number)
        if text:
            return text

        # Strategy 3: Directory listing
        text = self._fetch_via_directory_listing(base_url)
        if text:
            return text

        # Strategy 4: Common patterns
        text = self._fetch_via_common_patterns(base_url, accession_clean)
        if text:
            return text

        logger.error(f"All 4 strategies failed for {accession_number}")
        return None