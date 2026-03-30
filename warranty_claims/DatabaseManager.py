import mysql.connector
from mysql.connector import Error
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Database operations with claims and attachments tables"""
    
    def __init__(self, host='127.0.0.1', port=3306, database='warranty_db', 
                 user='root', password='root1234'):
        self.config = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.connection = None
    
    def connect(self):
        """Connect to database"""
        try:
            self.connection = mysql.connector.connect(**self.config)
            logger.info("Connected to MySQL database")
            self._create_tables_if_not_exist()
            return self.connection
        except Error as e:
            logger.error(f"Database connection error: {e}")
            return None
    
    def _create_tables_if_not_exist(self):
        """Create claims and attachments tables if they don't exist"""
        try:
            cursor = self.connection.cursor()
            
            # Create claims table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS claims (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    message_id VARCHAR(255) UNIQUE NOT NULL,
                    customer_name VARCHAR(255),
                    customer_email VARCHAR(255),
                    customer_phone VARCHAR(50),
                    product_model TEXT,
                    purchase_date DATE,
                    purchase_source VARCHAR(255),
                    complaint_text TEXT,
                    attachments_mentioned BOOLEAN DEFAULT FALSE,
                    email_subject TEXT,
                    email_date DATETIME,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_message_id (message_id),
                    INDEX idx_customer_email (customer_email)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            
            # Create attachments table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS attachments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    claim_id INT NOT NULL,
                    filename VARCHAR(255),
                    file_path TEXT,
                    mime_type VARCHAR(100),
                    file_size INT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (claim_id) REFERENCES claims(id) ON DELETE CASCADE,
                    INDEX idx_claim_id (claim_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            
            self.connection.commit()
            logger.info("Tables verified/created successfully")
            
        except Error as e:
            logger.error(f"Error creating tables: {e}")
        finally:
            if cursor:
                cursor.close()
    
    def email_exists(self, message_id: str) -> bool:
        """Check if email already processed by message_id"""
        if not self.connection:
            logger.error("No database connection")
            return False
            
        try:
            cursor = self.connection.cursor()
            query = "SELECT COUNT(*) FROM claims WHERE message_id = %s"
            cursor.execute(query, (message_id,))
            count = cursor.fetchone()[0]
            return count > 0
        except Error as e:
            logger.error(f"Error checking email existence: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
    
    def save_claim(self, customer_name: str, customer_email: str, 
               message_id: str, email_subject: str, email_date: str,
               extracted_data: Dict, has_attachments: bool) -> Optional[int]:
        """Save extracted data to claims table"""
        
        if not self.connection:
            logger.error("No database connection")
            return None
            
        cursor = None
        try:
            cursor = self.connection.cursor()
            
            # Validate and format purchase date
            purchase_date = None
            if extracted_data.get('purchase_date'):
                try:
                    date_str = extracted_data['purchase_date']
                    
                    # Check if already in YYYY-MM-DD format
                    if re.match(r'\d{4}-\d{2}-\d{2}', date_str):
                        purchase_date = date_str
                    else:
                        # Try different date formats
                        for fmt in ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d', '%B %d, %Y', '%b %d, %Y']:
                            try:
                                date_obj = datetime.strptime(date_str, fmt)
                                purchase_date = date_obj.strftime('%Y-%m-%d')
                                break
                            except:
                                continue
                except:
                    purchase_date = None
            
            # Parse email date
            formatted_email_date = None
            if email_date:
                try:
                    # Try to parse email date format: "Fri, 27 Mar 2026 10:10:46 +0530"
                    date_obj = datetime.strptime(email_date, '%a, %d %b %Y %H:%M:%S %z')
                    formatted_email_date = date_obj.strftime('%Y-%m-%d %H:%M:%S')
                except:
                    try:
                        # Fallback to simpler format
                        date_obj = datetime.strptime(email_date[:25], '%a, %d %b %Y %H:%M:%S')
                        formatted_email_date = date_obj.strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        formatted_email_date = None
            
            query = """
                INSERT INTO claims (
                    message_id,
                    customer_name,
                    customer_email,
                    customer_phone,
                    product_model,
                    purchase_date,
                    purchase_source,
                    complaint_text,
                    attachments_mentioned,
                    email_subject,
                    email_date
                    
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            values = (
                message_id,
                customer_name if customer_name else None,
                customer_email if customer_email else None,
                extracted_data.get('customer_phone') if extracted_data.get('customer_phone') else None,
                extracted_data.get('product_model') if extracted_data.get('product_model') else None,
                purchase_date,
                extracted_data.get('purchase_source') if extracted_data.get('purchase_source') else None,
                extracted_data.get('complaint_text') if extracted_data.get('complaint_text') else None,
                1 if has_attachments else 0,
                email_subject if email_subject else None,
                formatted_email_date,
              
            )
            
            cursor.execute(query, values)
            self.connection.commit()
            
            claim_id = cursor.lastrowid
            logger.info(f"✓ Saved claim to database - Claim ID: {claim_id}")
            
            return claim_id
            
        except Error as e:
            logger.error(f"Database error: {e}")
            if self.connection:
                self.connection.rollback()
            return None
            
        finally:
            if cursor:
                cursor.close()
    
    def save_attachments(self, claim_id: int, attachments: List[Dict]) -> int:
        """Save attachments to attachments table"""
        
        if not self.connection or not claim_id:
            return 0
            
        if not attachments:
            return 0
            
        cursor = None
        saved_count = 0
        
        try:
            cursor = self.connection.cursor()
            
            query = """
                INSERT INTO attachments (
                    claim_id,
                    filename,
                    file_path,
                    mime_type,
                    file_size
                ) VALUES (%s, %s, %s, %s, %s)
            """
            
            for attachment in attachments:
                values = (
                    claim_id,
                    attachment.get('filename', ''),
                    attachment.get('path', ''),
                    attachment.get('mime_type', ''),
                    attachment.get('size', 0)
                )
                cursor.execute(query, values)
                saved_count += 1
            
            self.connection.commit()
            logger.info(f"✓ Saved {saved_count} attachments for Claim ID: {claim_id}")
            
        except Error as e:
            logger.error(f"Error saving attachments: {e}")
            if self.connection:
                self.connection.rollback()
        finally:
            if cursor:
                cursor.close()
        
        return saved_count