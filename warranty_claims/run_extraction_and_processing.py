#!/usr/bin/env python3
"""
Main orchestrator for email extraction and warranty claim processing
Combines IMAP extraction with AI processing and database storage
"""

import os
import sys
import logging
import time
from datetime import datetime

# Add paths if needed
sys.path.append(os.path.dirname(os.path.abspath(__file__)))



import subprocess



# Import your modules
from WarrantyClaimProcessor import WarrantyClaimProcessor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'warranty_processing_{datetime.now().strftime("%Y%m%d")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
IMAP_SCRIPT_PATH = "imap_extractor.py"  # Path to your IMAP extraction script
EMAILS_JSON_FOLDER = "emails_json"  # Folder where IMAP script saves JSON files
ATTACHMENTS_FOLDER = "attachments"  # Folder where attachments are saved

def run_imap_extraction():
    """Run the IMAP extraction script to fetch unread emails"""
    
    logger.info("="*60)
    logger.info("STEP 1: Running IMAP Email Extraction")
    logger.info("="*60)
    
   
    try:
        # Assuming you've refactored your IMAP script to have a function
        from imap_extractor import extract_unread_emails
        
        logger.info("Starting IMAP extraction...")
        result = extract_unread_emails()
        
        if result:
            logger.info(f"✓ IMAP extraction completed successfully")
            logger.info(f"  Emails saved to: {EMAILS_JSON_FOLDER}/")
            return True
        else:
            logger.error("✗ IMAP extraction failed")
            return False
            
    except ImportError:
        
        logger.info("Running IMAP extraction as subprocess...")
        
        try:
            result = subprocess.run(
                [sys.executable, IMAP_SCRIPT_PATH],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                logger.info("✓ IMAP extraction completed successfully")
                logger.info(result.stdout)
                return True
            else:
                logger.error(f"✗ IMAP extraction failed with code: {result.returncode}")
                logger.error(f"Error: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("✗ IMAP extraction timed out after 5 minutes")
            return False
        except Exception as e:
            logger.error(f"✗ Error running IMAP extraction: {e}")
            return False

def run_claim_processing():
    """Run the warranty claim processing on extracted emails"""
    
    logger.info("\n" + "="*60)
    logger.info("STEP 2: Processing Warranty Claims")
    logger.info("="*60)
    
    # Check if there are JSON files to process
    if not os.path.exists(EMAILS_JSON_FOLDER):
        logger.warning(f"Folder '{EMAILS_JSON_FOLDER}' does not exist!")
        logger.warning("No emails to process.")
        return False
    
    json_files = [f for f in os.listdir(EMAILS_JSON_FOLDER) if f.endswith('.json')]
    
    if not json_files:
        logger.warning(f"No JSON files found in '{EMAILS_JSON_FOLDER}'")
        logger.warning("Nothing to process.")
        return False
    
    logger.info(f"Found {len(json_files)} email files to process")
    
    # Initialize and run processor
    try:
        processor = WarrantyClaimProcessor(EMAILS_JSON_FOLDER)
        processor.process_all_emails()


        if processor.stats['processed'] > 0:
            processor.export_to_csv()

        processor.db_manager.connection.close()
                
        return True
        # return True
    except Exception as e:
        logger.error(f"Error during claim processing: {e}")
        import traceback
        traceback.print_exc()
        return False
    

def main():
    """Main orchestration function"""
    
    
    logger.info("WARRANTY CLAIM AUTOMATION SYSTEM")
    logger.info(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    
    start_time = time.time()
    
    # Step 1: Extract emails from Gmail
    extraction_success = run_imap_extraction()
    
    if not extraction_success:
        logger.error("\n❌ Email extraction failed. Aborting processing.")
        sys.exit(1)
    
    # Step 2: Process claims from extracted emails
    processing_success = run_claim_processing()
    
    # Calculate total time
    elapsed_time = time.time() - start_time
    
    logger.info("\n" + "="*60)
    logger.info("PROCESSING SUMMARY")
    logger.info("="*60)
    logger.info(f"Email Extraction: {'✓ Success' if extraction_success else '✗ Failed'}")
    logger.info(f"Claim Processing: {'✓ Success' if processing_success else '✗ Failed'}")
    logger.info(f"Total Time: {elapsed_time:.2f} seconds")
    logger.info("="*60)
    
    if extraction_success and processing_success:
        logger.info("\n✅ All operations completed successfully!")
        sys.exit(0)
    else:
        logger.error("\n❌ Some operations failed. Check logs for details.")
        sys.exit(1)

if __name__ == "__main__":
    main()