import requests
import json
import logging

logger = logging.getLogger(__name__)

class EvaluationEngine:
    def __init__(self, model_name="llama3.1:8b", ollama_url="http://localhost:11434"):
        self.model_name = model_name
        self.base_url = ollama_url
        self.api_url = f"{ollama_url}/api/generate"

    def evaluate_claim(self, damage_text: str, constat_text: str) -> dict:
        """
        Compares the AI-generated damage description with the user-uploaded accident report (constat).
        Returns a dictionary with 'score' (0-100), 'reasoning', and 'status'.
        """
        prompt = f"""
        You are an expert insurance claim adjuster. Your job is to verify if the physical damage analysis matches the official accident report.

        [REPORT A: AI DAMAGE ANALYSIS FROM IMAGES]
        {damage_text}

        [REPORT B: ACCIDENT STATEMENT (CONSTAT)]
        {constat_text}

        INSTRUCTIONS:
        1. Compare the vehicle parts mentioned in Report A and Report B.
        2. Compare the severity and type of damage.
        3. Ignore minor differences in wording. Focus on material inconsistencies (e.g., Report A says "Front Bumper" but Report B says "Rear Bumper" -> Mismatch).
        4. Give a consistency score from 0 to 100.
            - 100: Perfect match.
            - 80-99: Minor discrepancies but same incident.
            - <80: Significant discrepancies or different parts of vehicle.
        5. Provide a brief reasoning.
        
        OUTPUT FORMAT:
        Return ONLY a JSON object with the keys "score" (integer) and "reasoning" (string). Do not add any markdown formatting or extra text.
        Example: {{"score": 85, "reasoning": "Both reports mention damage to the front bumper. Discrepancy in estimated cost is ignored."}}
        """

        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json" 
        }

        try:
            logger.info(f"Sending request to Ollama ({self.model_name})...")
            response = requests.post(self.api_url, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            generated_text = result.get("response", "")
            
            logger.info(f"Ollama Response: {generated_text}")
            
            # Parse JSON
            try:
                data = json.loads(generated_text)
                score = data.get("score", 0)
                reasoning = data.get("reasoning", "No reasoning provided.")
            except json.JSONDecodeError:
                # Fallback if model didn't output valid JSON
                logger.error("Failed to parse JSON from Ollama response.")
                return {
                    "score": 0,
                    "reasoning": "AI output format error. Manual review required.",
                    "status": "human_review"
                }

            status = "approved" if score >= 80 else "human_review"
            
            return {
                "score": score,
                "reasoning": reasoning,
                "status": status
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama Connection Error: {e}")
            return {
                "score": 0,
                "reasoning": f"System Error: Could not connect to AI engine. {str(e)}",
                "status": "human_review"
            }
        except Exception as e:
            logger.error(f"Evaluation Error: {e}")
            return {
                "score": 0,
                "reasoning": f"Internal Error: {str(e)}",
                "status": "human_review"
            }
