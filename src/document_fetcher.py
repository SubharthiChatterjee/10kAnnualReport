"""
Document Fetcher
Handles retrieval and processing of 10-K documents from SEC
"""
import logging
import traceback
from typing import Dict, Optional, Tuple
from datetime import datetime
from .sec_client import SECClient

logger = logging.getLogger(__name__)


class DocumentFetcher:
    """Fetches and processes 10-K documents"""
    
    def __init__(self):
        self.sec_client = SECClient()
    
    def fetch_latest_10k(self, company_name: str, cik: str) -> Optional[Dict]:
        """
        Fetch the latest 10-K document for a company
        
        Args:
            company_name: Name of the company
            cik: Company CIK number
            
        Returns:
            Dictionary containing document information and content
        """
        logger.info(f"Fetching 10-K for {company_name} (CIK: {cik})")
        
        # Get latest 10-K filing info
        filing_info = self.sec_client.get_latest_10k_filing(cik)
        if not filing_info or not isinstance(filing_info, dict):
            logger.error(f"Could not find 10-K filing for {company_name}")
            return None
        
        # Get the actual document content
        accession_number = filing_info.get('accessionNumber', '')
        filing_date = filing_info.get('filingDate', '')
        report_date = filing_info.get('reportDate', '')
        primary_document = filing_info.get('primaryDocument', '')
        
        if not accession_number:
            logger.error(f"Missing accession number for {company_name}")
            return None
        
        document_content = self.sec_client.get_filing_html(cik, accession_number, primary_document)
        if not document_content:
            logger.error(f"Could not fetch document content for {company_name}")
            return None
        
        return {
            'company_name': company_name,
            'cik': cik,
            'accession_number': accession_number,
            'filing_date': filing_date,
            'report_date': report_date,
            'document_content': document_content,
            'form_type': filing_info.get('form', '10-K'),
            'timestamp': datetime.now().isoformat()
        }
    
    def fetch_all_companies(self, companies: list) -> Dict[str, Optional[Dict]]:
        """
        Fetch 10-K documents for multiple companies
        
        Args:
            companies: List of company dictionaries with 'name' and 'cik' keys
            
        Returns:
            Dictionary mapping company names to their document data
        """
        results = {}
        
        for company in companies:
            company_name = company['name']
            cik = company['cik']
            
            try:
                document_data = self.fetch_latest_10k(company_name, cik)
                results[company_name] = document_data
                
                if document_data:
                    logger.info(f"✓ Successfully fetched 10-K for {company_name}")
                else:
                    logger.warning(f"✗ Failed to fetch 10-K for {company_name}")
                    
            except Exception as e:
                logger.error(f"Error fetching 10-K for {company_name}: {e}")
                logger.debug(traceback.format_exc())
                results[company_name] = None
        
        return results
    
    def extract_text_from_content(self, content: str) -> str:
        """
        Extract clean text from SEC document content
        
        Args:
            content: Raw document content
            
        Returns:
            Cleaned text content
        """
        # Remove XML tags and clean up whitespace
        import re
        
        # Remove HTML/XML tags
        text = re.sub(r'<[^>]+>', '', content)
        # Remove multiple spaces
        text = re.sub(r'\s+', ' ', text)
        # Remove excessive newlines
        text = re.sub(r'\n\n\n+', '\n\n', text)
        
        return text.strip()
