import httpx
import json
import logging
from typing import List, Dict, Any, Optional, AsyncGenerator
from backend.config import settings

logger = logging.getLogger(__name__)


class DeepSeekClient:
    def __init__(self):
        self.base_url = settings.DEEPSEEK_BASE_URL
        self.api_key = settings.DEEPSEEK_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _get_model(self, reasoning: bool) -> str:
        return (
            settings.DEEPSEEK_REASONER_MODEL if reasoning
            else settings.DEEPSEEK_CHAT_MODEL
        )

    async def chat(
        self,
        messages: List[Dict[str, str]],
        reasoning: bool = False,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> Dict[str, Any]:
        model = self._get_model(reasoning)
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        # Reasoner model does not support temperature
        if not reasoning:
            payload["temperature"] = temperature

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        choice = data["choices"][0]
        message = choice["message"]

        result = {
            "content": message.get("content", ""),
            "model": model,
            "reasoning_content": message.get("reasoning_content"),
            "usage": data.get("usage", {}),
        }
        return result

    async def extract_memory(
        self,
        conversation_text: str,
    ) -> Dict[str, Any]:
        """Use a lightweight call to extract structured memory from conversation."""
        system_prompt = """You are a memory extraction system. Analyze the conversation and extract:
1. Stable facts about the user (preferences, profession, skills, interests, personality)
2. Key topics discussed

Output ONLY valid JSON with this exact structure:
{
  "facts": {"key": "value"},
  "topics": ["topic1", "topic2"]
}

Rules:
- facts: dictionary of key-value pairs describing the user (max 5 pairs)
- topics: list of short topic strings (max 5)
- Only extract concrete, stable, reusable information
- Omit transient details
- If nothing useful, return {"facts": {}, "topics": []}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Extract memory from:\n\n{conversation_text}"}
        ]

        try:
            result = await self.chat(
                messages=messages,
                reasoning=False,
                temperature=0.1,
                max_tokens=512,
            )
            raw = result["content"].strip()
            # Strip markdown fences if present
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            parsed = json.loads(raw.strip())
            return {
                "facts": parsed.get("facts", {}),
                "topics": parsed.get("topics", [])
            }
        except Exception as e:
            logger.warning(f"Memory extraction failed: {e}")
            return {"facts": {}, "topics": []}

    async def summarize_conversation(self, messages: List[Dict[str, str]]) -> str:
        """Summarize a conversation chunk for periodic profile updates."""
        convo_text = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in messages
        )
        system = "Summarize what was discussed and any important user details in 2-3 sentences."
        result = await self.chat(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": convo_text}
            ],
            reasoning=False,
            temperature=0.3,
            max_tokens=256,
        )
        return result["content"]


deepseek_client = DeepSeekClient()
