import imaplib
import email
import os
import json
import uuid
import time
import re
from email.header import decode_header
from email.utils import parsedate_to_datetime

def extract_unread_emails():
    try:

        EMAIL = "shivanimate1001@gmail.com"
        APP_PASSWORD = "psea dbpa mzck zjrv"

        # folders
        os.makedirs("emails_json", exist_ok=True)
        os.makedirs("attachments", exist_ok=True)

        def clean_email_address(email_address):
            """Extract clean email address from 'Name <email>' format"""
            # Extract email using regex
            match = re.search(r'[\w\.-]+@[\w\.-]+', email_address)
            if match:
                return match.group(0)
            return email_address.replace(" ", "").replace("<", "").replace(">", "")

        def generate_unique_id(sender_email, date_str):
            """Generate unique ID using sender email, timestamp, and short UUID"""
            # Clean the email address to use as filename
            clean_email = clean_email_address(sender_email)
            
            # Get timestamp from email date or current time
            try:
                if date_str:
                    email_date = parsedate_to_datetime(date_str)
                    timestamp = int(email_date.timestamp())
                else:
                    timestamp = int(time.time())
            except:
                timestamp = int(time.time())
            
            # Generate short UUID (first 8 characters)
            short_uuid = str(uuid.uuid4())[:8]
            
            # Combine all parts
            unique_id = f"{clean_email}_{timestamp}_{short_uuid}"
            
            return unique_id, clean_email, timestamp

        def decode_header_value(header_value):
            """Decode email header values that might be encoded"""
            if not header_value:
                return ""
            
            decoded_parts = []
            for part, encoding in decode_header(header_value):
                if isinstance(part, bytes):
                    try:
                        if encoding:
                            decoded_parts.append(part.decode(encoding))
                        else:
                            decoded_parts.append(part.decode('utf-8', errors='ignore'))
                    except:
                        decoded_parts.append(part.decode('utf-8', errors='ignore'))
                else:
                    decoded_parts.append(str(part))
            
            return ' '.join(decoded_parts)

        # connect to gmail
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(EMAIL, APP_PASSWORD)
        mail.select("inbox")

        print("Connected to Gmail IMAP")

        # search only UNREAD emails
        status, messages = mail.search(None, "ALL")
        email_ids = messages[0].split()

        print(f"Total Unread Emails: {len(email_ids)}")

        if len(email_ids) == 0:
            print("No unread emails found!")
            mail.close()
            mail.logout()
            exit()

        # fetch all unread emails (not just last 5)
        for email_id in email_ids:
            
            status, msg_data = mail.fetch(email_id, "(RFC822)")
            raw_email = msg_data[0][1]
            
            msg = email.message_from_bytes(raw_email)
            
            # Decode headers properly
            subject = decode_header_value(msg["Subject"])
            from_email = decode_header_value(msg["From"])
            date = msg["Date"] if msg["Date"] else ""
            
            # Generate unique ID based on sender email and timestamp
            unique_id, clean_sender_email, timestamp = generate_unique_id(from_email, date)
            
            # Extract body (prefer plain text, fallback to HTML)
            body = ""
            html_body = ""
            
            # Process attachments
            attachments_info = []
            
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition", ""))
                    
                    # Extract plain text body
                    if content_type == "text/plain" and "attachment" not in content_disposition.lower():
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                body = payload.decode('utf-8', errors='ignore')
                        except:
                            body = ""
                    
                    # Extract HTML body (as fallback)
                    if content_type == "text/html" and "attachment" not in content_disposition.lower():
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                html_body = payload.decode('utf-8', errors='ignore')
                                if not body:  # Use HTML if no plain text found
                                    body = html_body
                        except:
                            pass
                    
                    # Extract attachments
                    if "attachment" in content_disposition.lower() or (part.get_filename() and "attachment" not in content_disposition.lower()):
                        filename = part.get_filename()
                        
                        if filename:
                            # Decode filename if encoded
                            filename = decode_header_value(filename)
                            
                            # Clean filename (remove invalid characters)
                            filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
                            
                            # Generate unique filename with same pattern as email
                            attachment_filename = f"{unique_id}_{filename}"
                            filepath = f"attachments/{attachment_filename}"
                            
                            # Save attachment
                            try:
                                with open(filepath, "wb") as f:
                                    f.write(part.get_payload(decode=True))
                                
                                attachments_info.append({
                                    "filename": filename,
                                    "path": filepath,
                                    "mime_type": content_type,
                                    "size": os.path.getsize(filepath)
                                })
                                
                                print(f"  - Saved attachment: {filename}")
                            except Exception as e:
                                print(f"  - Error saving attachment {filename}: {e}")
            
            else:
                # Not multipart - just get the body
                try:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body = payload.decode('utf-8', errors='ignore')
                except:
                    body = ""
            
            # If no body found, use empty string
            if not body:
                body = ""
            
            # Prepare email JSON data
            email_json = {
                "unique_id": unique_id,
                "sender_email": clean_sender_email,
                "sender_raw": from_email,
                "subject": subject,
                "date_received": date,
                "timestamp": timestamp,
                "body": body,
                "has_html_body": bool(html_body),
                "attachments": attachments_info,
                "attachment_count": len(attachments_info),
                "is_read": True,  # We're marking it as read
                "message_id": msg.get("Message-ID", "")
            }
            
            # Save email as JSON
            json_path = f"emails_json/{unique_id}.json"
            
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(email_json, f, indent=4, ensure_ascii=False)
            
            print(f"✓ Saved Email: {json_path}")
            print(f"  From: {from_email}")
            print(f"  Subject: {subject}")
            print(f"  Attachments: {len(attachments_info)}")
            print()
            
            # Mark this email as read (remove UNSEEN flag)
            mail.store(email_id, '+FLAGS', '\\Seen')

        print("\n" + "="*50)
        print(f"✓ Successfully processed {len(email_ids)} unread emails")
        print("✓ All emails marked as read")
        print("✓ JSON files saved in 'emails_json/' folder")
        print("✓ Attachments saved in 'attachments/' folder")
        print("="*50)

        # Close connection
        mail.close()
        mail.logout()
        return True
    except Exception as e:
        print(f"❌ Error in email extraction: {e}")
        import traceback
        traceback.print_exc()
        return False  

# For standalone execution (when you run this file directly)
if __name__ == "__main__":
    extract_unread_emails()
