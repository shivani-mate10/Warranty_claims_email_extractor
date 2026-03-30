import json
import re
import base64
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

class GmailJSONParser:
    """Parse IMAP extracted JSON format to extract email content"""
    
    @staticmethod
    def parse_email(json_data: Dict) -> Dict:
        """
        Parse IMAP JSON format and extract email components
        
        Expected JSON structure:
        {
            "unique_id": "sender_email_timestamp_uuid",
            "sender_email": "email@domain.com",
            "sender_raw": "Name <email@domain.com>",
            "subject": "Email Subject",
            "date_received": "Date string",
            "timestamp": 1234567890,
            "body": "Email body content",
            "has_html_body": true/false,
            "attachments": [
                {
                    "filename": "file.pdf",
                    "path": "attachments/unique_id_file.pdf",
                    "mime_type": "application/pdf",
                    "size": 1234
                }
            ],
            "attachment_count": 1,
            "is_read": true,
            "message_id": "<unique@mail.gmail.com>"
        }
        
        Returns: {
            'subject': str,
            'from': str,
            'body': str,
            'snippet': str,
            'attachments': List[Dict],
            'has_attachments': bool,
            'customer_name': str,
            'customer_email': str,
            'message_id': str,
            'timestamp': int
        }
        """
        
        # Extract basic fields (direct from IMAP JSON structure)
        subject = json_data.get('subject', '')
        from_raw = json_data.get('sender_raw', '')
        from_email = json_data.get('sender_email', '')
        body = json_data.get('body', '')
        date = json_data.get('date_received', '')
        timestamp = json_data.get('timestamp', 0)
        message_id = json_data.get('message_id', '')
        
        # Use body as snippet (first 100 chars)
        snippet = body[:200] if body else ''
        
        # Extract attachments
        attachments = json_data.get('attachments', [])
        
        # Format attachments for database
        formatted_attachments = []
        for attachment in attachments:
            formatted_attachments.append({
                'filename': attachment.get('filename', ''),
                'path': attachment.get('path', ''),
                'mime_type': attachment.get('mime_type', ''),
                'size': attachment.get('size', 0)
            })
        
        # Extract customer name and email from From header
        customer_name, customer_email = GmailJSONParser._extract_customer_info(
            from_raw, from_email, body
        )
        
        return {
            'subject': subject,
            'from': from_raw,
            'from_email': from_email,
            'date': date,
            'timestamp': timestamp,
            'body': body if body else snippet,
            'snippet': snippet,
            'attachments': formatted_attachments,
            'has_attachments': len(formatted_attachments) > 0,
            'message_id': message_id,
            'customer_name': customer_name,
            'customer_email': customer_email
        }
    
    @staticmethod
    def _extract_customer_info(from_raw: str, from_email: str, body: str) -> Tuple[str, str]:
        """Extract customer name and email from From header and email body"""
        customer_name = ""
        customer_email = from_email if from_email else ""
        
        # Extract name from From header
        # Pattern: "Name <email>" or just "Name"
        name_match = re.search(r'^([^<]+)', from_raw)
        if name_match:
            potential_name = name_match.group(1).strip()
            # Remove quotes if present
            potential_name = potential_name.strip('"\'')
            # Check if it's not just an email
            if '@' not in potential_name and potential_name:
                customer_name = potential_name
        
        # If no name found in header, try to find in body signature
        if not customer_name and body:
            # Look for common signature patterns
            lines = body.split('\n')
            for line in lines[:20]:  # Check first 20 lines
                line = line.strip()
                # Look for patterns like "Regards, Name" or "Sincerely, Name"
                if any(pattern in line.lower() for pattern in ['regards', 'sincerely', 'thanks', 'best', 'from:']):
                    # Extract name after the pattern
                    parts = re.split(r'[,:]', line)
                    if len(parts) > 1:
                        potential_name = parts[-1].strip()
                        if potential_name and len(potential_name.split()) <= 3:  # Likely a name
                            # Check it's not an email
                            if '@' not in potential_name:
                                customer_name = potential_name
                                break
        
        # If still no name, try to extract from email
        if not customer_name and customer_email:
            # Use part before @ as name
            customer_name = customer_email.split('@')[0].replace('.', ' ').replace('_', ' ').title()
        
        return customer_name, customer_email