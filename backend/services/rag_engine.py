import requests
import json
import logging

logger = logging.getLogger(__name__)

class RAGEngine:
    def __init__(self, model_name="llama3.1:8b", ollama_url="http://localhost:11434"):
        self.model_name = model_name
        self.api_url = f"{ollama_url}/api/chat"

    def chat(self, user_claims: list, message: str) -> str:
        """
        Chat with the RAG engine about the user's claims.
        """
        # 1. Construct Context from Claims
        context_str = "USER CLAIMS HISTORY:\n"
        for claim in user_claims:
            context_str += f"- Claim ID: {claim.get('id', 'N/A')}\n"
            context_str += f"  Date: {claim.get('date', 'N/A')}\n"
            context_str += f"  Status: {claim.get('status', 'Unknown')}\n"
            context_str += f"  Damage Description: {claim.get('damage_description', 'N/A')}\n"
            context_str += f"  AI Assessment: {claim.get('ai_reasoning', 'N/A')}\n"
            context_str += "---\n"

        # 2. specific system prompt
        system_prompt = f"""
        You are an intelligent Insurance Assistant for 'GenID Safe'.
        Your goal is to help the user understand their claims, status, and policy details based on the provided context.
        
        {context_str}
        
        INSTRUCTIONS:
        - Answer the user's question based *only* on the provided claim history.
        - If the user asks about a specific claim, refer to it by ID or Date.
        - Be polite, professional, and helpful.
        - If you don't know the answer or it's not in the context, say "I don't have that information available."
        - Keep answers concise (max 3-4 sentences unless detailed explanation is needed).
        """

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message}
            ],
            "stream": False
        }

        try:
            logger.info(f"Sending chat request to Ollama ({self.model_name})...")
            response = requests.post(self.api_url, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            return result.get("message", {}).get("content", "I'm sorry, I couldn't process your request.")

        except Exception as e:
            logger.error(f"RAG Chat Error: {e}")
            return "I'm currently having trouble connecting to the insurance database. Please try again later."
