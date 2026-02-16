"""
PDF Converter
Converts document content to PDF format using ReportLab (pure Python, no system dependencies)
"""
import logging
from typing import Optional
from pathlib import Path
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib import colors
import re
import html

logger = logging.getLogger(__name__)


class PDFConverter:
    """Converts documents to PDF format using ReportLab"""
    
    # Color scheme for professional styling
    PRIMARY_COLOR = HexColor('#1a5490')
    LIGHT_GRAY = HexColor('#ecf0f1')
    DARK_GRAY = HexColor('#333333')
    
    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def convert_to_pdf(self, company_name: str, content: str, 
                      filing_date: str = "", metadata: dict = None) -> Optional[str]:
        """
        Convert document content to PDF
        
        Args:
            company_name: Name of the company
            content: Document content (text)
            filing_date: Filing date for the document
            metadata: Additional metadata to include
            
        Returns:
            Path to generated PDF file or None if conversion failed
        """
        try:
            logger.info(f"Converting {company_name} document to PDF")
            
            # Generate filename
            safe_name = company_name.replace(" ", "_").replace("/", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            pdf_filename = f"{safe_name}_10K_{timestamp}.pdf"
            pdf_path = self.output_dir / pdf_filename
            
            # Create PDF document
            doc = SimpleDocTemplate(
                str(pdf_path),
                pagesize=letter,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=0.75*inch,
                bottomMargin=0.75*inch,
                title=f"{company_name} - 10-K Report"
            )
            
            # Build story (list of elements)
            story = []
            
            # Add header
            story.extend(self._create_header(company_name, filing_date, metadata))
            
            # Add metadata section
            story.extend(self._create_metadata_section(metadata))
            
            # Add content
            story.extend(self._create_content_section(content))
            
            # Add footer
            story.append(Spacer(1, 0.3*inch))
            story.extend(self._create_footer())
            
            # Build PDF
            doc.build(story)
            
            logger.info(f"✓ PDF created: {pdf_path} ({pdf_path.stat().st_size} bytes)")
            return str(pdf_path)
            
        except Exception as e:
            logger.error(f"Failed to create PDF for {company_name}: {e}")
            return None
    
    def _create_header(self, company_name: str, filing_date: str, metadata: dict) -> list:
        """Create header section of PDF"""
        styles = getSampleStyleSheet()
        story = []
        
        # Company name - large title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=28,
            textColor=colors.whitesmoke,
            spaceAfter=6,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        # Subtitle
        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Normal'],
            fontSize=14,
            textColor=colors.whitesmoke,
            spaceAfter=12,
            alignment=TA_CENTER
        )
        
        # Create header table with blue background
        header_data = [
            [Paragraph(company_name, title_style)],
            [Paragraph("Form 10-K Annual Report", subtitle_style)],
        ]
        
        header_table = Table(header_data, colWidths=[7.5*inch])
        header_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), self.PRIMARY_COLOR),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('RIGHTPADDING', (0, 0), (-1, -1), 20),
            ('TOPPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 20),
        ]))
        
        story.append(header_table)
        story.append(Spacer(1, 0.3*inch))
        
        return story
    
    def _create_metadata_section(self, metadata: dict) -> list:
        """Create metadata section"""
        metadata = metadata or {}
        styles = getSampleStyleSheet()
        story = []
        
        # Metadata style
        meta_style = ParagraphStyle(
            'MetadataStyle',
            parent=styles['Normal'],
            fontSize=10,
            textColor=self.DARK_GRAY,
            spaceAfter=4,
            leftIndent=10
        )
        
        metadata_data = [
            [
                Paragraph(f"<b>Filing Date:</b> {metadata.get('filing_date', 'N/A')}", meta_style),
                Paragraph(f"<b>CIK:</b> {metadata.get('cik', 'N/A')}", meta_style)
            ],
            [
                Paragraph(f"<b>Accession Number:</b> {metadata.get('accession_number', 'N/A')}", meta_style),
                Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style)
            ],
        ]
        
        metadata_table = Table(metadata_data, colWidths=[3.75*inch, 3.75*inch])
        metadata_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), self.LIGHT_GRAY),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(metadata_table)
        story.append(Spacer(1, 0.3*inch))
        
        return story
    
    def _create_content_section(self, content: str) -> list:
        """Create main content section"""
        styles = getSampleStyleSheet()
        story = []
        
        # Content style
        content_style = ParagraphStyle(
            'ContentStyle',
            parent=styles['BodyText'],
            fontSize=11,
            textColor=self.DARK_GRAY,
            alignment=TA_JUSTIFY,
            spaceAfter=12,
            leading=14
        )
        
        # Clean and split content into paragraphs
        clean_content = self._clean_content(content)
        paragraphs = clean_content.split('\n\n')
        
        for para in paragraphs[:100]:  # Limit to first 100 paragraphs to keep reasonable size
            if para.strip():
                try:
                    story.append(Paragraph(para.strip(), content_style))
                except Exception as e:
                    logger.debug(f"Skipped paragraph due to: {e}")
                    continue
        
        return story
    
    def _create_footer(self) -> list:
        """Create footer section"""
        styles = getSampleStyleSheet()
        story = []
        
        footer_style = ParagraphStyle(
            'FooterStyle',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.grey,
            alignment=TA_CENTER,
            spaceAfter=4
        )
        
        story.append(Paragraph("This document was automatically generated from SEC EDGAR data.", footer_style))
        story.append(Paragraph("Source: https://www.sec.gov/edgar/", footer_style))
        
        return story
    
    def _clean_content(self, content: str) -> str:
        """
        Clean content for PDF display
        
        Args:
            content: Raw content
            
        Returns:
            Cleaned content
        """
        # Remove HTML tags
        content = re.sub(r'<[^>]+>', '', content)
        
        # Decode HTML entities
        content = html.unescape(content)
        
        # Remove multiple spaces
        content = re.sub(r' +', ' ', content)
        
        # Clean up newlines
        content = re.sub(r'\n\n\n+', '\n\n', content)
        
        return content.strip()
    
    def batch_convert(self, documents: dict) -> dict:
        """
        Convert multiple documents to PDF
        
        Args:
            documents: Dictionary mapping company names to document data
            
        Returns:
            Dictionary mapping company names to PDF file paths
        """
        results = {}
        
        for company_name, doc_data in documents.items():
            if doc_data is None:
                logger.warning(f"Skipping {company_name} - no document data")
                results[company_name] = None
                continue
            
            pdf_path = self.convert_to_pdf(
                company_name,
                doc_data['document_content'],
                doc_data.get('filing_date', ''),
                metadata={
                    'cik': doc_data.get('cik'),
                    'accession_number': doc_data.get('accession_number'),
                    'filing_date': doc_data.get('filing_date')
                }
            )
            results[company_name] = pdf_path
        
        return results
