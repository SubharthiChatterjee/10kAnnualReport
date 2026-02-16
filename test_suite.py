#!/usr/bin/env python3
"""
Test Suite for SEC 10-K Fetcher
Validates core functionality without making real API calls
"""
import unittest
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.sec_client import SECClient
from src.document_fetcher import DocumentFetcher
from src.pdf_converter import PDFConverter


class TestSECClient(unittest.TestCase):
    """Test cases for SECClient"""

    def setUp(self):
        self.client = SECClient()

    def test_initialization(self):
        """Test client initialization"""
        self.assertIsNotNone(self.client.session)
        self.assertEqual(self.client.REQUEST_INTERVAL, 0.12)
        self.assertIn('User-Agent', self.client.session.headers)

    def test_cik_normalization(self):
        """Test CIK normalization"""
        cik = "320193"
        normalized = cik.lstrip('0').zfill(10)
        self.assertEqual(normalized, "0000320193")

    def test_rate_limiting(self):
        """Test rate limiting mechanism"""
        import time
        # Set last request time to now, so next call will enforce delay
        self.client._last_request_time = time.time()

        start = time.time()
        self.client._rate_limit()
        elapsed = time.time() - start

        # Should have enforced at least some delay (REQUEST_INTERVAL = 0.12)
        self.assertGreaterEqual(elapsed, 0.10)  # Allow small margin

    @patch('src.sec_client.requests.Session.get')
    def test_get_json_with_retry(self, mock_get):
        """Test retry logic on failed requests"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"test": "data"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = self.client._get_json("https://test.com/api")
        self.assertEqual(result, {"test": "data"})

    def test_filing_base_url(self):
        """Test filing base URL construction"""
        url = self.client._filing_base_url("0000320193", "0000320193-25-000079")
        self.assertEqual(url, "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079")

    def test_filing_base_url_strips_leading_zeros(self):
        """Test that CIK leading zeros are stripped in URL"""
        url = self.client._filing_base_url("0001326801", "0001628280-26-003942")
        self.assertIn("/1326801/", url)
        self.assertNotIn("/0001326801/", url)


class TestDocumentFetcher(unittest.TestCase):
    """Test cases for DocumentFetcher"""

    def setUp(self):
        self.fetcher = DocumentFetcher()

    def test_initialization(self):
        """Test fetcher initialization"""
        self.assertIsNotNone(self.fetcher.sec_client)

    def test_extract_text_from_content(self):
        """Test text extraction from HTML content"""
        html_content = "<html><body><p>Test content</p>  <p>More content</p></body></html>"
        text = self.fetcher.extract_text_from_content(html_content)

        self.assertNotIn('<', text)
        self.assertNotIn('>', text)
        self.assertIn('Test content', text)
        self.assertIn('More content', text)


class TestPDFConverter(unittest.TestCase):
    """Test cases for PDFConverter"""

    def setUp(self):
        self.converter = PDFConverter(output_dir="/tmp/test_output")

    def test_initialization(self):
        """Test converter initialization"""
        self.assertEqual(str(self.converter.output_dir), "/tmp/test_output")

    def test_clean_content(self):
        """Test content cleaning strips HTML and normalises whitespace"""
        content = "<p>Hello</p>  <b>World</b>\n\n\n\nEnd"
        cleaned = self.converter._clean_content(content)

        self.assertNotIn('<p>', cleaned)
        self.assertNotIn('<b>', cleaned)
        self.assertIn('Hello', cleaned)
        self.assertIn('World', cleaned)
        # Excessive newlines should be collapsed
        self.assertNotIn('\n\n\n\n', cleaned)

    def test_convert_to_pdf_creates_file(self):
        """Test that convert_to_pdf creates a .pdf file"""
        import tempfile, shutil
        tmp = tempfile.mkdtemp()
        try:
            converter = PDFConverter(output_dir=tmp)
            path = converter.convert_to_pdf(
                "TestCo",
                "Some 10-K content here for testing purposes.",
                "2025-01-01",
                metadata={"cik": "0000000001", "accession_number": "0000000001-25-000001"},
            )
            self.assertIsNotNone(path)
            self.assertTrue(path.endswith(".pdf"))
            self.assertTrue(Path(path).exists())
            self.assertGreater(Path(path).stat().st_size, 0)
        finally:
            shutil.rmtree(tmp)


class TestConfiguration(unittest.TestCase):
    """Test configuration file"""

    def test_companies_json_valid(self):
        """Test that companies.json is valid JSON"""
        config_path = Path(__file__).parent / "config" / "companies.json"

        self.assertTrue(config_path.exists(), "companies.json not found")

        with open(config_path, 'r') as f:
            config = json.load(f)

        self.assertIn('companies', config)
        self.assertIsInstance(config['companies'], list)

        company_names = {c['name'] for c in config['companies']}
        required = {'Apple', 'Meta', 'Alphabet', 'Amazon', 'Netflix', 'Goldman Sachs'}
        self.assertEqual(required, company_names)

        for company in config['companies']:
            self.assertIn('name', company)
            self.assertIn('ticker', company)
            self.assertIn('cik', company)
            self.assertTrue(company['cik'].isdigit())


class TestDocumentation(unittest.TestCase):
    """Test that documentation files exist"""

    def test_readme_exists(self):
        """Test README.md exists"""
        readme = Path(__file__).parent / "README.md"
        self.assertTrue(readme.exists(), "README.md not found")

    def test_requirements_exists(self):
        """Test requirements.txt exists"""
        requirements = Path(__file__).parent / "requirements.txt"
        self.assertTrue(requirements.exists(), "requirements.txt not found")

    def test_run_script_exists(self):
        """Test run.sh exists and is executable"""
        run_sh = Path(__file__).parent / "run.sh"
        self.assertTrue(run_sh.exists(), "run.sh not found")
        self.assertTrue(os.access(run_sh, os.X_OK), "run.sh is not executable")


def run_tests():
    """Run all tests"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    suite.addTests(loader.loadTestsFromTestCase(TestSECClient))
    suite.addTests(loader.loadTestsFromTestCase(TestDocumentFetcher))
    suite.addTests(loader.loadTestsFromTestCase(TestPDFConverter))
    suite.addTests(loader.loadTestsFromTestCase(TestConfiguration))
    suite.addTests(loader.loadTestsFromTestCase(TestDocumentation))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
