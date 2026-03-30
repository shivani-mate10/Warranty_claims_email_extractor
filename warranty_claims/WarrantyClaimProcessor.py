import os
import json
import logging
from typing import List, Dict
from datetime import datetime

# Import our modules
from GmailJSONParser import GmailJSONParser
from DatabaseManager import DatabaseManager
from AIExtractionEngine import PureAIExtractionEngine  # Your existing AI engine
import csv
from datetime import datetime

logger = logging.getLogger(__name__)

class WarrantyClaimProcessor:
    """Main processor for IMAP extracted JSON files"""
    
    def __init__(self, json_folder: str):
        self.json_folder = json_folder
        self.parser = GmailJSONParser()
        self.ai_engine = PureAIExtractionEngine()
        self.db_manager = DatabaseManager()
        # self.db_manager = DatabaseManager()
        self.db_manager.connect()
        
        # Statistics
        self.stats = {
            'total_found': 0,
            'processed': 0,
            'skipped_duplicate': 0,
            'failed': 0,
            'attachments_saved': 0
        }
    
    def get_json_files_sorted(self) -> List[Dict]:
        """Get all JSON files sorted by timestamp (oldest first)"""
        json_files = []
        
        for filename in os.listdir(self.json_folder):
            if filename.endswith('.json'):
                file_path = os.path.join(self.json_folder, filename)
                
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        email_data = json.load(f)
                    
                    # Get timestamp from JSON
                    timestamp = email_data.get('timestamp', 0)
                    
                    json_files.append({
                        'filename': filename,
                        'file_path': file_path,
                        'email_data': email_data,
                        'timestamp': timestamp
                    })
                except Exception as e:
                    logger.error(f"Error reading {filename}: {e}")
                    self.stats['failed'] += 1
        
        # Sort by timestamp (oldest first)
        json_files.sort(key=lambda x: x['timestamp'])
        
        return json_files
    
    def process_all_emails(self):
        """Process all JSON files in folder"""
        
        # Connect to database
        if not self.db_manager.connect():
            logger.error("Cannot proceed without database connection")
            return
        
        # Get sorted JSON files
        json_files = self.get_json_files_sorted()
        
        if not json_files:
            logger.warning(f"No JSON files found in {self.json_folder}")
            return
        
        self.stats['total_found'] = len(json_files)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Found {len(json_files)} email JSON files to process")
        logger.info(f"Processing in chronological order (oldest first)")
        logger.info(f"{'='*60}\n")
        
        # Process each JSON file
        for file_info in json_files:
            filename = file_info['filename']
            file_path = file_info['file_path']
            email_data = file_info['email_data']
            
            try:
                # Parse email data
                parsed_email = self.parser.parse_email(email_data)
                
                # Check if already processed (by message_id)
                if self.db_manager.email_exists(parsed_email['message_id']):
                    logger.info(f"⏭️  Skipping {filename} - Already processed (Message ID: {parsed_email['message_id']})")
                    self.stats['skipped_duplicate'] += 1
                    continue
                
                logger.info(f"\n{'='*60}")
                logger.info(f"📧 Processing: {filename}")
                logger.info(f"{'='*60}")
                logger.info(f"Subject: {parsed_email['subject']}")
                logger.info(f"From: {parsed_email['from']}")
                logger.info(f"Date: {parsed_email['date']}")
                logger.info(f"Message ID: {parsed_email['message_id']}")
                logger.info(f"Customer Name: {parsed_email['customer_name']}")
                logger.info(f"Customer Email: {parsed_email['customer_email']}")
                logger.info(f"Has Attachments: {parsed_email['has_attachments']} ({len(parsed_email['attachments'])} files)")
                logger.info(f"Body Length: {len(parsed_email['body'])} characters")
                
                # Extract using AI (only subject and body)
                extracted_data = self.ai_engine.extract_from_email(
                    parsed_email['body'],
                    filename,
                    parsed_email['subject']
                )
                
                # Save to database
                claim_id = self.db_manager.save_claim(
                    parsed_email['customer_name'],
                    parsed_email['customer_email'],
                    parsed_email['message_id'],
                    parsed_email['subject'],
                    parsed_email['date'],
                    extracted_data,
                    parsed_email['has_attachments']

                )
                
                if claim_id:
                    # Save attachments if any
                    if parsed_email['attachments']:
                        saved_attachments = self.db_manager.save_attachments(
                            claim_id, 
                            parsed_email['attachments']
                        )
                        self.stats['attachments_saved'] += saved_attachments
                    
                    self.stats['processed'] += 1
                    
                    # Show extraction summary
                    logger.info(f"\n--- EXTRACTION SUMMARY ---")
                    logger.info(f"📧 FROM PARSER (Email Headers):")
                    logger.info(f"   Name: {parsed_email['customer_name']}")
                    logger.info(f"   Email: {parsed_email['customer_email']}")
                    
                    logger.info(f"\n🤖 FROM AI (Email Body):")
                    
                    if extracted_data.get('customer_phone'):
                        logger.info(f"   Phone: {extracted_data['customer_phone']}")
                    else:
                        logger.info(f"   Phone: Not found")
                    
                    if extracted_data.get('product_model'):
                        logger.info(f"   Product: {extracted_data['product_model']}")
                    else:
                        logger.info(f"   Product: Not found")
                    
                    if extracted_data.get('purchase_date'):
                        logger.info(f"   Purchase Date: {extracted_data['purchase_date']}")
                    else:
                        logger.info(f"   Purchase Date: Not found")
                    
                    if extracted_data.get('purchase_source'):
                        logger.info(f"   Purchase Source: {extracted_data['purchase_source']}")
                    else:
                        logger.info(f"   Purchase Source: Not found")
                    
                    if extracted_data.get('complaint_text'):
                        complaint_preview = extracted_data['complaint_text'][:100]
                        if len(extracted_data['complaint_text']) > 100:
                            complaint_preview += "..."
                        logger.info(f"   Complaint: {complaint_preview}")
                    else:
                        logger.info(f"   Complaint: Not found")
                    
                    if extracted_data.get('attachments_mentioned'):
                        logger.info(f"   Attachments mentioned: Yes")
                    else:
                        logger.info(f"   Attachments mentioned: No")
                    
                    logger.info(f"\n📊 AI Confidence: {extracted_data.get('ai_confidence', 0):.2%}")
                    logger.info(f"💾 Saved to database with ID: {claim_id}")
                    logger.info(f"📎 Attachments saved: {len(parsed_email['attachments'])}")
                    
                else:
                    logger.error(f"❌ Failed to save claim to database for {filename}")
                    self.stats['failed'] += 1
                    
            except json.JSONDecodeError as e:
                logger.error(f"❌ Invalid JSON in {filename}: {e}")
                self.stats['failed'] += 1
            except Exception as e:
                logger.error(f"❌ Error processing {filename}: {e}")
                self.stats['failed'] += 1
                import traceback
                traceback.print_exc()
        
        # Print statistics
        self.print_statistics()
        
        # Close database connection
        if self.db_manager.connection:
            self.db_manager.connection.close()
            logger.info("Database connection closed")
    
    def print_statistics(self):
        """Print processing statistics"""
        logger.info(f"\n{'='*60}")
        logger.info("PROCESSING STATISTICS")
        logger.info(f"{'='*60}")
        logger.info(f"Total emails found: {self.stats['total_found']}")
        logger.info(f"✓ Successfully processed: {self.stats['processed']}")
        logger.info(f"⏭️  Skipped (duplicate): {self.stats['skipped_duplicate']}")
        logger.info(f"❌ Failed: {self.stats['failed']}")
        logger.info(f"📎 Total attachments saved: {self.stats['attachments_saved']}")
        
        if self.stats['total_found'] > 0:
            success_rate = (self.stats['processed'] / self.stats['total_found']) * 100
            logger.info(f"Success rate: {success_rate:.1f}%")
        
        logger.info(f"{'='*60}\n")
        
        # Print AI statistics
        if hasattr(self.ai_engine, 'print_statistics'):
            self.ai_engine.print_statistics()
    
    def export_to_csv(self, filename=None):
        """Export all claims and attachments to CSV files"""

        if not self.db_manager.connection:
            logger.error("MySQL Connection not available")
            return False

        if not self.db_manager.connection.is_connected():
            logger.info("Reconnecting to MySQL...")
            self.db_manager.connect()
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            claims_filename = f"claims_export_{timestamp}.csv"
            attachments_filename = f"attachments_export_{timestamp}.csv"
        else:
            claims_filename = f"claims_{filename}.csv"
            attachments_filename = f"attachments_{filename}.csv"
        
        try:
            # Export claims table
            cursor = self.db_manager.connection.cursor(dictionary=True)
            
            # Get all claims
            cursor.execute("SELECT * FROM claims ORDER BY id DESC")
            claims = cursor.fetchall()
            
            if claims:
                with open(claims_filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=claims[0].keys())
                    writer.writeheader()
                    writer.writerows(claims)
                logger.info(f"✓ Exported {len(claims)} claims to {claims_filename}")
            else:
                logger.info("No claims found to export")
            
            # Export attachments table
            cursor.execute("""
                SELECT a.*, c.customer_email, c.customer_name 
                FROM attachments a
                LEFT JOIN claims c ON a.claim_id = c.id
                ORDER BY a.id DESC
            """)
            attachments = cursor.fetchall()
            
            if attachments:
                with open(attachments_filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=attachments[0].keys())
                    writer.writeheader()
                    writer.writerows(attachments)
                logger.info(f"✓ Exported {len(attachments)} attachments to {attachments_filename}")
            else:
                logger.info("No attachments found to export")
                
            return True
            
        except Exception as e:
            logger.error(f"Error exporting to CSV: {e}")
            return False
        finally:
            if cursor:
                cursor.close()