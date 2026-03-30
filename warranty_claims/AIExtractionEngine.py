import os
import json
import ollama
from typing import Dict
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)




class PureAIExtractionEngine:
    """
    Pure AI extraction using Ollama LLM
    Only extracts fields not available from headers
    """

    def __init__(self, model='llama3.2:1b', tempurature=0.1):
        self.model = model
        self.extraction_stats = {
            'total_processed': 0,
            'successful_extractions': 0,
            'confidence_scores': []
        }

    def extract_from_email(self, email_content: str, email_filename: str = "", 
                          email_subject: str = "") -> Dict:

        self.extraction_stats['total_processed'] += 1
        
        # Create context with only subject and body (no from field)
        context = f"Subject: {email_subject}\n\n{email_content}"

        prompt = f"""
        You are an AI warranty claim extraction system.

        Analyze the email and extract structured information.

        EMAIL FILENAME: {email_filename}

        EMAIL CONTEXT:
        {context}

        TASK:

        Extract the following fields from email body only.

        RULES:

        - Extract information that is clearly present in body
        - You may interpret natural language (example: "I purchased Dell Inspiron on Jan 10 2024")
        - Do NOT generate fake values
        - Do NOT create phone numbers
        - Do NOT create product models
        - Do NOT create dates
        - If field is not present → null
        - Use reasoning to understand product, complaint, and purchase details
        - Return only JSON

        FIELDS:

        customer_phone → only if present in body, else null  
        product_model → extract full product name and model number exactly as written, do not shorten product name
        purchase_date → convert to YYYY-MM-DD  
        purchase_source → store or website mentioned in body  
        complaint_text →summarize customer  issue  
        
        RETURN:

        {{
            "customer_phone": null,
            "product_model": "",
            "purchase_date": "",
            "purchase_source": "",
            "complaint_text": "",
            "ai_confidence": 0.0,
            "extraction_notes": ""
        }}

        CONFIDENCE:

        0.9 → clear extraction  
        0.7 → reasonable extraction  
        0.5 → uncertain  
        0.3 → weak
        """
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ],
                options={
                    'temperature': 0,
                    'top_p': 0.8,
                    'num_predict': 512
                },
                format="json"
            )

            content = response['message']['content']

            try:
                extracted = json.loads(content)
            except:
                logger.error(f"Invalid JSON for {email_filename}")
                return self._create_empty_extraction("Invalid JSON returned")
            
            self._log_extraction_results(email_filename, extracted)

            if (
                extracted.get('product_model') or
                extracted.get('complaint_text')
            ):
                self.extraction_stats['successful_extractions'] += 1
                self.extraction_stats['confidence_scores'].append(
                    extracted.get('ai_confidence', 0)
                )

            return extracted

        except Exception as e:
            logger.error(f"AI extraction error for {email_filename}: {e}")
            return self._create_empty_extraction(str(e))

    def _create_empty_extraction(self, error_msg: str) -> Dict:
        return {
            "customer_phone": "",
            "product_model": "",
            "purchase_date": "",
            "purchase_source": "",
            "complaint_text": "",
            "ai_confidence": 0.0,
            "extraction_notes": error_msg
        }

    def _log_extraction_results(self, filename: str, extracted: Dict):

        logger.info(f"\n{'='*60}")
        logger.info(f"AI EXTRACTION RESULTS: {filename}")
        logger.info(f"{'='*60}")

        logger.info(f"Phone: {extracted.get('customer_phone', 'NOT FOUND')}")
        logger.info(f"Product: {extracted.get('product_model', 'NOT FOUND')}")
        logger.info(f"Purchase Date: {extracted.get('purchase_date', 'NOT FOUND')}")
        logger.info(f"Purchase Source: {extracted.get('purchase_source', 'NOT FOUND')}")
        logger.info(f"Complaint: {extracted.get('complaint_text', 'NOT FOUND')}")
        # logger.info(f"Attachments: {extracted.get('attachments_mentioned', False)}")
        logger.info(f"AI Confidence: {extracted.get('ai_confidence', 0):.2%}")

        if extracted.get('extraction_notes'):
            logger.info(f"Notes: {extracted.get('extraction_notes')}")

        logger.info(f"{'='*60}\n")

    def print_statistics(self):

        logger.info("\n" + "="*60)
        logger.info("AI EXTRACTION STATISTICS")
        logger.info("="*60)

        logger.info(f"Total emails processed: {self.extraction_stats['total_processed']}")
        logger.info(f"Successful extractions: {self.extraction_stats['successful_extractions']}")

        if self.extraction_stats['successful_extractions'] > 0:

            success_rate = (
                self.extraction_stats['successful_extractions'] /
                self.extraction_stats['total_processed']
            ) * 100

            logger.info(f"Success rate: {success_rate:.1f}%")

            if self.extraction_stats['confidence_scores']:
                avg_conf = sum(
                    self.extraction_stats['confidence_scores']
                ) / len(self.extraction_stats['confidence_scores'])

                logger.info(f"Average AI confidence: {avg_conf:.2%}")

        logger.info("="*60)






