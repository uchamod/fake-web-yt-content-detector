import json
import logging
import asyncio
import re
from typing import Dict, Any, List
import google.generativeai as genai
from config import config
from datetime import datetime

logger = logging.getLogger(__name__)
current_date = datetime.now().strftime("%B %d, %Y")
class ContentAnalyzer:
    def __init__(self):
        # Initialize only Gemini
        genai.configure(api_key=config.GEMINI_API_KEY)
        
        # Configure Gemini models
        self.gemini_pro = genai.GenerativeModel('gemini-3.5-flash')
        
        # Safety settings to ensure proper analysis
        self.safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]
        
        # Generation config for consistent output
        self.generation_config = genai.GenerationConfig(
            temperature=0.1,
            top_p=0.95,
            top_k=40,
            max_output_tokens=4096,
        )
        
    def get_analysis_prompt(self, content: str) -> str:
        """Create the prompt for AI analysis"""
        return f"""You are a fact-checking assistant specialized in analyzing content related to Sri Lanka and global affairs.
Analyze the following content with high precision and objectivity.
IMPORTANT CONTEXT:
- The current year is 2026
- Events mentioned as happening in 2025 or 2026 are CURRENT or PAST events, NOT future events
- Use your knowledge up to the present date ({current_date}) to verify claims
- If content mentions dates in 2025-2026, they should be evaluated as current/recent events
IMPORTANT: You MUST return ONLY a valid JSON object. No other text, no markdown, just the JSON.

Requirements:
1. Extract ALL important factual claims from the content
2. Verify each claim using your knowledge of current web data
3. ALWAYS prefer these authoritative sources:
   - Sri Lankan government websites (www.gov.lk)
   - Department of Census and Statistics Sri Lanka
   - Central Bank of Sri Lanka reports
   - World Bank data and reports
   - IMF reports and data
   - Peer-reviewed research papers
   - Reuters, AP, and other reputable news agencies
4. For each claim provide:
   - claim: The specific factual statement being verified
   - verdict: Must be one of: "TRUE", "FALSE", "MISLEADING", "PARTIALLY TRUE", "UNVERIFIED"
   - confidence: A number between 0.0 and 1.0 indicating confidence level
   - evidence: Detailed explanation with specific source references

5. Calculate overall scores (0-100):
   - truthfulness_score: How truthful is the overall content (0=completely false, 100=completely true)
   - evidence_quality: Quality of evidence presented in the content (0=no evidence, 100=excellent evidence)
   - practical_feasibility: How feasible/practical are the claims made (0=impossible, 100=highly feasible)

6. Identify misleading statements:
   - List any misleading statements, manipulation techniques, or logical fallacies found
   - Explain why they are misleading

7. Provide an overall_assessment summarizing the content's reliability

Content to analyze:
{content[:8000]}

Remember: Return ONLY the JSON object, no other text."""

    async def analyze_with_gemini(self, content: str) -> Dict[str, Any]:
        """Analyze content using Google Gemini with improved error handling"""
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                prompt = self.get_analysis_prompt(content)
                
                # Generate response
                response = self.gemini_pro.generate_content(
                    prompt,
                    generation_config=self.generation_config,
                    safety_settings=self.safety_settings,
                    tools=[{
                    "google_search_retrieval": {}
                }]  # Enable web search for current information
                )
                
                if not response.text:
                    raise ValueError("Empty response from Gemini")
                
                # Get raw text
                result_text = response.text.strip()
                
                # Log first 200 chars for debugging
                logger.info(f"Gemini response (attempt {attempt + 1}): {result_text[:200]}...")
                
                # Clean the response
                cleaned_text = self.clean_json_response(result_text)
                
                # Try to parse with multiple strategies
                try:
                    result = json.loads(cleaned_text)
                    logger.info(f"Successfully analyzed content on attempt {attempt + 1}")
                    return result
                except json.JSONDecodeError as parse_error:
                    logger.warning(f"Parse attempt {attempt + 1} failed: {parse_error}")
                    
                    # On last attempt, try to extract partial data
                    try:
                    # Attempt to fix by replacing problematic characters
                        fixed_text = cleaned_text.replace('\n', ' ').replace('\r', '')
                        fixed_text = re.sub(r'(?<!\\)"([^"]*?)(?<!\\)"', r'"\1"', fixed_text)
                        result = json.loads(fixed_text)
                        logger.info(f"Fixed JSON on attempt {attempt + 1}")
                        return result
                    except:
                        pass
                
                # If this is the last attempt, extract partial data
                if attempt == max_retries - 1:
                    logger.warning("All parse attempts failed, extracting partial data")
                    return self.extract_partial_data(cleaned_text)
                
                # Wait before retry
                await asyncio.sleep(retry_delay)
                retry_delay *= 2
            except Exception as e:
                logger.error(f"Gemini API call failed on attempt {attempt + 1}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2
               
        return {
            "error": "Analysis failed after all retry attempts",
            "claims": [],
            "truthfulness_score": 0,
            "evidence_quality": 0,
            "practical_feasibility": 0,
            "misleading_statements": [],
            "overall_assessment": "Failed to analyze content after multiple attempts"
        }
    
    def clean_json_response(self, text: str) -> str:
        """Enhanced JSON cleaning for Gemini responses"""
        if not text:
            return "{}"
            
        # Log the raw response for debugging
        logger.debug(f"Raw Gemini response: {text[:500]}...")
        
        # Step 1: Remove markdown code blocks
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text)
        
        # Step 2: Extract JSON object
        start_idx = text.find('{')
        end_idx = text.rfind('}')
        
        if start_idx == -1 or end_idx == -1:
            logger.error("No JSON object found in response")
            return "{}"
        
        text = text[start_idx:end_idx + 1]
        
        # Step 3: Fix common JSON issues
        # Remove newlines and excessive spaces
        text = re.sub(r'\n\s*', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        
        # Fix unescaped quotes within strings
        # This is complex, so we'll use a try-parse approach
        
        # Step 4: Try to fix trailing commas
        text = re.sub(r',\s*}', '}', text)
        text = re.sub(r',\s*]', ']', text)
        
        # Step 5: Fix missing quotes around keys
        text = re.sub(r'([{,])\s*(\w+)\s*:', r'\1"\2":', text)
        
        # Step 6: Fix single quotes (convert to double)
        # This is risky, only do if JSON is still invalid
        
        return text.strip()
    
    def safe_parse_json(self, text: str) -> Dict[str, Any]:
        """Multiple strategies to parse JSON"""
        strategies = [
            # Strategy 1: Direct parse after cleaning
            lambda t: json.loads(t),
            
            # Strategy 2: Parse with ast.literal_eval (handles some edge cases)
            lambda t: json.loads(json.dumps(eval(t))),
            
            # Strategy 3: Fix using regex for specific issues
            lambda t: json.loads(re.sub(r'(?<!\\)"([^"]*?)(?<!\\)"', r'"\1"', t)),
            
            # Strategy 4: Aggressive cleaning
            lambda t: json.loads(re.sub(r'[^\x20-\x7E]', '', t)),
        ]
        
        for i, strategy in enumerate(strategies, 1):
            try:
                result = strategy(text)
                logger.info(f"JSON parsed successfully with strategy {i}")
                return result
            except Exception as e:
                logger.debug(f"Strategy {i} failed: {e}")
                continue
        
        raise ValueError("All JSON parsing strategies failed")


    async def analyze_content(self, content: str) -> Dict[str, Any]:
        """Main analysis method - Gemini only"""
        if not content or len(content) < 50:
            return {
                "error": "Insufficient content for analysis",
                "claims": [],
                "truthfulness_score": 0,
                "evidence_quality": 0,
                "practical_feasibility": 0,
                "misleading_statements": [],
                "overall_assessment": "Not enough content to analyze"
            }
        
        try:
            result = await self.analyze_with_gemini(content)
            
            # Validate and clean result
            result = self.validate_result(result)
            return result
            
        except Exception as e:
            logger.error(f"Content analysis failed: {e}")
            return {
                "error": f"Analysis failed: {str(e)}",
                "claims": [],
                "truthfulness_score": 0,
                "evidence_quality": 0,
                "practical_feasibility": 0,
                "misleading_statements": [],
                "overall_assessment": f"Analysis failed due to an error: {str(e)}"
            }
    
    def validate_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and clean the analysis result"""
        default_result = {
            "claims": [],
            "truthfulness_score": 0,
            "evidence_quality": 0,
            "practical_feasibility": 0,
            "misleading_statements": [],
            "overall_assessment": "No valid analysis available"
        }
        
        # Ensure all required fields exist
        validated = default_result.copy()
        validated.update({k: v for k, v in result.items() if k in validated})
        
        # Validate claims
        if "claims" in result and isinstance(result["claims"], list):
            validated_claims = []
            for claim in result["claims"]:
                if isinstance(claim, dict):
                    validated_claim = {
                        "claim": str(claim.get("claim", "")),
                        "verdict": self.validate_verdict(str(claim.get("verdict", "UNVERIFIED"))),
                        "confidence": self.validate_confidence(claim.get("confidence", 0.0)),
                        "evidence": str(claim.get("evidence", ""))
                    }
                    validated_claims.append(validated_claim)
            validated["claims"] = validated_claims
        
        # Validate scores (0-100)
        for score_field in ["truthfulness_score", "evidence_quality", "practical_feasibility"]:
            if score_field in validated:
                try:
                    validated[score_field] = max(0, min(100, int(validated[score_field])))
                except (ValueError, TypeError):
                    validated[score_field] = 0
        
        # Validate misleading statements
        if "misleading_statements" in validated:
            if not isinstance(validated["misleading_statements"], list):
                validated["misleading_statements"] = [str(validated["misleading_statements"])]
            validated["misleading_statements"] = [str(s) for s in validated["misleading_statements"]]
        
        # Validate overall assessment
        if "overall_assessment" not in validated or not validated["overall_assessment"]:
            validated["overall_assessment"] = "Assessment not available"
        
        return validated
    
    def validate_verdict(self, verdict: str) -> str:
        """Validate verdict is one of the allowed values"""
        allowed_verdicts = ["TRUE", "FALSE", "MISLEADING", "PARTIALLY TRUE", "UNVERIFIED"]
        verdict_upper = verdict.upper()
        if verdict_upper in allowed_verdicts:
            return verdict_upper
        return "UNVERIFIED"
    
    def validate_confidence(self, confidence: Any) -> float:
        """Validate confidence is between 0 and 1"""
        try:
            conf = float(confidence)
            return max(0.0, min(1.0, conf))
        except (ValueError, TypeError):
            return 0.0

    def extract_partial_data(self, text: str) -> Dict[str, Any]:
        """Extract whatever data we can from malformed JSON"""
        result = {
            "claims": [],
            "truthfulness_score": 0,
            "evidence_quality": 0,
            "practical_feasibility": 0,
            "misleading_statements": [],
            "overall_assessment": "Failed to parse complete analysis"
        }
        
        # Try to extract individual fields using regex
        try:
            # Extract scores
            truthfulness = re.search(r'"truthfulness_score":\s*(\d+)', text)
            if truthfulness:
                result['truthfulness_score'] = int(truthfulness.group(1))
            
            evidence = re.search(r'"evidence_quality":\s*(\d+)', text)
            if evidence:
                result['evidence_quality'] = int(evidence.group(1))
            
            feasibility = re.search(r'"practical_feasibility":\s*(\d+)', text)
            if feasibility:
                result['practical_feasibility'] = int(feasibility.group(1))
            
            # Extract claims array
            claims_match = re.search(r'"claims":\s*\[(.*?)\](?=\s*[,}])', text, re.DOTALL)
            if claims_match:
                claims_text = claims_match.group(1)
                # Try to find individual claims
                claim_objects = re.finditer(r'\{[^}]*\}', claims_text)
                for claim_obj in claim_objects:
                    claim_data = claim_obj.group(0)
                    claim = {}
                    
                    claim_text = re.search(r'"claim":\s*"([^"]*)"', claim_data)
                    if claim_text:
                        claim['claim'] = claim_text.group(1)
                    
                    verdict_text = re.search(r'"verdict":\s*"([^"]*)"', claim_data)
                    if verdict_text:
                        claim['verdict'] = verdict_text.group(1)
                    
                    if claim:
                        claim.setdefault('verdict', 'UNVERIFIED')
                        claim.setdefault('confidence', 0.5)
                        claim.setdefault('evidence', '')
                        result['claims'].append(claim)
            
            # Extract overall assessment
            assessment = re.search(r'"overall_assessment":\s*"([^"]*)"', text)
            if assessment:
                result['overall_assessment'] = assessment.group(1)
                
        except Exception as e:
            logger.error(f"Partial data extraction failed: {e}")
        
        return result
    def get_error_response(self, error_msg: str) -> Dict[str, Any]:
        """Return a structured error response"""
        return {
            "error": error_msg,
            "claims": [],
            "truthfulness_score": 0,
            "evidence_quality": 0,
            "practical_feasibility": 0,
            "misleading_statements": [],
            "overall_assessment": f"Analysis failed: {error_msg}"
        }
# Initialize analyzer
content_analyzer = ContentAnalyzer()