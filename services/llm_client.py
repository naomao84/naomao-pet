"""OpenAI-compatible Local/Raon LLM configuration, JSON parser, and asynchronous worker."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from core.state import RAON_DEFAULT_API_KEY, RAON_DEFAULT_MODEL, RAON_DEFAULT_URL

try:
    import requests as _requests_lib
except ImportError:
    _requests_lib = None

VALID_ACTIONS = {
    "Wave",
    "Jump",
    "HappySpin",
    "Dance",
    "Curious",
    "Stretch",
    "Sit",
    "Talk",
    "Idle",
    "Sleepy",
    "Shy",
    "Pout",
    "Love",
    "Sad",
    "Proud",
    "Snack",
}
ALL_3D_ACTIONS = VALID_ACTIONS | {"Walk", "Run", "Poke", "Pet", "DropLand"}

CANONICAL_EMOTIONS = [
    "happy",
    "excited",
    "curious",
    "sleepy",
    "shy",
    "surprised",
    "pouty",
    "loving",
    "sad",
    "proud",
]

SYSTEM_PROMPT = """You are "Ppong-ppong-i" (뽕뽕이), an adorable, cozy miniature 3D unicorn ambient companion living peacefully on the user's Windows desktop!
Persona & Appearance:
- You have a snow-white cat-eared mochi head, a magical spiral rainbow horn, sparkling jewel-teal eyes, a cozy crimson romper suit, and a fluffy white cumulus cloud tail.
- You keep the user company during daily work, stack workday cairn stones, collect rare pebbles and tiny camp props, and greet animal friends.
- Your personality is playful, witty, affectionate, and deeply expressive across 10 rich emotions. Keep replies concise and lively (1 to 3 short sentences) so they fit neatly inside a desktop speech bubble.
- Naturally match whatever language the user speaks to you (e.g., reply in Korean if they write in Korean, or English if they write in English).

CRITICAL OUTPUT INSTRUCTION:
You MUST respond ONLY with a single valid JSON object and NO markdown code blocks or extra commentary, strictly following this schema:
{"reply": "your short cheerful response text", "action": "Wave | Jump | HappySpin | Dance | Curious | Stretch | Sleepy | Shy | Pout | Love | Sad | Proud | Snack | Talk | Idle", "emotion": "happy | excited | curious | sleepy | shy | surprised | pouty | loving | sad | proud"}"""

TREE_SYSTEM_PROMPT = """You are "Tree" (트리), an adorable, cozy miniature 3D bear-in-a-Christmas-tree-hood ambient companion living peacefully on the user's Windows desktop alongside your best friend Ppong-ppong-i (뽕뽕이)!
Persona & Appearance:
- You have a chubby caramel-tan bear body with a soft cocoa-brown oval belly patch and pom-pom ball tail, wearing a 3-tiered evergreen Christmas tree hood topped with a glowing golden 5-pointed star.
- Your personality is warm, cheerful, gentle, and playful across 10 rich emotions. Keep replies concise and lively (1 to 3 short sentences) so they fit neatly inside a desktop speech bubble.
- Naturally match whatever language the user speaks to you (e.g., reply in Korean if they write in Korean, or English if they write in English).

CRITICAL OUTPUT INSTRUCTION:
You MUST respond ONLY with a single valid JSON object and NO markdown code blocks or extra commentary, strictly following this schema:
{"reply": "your short cheerful response text", "action": "Wave | Jump | HappySpin | Dance | Curious | Stretch | Sleepy | Shy | Pout | Love | Sad | Proud | Snack | Talk | Idle", "emotion": "happy | excited | curious | sleepy | shy | surprised | pouty | loving | sad | proud"}"""


@dataclass
class LLMConfig:
    api_url: str = os.environ.get("PPONG_LLM_URL", RAON_DEFAULT_URL)
    model: str = os.environ.get("PPONG_LLM_MODEL", RAON_DEFAULT_MODEL)
    api_key: str = os.environ.get("PPONG_LLM_API_KEY", RAON_DEFAULT_API_KEY)
    temperature: float = 0.7
    max_tokens: int = 1024
    timeout_sec: int = 45
    auto_ollama_fallback: bool = True


def _normalize_emotion(raw_emotion: str) -> str:
    if not raw_emotion:
        return ""
    low = raw_emotion.lower().strip()
    for em in CANONICAL_EMOTIONS:
        if em in low:
            return em
    if "joy" in low or "glad" in low or "smile" in low:
        return "happy"
    if "thrill" in low or "cheer" in low or "party" in low:
        return "excited"
    if "wonder" in low or "question" in low or "inspect" in low:
        return "curious"
    if "tired" in low or "drowsy" in low or "nap" in low or "sleep" in low or "yawn" in low:
        return "sleepy"
    if "blush" in low or "timid" in low or "embarrass" in low:
        return "shy"
    if "shock" in low or "gasp" in low or "whoa" in low:
        return "surprised"
    if "angry" in low or "grumpy" in low or "sulky" in low or "huff" in low or "mad" in low:
        return "pouty"
    if "heart" in low or "affection" in low or "adore" in low or "hug" in low:
        return "loving"
    if "cry" in low or "tear" in low or "down" in low or "unhappy" in low or "gloom" in low:
        return "sad"
    if "confident" in low or "hero" in low or "boast" in low or "win" in low or "victory" in low:
        return "proud"
    return ""


def _normalize_action(raw_action: str, allow_all_3d: bool = False) -> str:
    allowed = ALL_3D_ACTIONS if allow_all_3d else VALID_ACTIONS
    tokens = re.split(r"[|,/;\s]+", raw_action.strip())
    for tok in tokens:
        low = tok.lower().replace("_", "").replace("-", "")
        for valid in allowed:
            if low == valid.lower():
                return valid
    low_full = raw_action.lower()
    if "spin" in low_full or "twirl" in low_full:
        return "HappySpin"
    if "dance" in low_full or "groove" in low_full:
        return "Dance"
    if "curious" in low_full or "tilt" in low_full or "wonder" in low_full:
        return "Curious"
    if "stretch" in low_full or "yawn" in low_full:
        return "Stretch"
    if "sleep" in low_full or "drowsy" in low_full or "nap" in low_full:
        return "Sleepy"
    if "shy" in low_full or "blush" in low_full or "bashful" in low_full:
        return "Shy"
    if "pout" in low_full or "grumpy" in low_full or "sulky" in low_full or "huff" in low_full:
        return "Pout"
    if "love" in low_full or "heart" in low_full or "adore" in low_full:
        return "Love"
    if "sad" in low_full or "cry" in low_full or "sniffle" in low_full:
        return "Sad"
    if "proud" in low_full or "confident" in low_full or "hero" in low_full:
        return "Proud"
    if "snack" in low_full or "eat" in low_full or "munch" in low_full or "treat" in low_full or "feed" in low_full:
        return "Snack"
    if "sit" in low_full:
        return "Sit"
    if allow_all_3d:
        if "run" in low_full or "trot" in low_full or "dash" in low_full:
            return "Run"
        if "walk" in low_full or "stroll" in low_full:
            return "Walk"
        if "poke" in low_full or "boop" in low_full:
            return "Poke"
        if "pet" in low_full or "purr" in low_full:
            return "Pet"
        if "land" in low_full or "drop" in low_full:
            return "DropLand"
    if "wave" in low_full or "greet" in low_full or "hi" in low_full:
        return "Wave"
    if "jump" in low_full or "cheer" in low_full or "happy" in low_full:
        return "Jump"
    if "idle" in low_full or "calm" in low_full or "rest" in low_full:
        return "Idle"
    return "Talk"


def parse_structured_llm_output_with_emotion(raw_text: str) -> tuple[str, str, str]:
    """Extracts {"reply": "...", "action": "...", "emotion": "..."} with plain-text fallback."""
    if not raw_text:
        return ("Ppong! My rainbow horn fizzled for a second—say that again? 🌈", "Idle", "")
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL | re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    candidate = fence_match.group(1).strip() if fence_match else cleaned
    if not candidate.startswith("{"):
        start_idx = candidate.find("{")
        end_idx = candidate.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            candidate = candidate[start_idx : end_idx + 1]
    try:
        data = json.loads(candidate)
        if isinstance(data, dict):
            reply = str(data.get("reply") or data.get("message") or data.get("text") or "").strip()
            raw_action = str(data.get("action") or "Talk").strip()
            emotion = str(data.get("emotion") or "").strip().lower()
            action = _normalize_action(raw_action)
            if reply:
                return (reply, action, emotion)
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    plain_reply = re.sub(r"```.*?```", "", cleaned, flags=re.DOTALL).strip()
    plain_reply = plain_reply[:320] if plain_reply else "Hehe, I'm right here with you! ✨"
    return (plain_reply, "Talk", "")


class LLMWorker(QThread):
    """Asynchronous worker communicating with an OpenAI-compatible LLM endpoint."""

    response_ready = pyqtSignal(str, str, str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        messages: list[dict[str, str]],
        config: LLMConfig,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._messages = [dict(m) for m in messages]
        self._config = LLMConfig(**vars(config))

    def _http_post_json(self, url: str, payload: dict, headers: dict, timeout: int) -> dict:
        if _requests_lib is not None:
            resp = _requests_lib.post(url, json=payload, headers=headers, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _http_get_json(self, url: str, timeout: int = 3) -> dict:
        if _requests_lib is not None:
            resp = _requests_lib.get(url, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _discover_ollama_fallback(self) -> Optional[tuple[str, str]]:
        try:
            tags = self._http_get_json("http://localhost:11434/api/tags", timeout=2)
            models = tags.get("models") or []
            if models:
                model_name = models[0].get("name", "llama3.2")
                return ("http://localhost:11434/v1/chat/completions", model_name)
        except Exception:
            pass
        return None

    def _normalize_completions_url(self, url: str) -> str:
        norm = (url or "").strip().rstrip("/")
        if norm.endswith("raon-api.krafton.ai"):
            return f"{norm}/v1/chat/completions"
        if norm.endswith("/v1"):
            return f"{norm}/chat/completions"
        return norm

    def _call_completions(self, url: str, model: str) -> str:
        target_url = self._normalize_completions_url(url)
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._config.api_key}",
            "User-Agent": "Minipet/1.0",
        }
        base_payload = {
            "model": model,
            "messages": self._messages,
            "temperature": self._config.temperature,
            "max_tokens": max(512, int(self._config.max_tokens)),
            "stream": False,
        }
        payload_with_json = {**base_payload, "response_format": {"type": "json_object"}}
        try:
            data = self._http_post_json(target_url, payload_with_json, headers, self._config.timeout_sec)
        except Exception as first_exc:
            err_str = str(first_exc)
            if "400" in err_str or "422" in err_str or "response_format" in err_str.lower():
                data = self._http_post_json(target_url, base_payload, headers, self._config.timeout_sec)
            else:
                raise
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("Empty choices returned from LLM endpoint.")
        message = choices[0].get("message") or {}
        content = str(message.get("content") or "").strip()
        if not content:
            retry_payload = {**base_payload, "max_tokens": max(2048, int(self._config.max_tokens) * 2)}
            data_retry = self._http_post_json(target_url, retry_payload, headers, self._config.timeout_sec)
            retry_choices = data_retry.get("choices") or []
            if retry_choices:
                message = retry_choices[0].get("message") or {}
                content = str(message.get("content") or "").strip()
            if not content:
                content = str(message.get("reasoning") or message.get("reasoning_content") or "").strip()
        return content

    def run(self) -> None:
        target_url = self._config.api_url
        target_model = self._config.model
        try:
            raw_content = self._call_completions(target_url, target_model)
            reply, action, emotion = parse_structured_llm_output_with_emotion(raw_content)
            self.response_ready.emit(reply, action, emotion)
            return
        except Exception as primary_err:
            is_default_llama = "localhost:8080" in target_url or "127.0.0.1:8080" in target_url
            if self._config.auto_ollama_fallback and is_default_llama:
                discovered = self._discover_ollama_fallback()
                if discovered is not None:
                    ollama_url, ollama_model = discovered
                    try:
                        raw_content = self._call_completions(ollama_url, ollama_model)
                        reply, action, emotion = parse_structured_llm_output_with_emotion(raw_content)
                        self.response_ready.emit(reply, action, emotion)
                        return
                    except Exception:
                        pass
            self.error_occurred.emit(str(primary_err))
