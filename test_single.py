#!/usr/bin/env python3
"""
Quick test - fetch just one 10-K to verify the system works
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(__file__))

from src.sec_client import SECClient
from src.document_fetcher import DocumentFetcher
from src.pdf_converter import PDFConverter
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_single_company():
    """Test fetching and converting a single 10-K"""
    
    logger.info("\n" + "="*80)
    logger.info("TESTING SEC 10-K FETCHER - SINGLE COMPANY")
    logger.info("="*80 + "\n")
    
    # Test with Apple only
    company = {
        "name": "Apple",
        "ticker": "AAPL",
        "cik": "0000320193"
    }
    
    logger.info(f"Testing with {company['name']} (CIK: {company['cik']})")
    
    # Step 1: Fetch document
    logger.info("\n--- STEP 1: Fetching 10-K Document ---")
    fetcher = DocumentFetcher()
    document_data = fetcher.fetch_latest_10k(company['name'], company['cik'])
    
    if document_data:
        logger.info(f"✓ Successfully fetched document")
        logger.info(f"  Filing Date: {document_data.get('filing_date')}")
        logger.info(f"  Accession: {document_data.get('accession_number')}")
        logger.info(f"  Content Size: {len(document_data.get('document_content', ''))} bytes")
    else:
        logger.error(f"✗ Failed to fetch document for {company['name']}")
        return False
    
    # Step 2: Convert to PDF
    logger.info("\n--- STEP 2: Converting to PDF ---")
    converter = PDFConverter(output_dir="output")
    
    pdf_path = converter.convert_to_pdf(
        company['name'],
        document_data['document_content'],
        document_data.get('filing_date', ''),
        metadata={
            'cik': document_data.get('cik'),
            'accession_number': document_data.get('accession_number')
        }
    )
    
    if pdf_path:
        logger.info(f"✓ Successfully created PDF")
        logger.info(f"  Path: {pdf_path}")
    else:
        logger.error(f"✗ Failed to convert to PDF")
        return False
    
    logger.info("\n" + "="*80)
    logger.info("✓ TEST SUCCESSFUL!")
    logger.info("="*80 + "\n")
    return True

if __name__ == "__main__":
    success = test_single_company()
    sys.exit(0 if success else 1)
