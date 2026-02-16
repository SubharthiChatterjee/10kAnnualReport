"""
Main Orchestration Script
Coordinates fetching and converting 10-K reports from SEC EDGAR
"""
import json
import logging
import sys
from pathlib import Path
from typing import Dict, List
from datetime import datetime

from src.document_fetcher import DocumentFetcher
from src.pdf_converter import PDFConverter


# Configure logging
def setup_logging(log_dir: str = "logs") -> None:
    """Setup logging configuration"""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_path / f"sec_fetcher_{timestamp}.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info(f"Logging initialized. Log file: {log_file}")


def load_companies_config(config_path: str = "config/companies.json") -> List[Dict]:
    """
    Load company configuration from JSON file
    
    Args:
        config_path: Path to companies.json
        
    Returns:
        List of company dictionaries
    """
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
        return config.get('companies', [])
    except FileNotFoundError:
        logging.error(f"Configuration file not found: {config_path}")
        return []
    except json.JSONDecodeError:
        logging.error(f"Invalid JSON in configuration file: {config_path}")
        return []


def print_summary(results: Dict) -> None:
    """
    Print summary of processing results
    
    Args:
        results: Dictionary of processing results
    """
    logger = logging.getLogger(__name__)
    
    logger.info("\n" + "="*80)
    logger.info("PROCESSING SUMMARY")
    logger.info("="*80)
    
    success_count = sum(1 for v in results.values() if v is not None)
    total_count = len(results)
    
    logger.info(f"Total Companies: {total_count}")
    logger.info(f"Successful: {success_count}")
    logger.info(f"Failed: {total_count - success_count}")
    
    logger.info("\nDetailed Results:")
    for company, pdf_path in results.items():
        status = "✓ SUCCESS" if pdf_path else "✗ FAILED"
        logger.info(f"  {status:15} - {company}")
        if pdf_path:
            logger.info(f"    └─ {pdf_path}")
    
    logger.info("="*80 + "\n")


def main():
    """Main execution function"""
    
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("Starting SEC 10-K Report Fetcher")
    logger.info("="*80)
    
    # Load companies
    logger.info("Loading company configuration...")
    companies = load_companies_config()
    
    if not companies:
        logger.error("No companies loaded. Exiting.")
        return
    
    logger.info(f"Loaded {len(companies)} companies:")
    for company in companies:
        logger.info(f"  - {company['name']} (CIK: {company['cik']})")
    
    # Initialize fetcher and converter
    logger.info("\nInitializing document fetcher...")
    fetcher = DocumentFetcher()
    
    logger.info("Initializing PDF converter...")
    converter = PDFConverter()
    
    # Fetch documents
    logger.info("\n" + "-"*80)
    logger.info("FETCHING 10-K DOCUMENTS FROM SEC")
    logger.info("-"*80)
    
    documents = fetcher.fetch_all_companies(companies)
    
    # Count successful fetches
    successful_fetches = sum(1 for v in documents.values() if v is not None)
    logger.info(f"\nFetched {successful_fetches}/{len(companies)} documents successfully")
    
    # Convert to PDF
    logger.info("\n" + "-"*80)
    logger.info("CONVERTING DOCUMENTS TO PDF")
    logger.info("-"*80)
    
    pdf_results = converter.batch_convert(documents)
    
    # Print summary
    print_summary(pdf_results)
    
    logger.info("✓ Processing complete!")
    logger.info(f"Documents saved to: {converter.output_dir.absolute()}")
    
    return pdf_results


if __name__ == "__main__":
    main()
