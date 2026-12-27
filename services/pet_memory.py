"""Persistent lightweight user memory store (`pet_memory.json`) for long-term companion attachment."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

MEMORY_FILE_NAME = "pet_memory.json"
MAX_RARE_MEMORIES = 8
MAX_DAILY_DIARIES = 14

_DRINK_FOOD_KEYWORDS = (
    "아메리카노",
    "라떼",
    "커피",
    "말차",
    "녹차",
    "홍차",
    "밀크티",
    "버블티",
    "초콜릿",
    "케이크",
    "쿠키",
    "치킨",
    "피자",
    "떡볶이",
    "라면",
    "초밥",
    "파스타",
)

_WORK_TOPIC_KEYWORDS = (
    "발표",
    "보고서",
    "회의",
    "기획",
    "개발",
    "코딩",
    "디버깅",
    "디자인",
    "마감",
    "배포",
    "리뷰",
    "출장",
    "야근",
    "면접",
    "시험",
)


class PetMemoryStore:
    """Stores privacy-safe user preferences, nickname, and recent work/life context across restarts."""

    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / MEMORY_FILE_NAME
        self.nickname: str = ""
        self.favorite_item: str = ""
        self.recent_topic: str = ""
        self.bond_points: int = 0
        self.last_chat_date: str = ""
        self.notes: list[dict[str, str]] = []
        self.rare_memories: list[dict[str, Any]] = []
        self.unlocked_tones: list[str] = []
        self.active_tone: str = ""
        self.daily_diaries: list[dict[str, Any]] = []
        self.load()

    def observe_user_message(self, text: str) -> list[str]:
        """Extracts durable preferences/topics from a user chat message and saves immediately."""
        clean = str(text or "").strip()
        if not clean:
            return []

        learned: list[str] = []
        today = time.strftime("%Y-%m-%d")
        self.last_chat_date = today
        self.bond_points += 2

        neg_markers = ("안 ", "안좋", "싫어", "별로", "못 먹", "못먹", "말고", "부르지 마", "하지 마")
        has_neg = any(neg in clean for neg in neg_markers)

        # 1. Nickname extraction ("내 이름은 민수야", "나를 대장이라고 불러줘")
        if not has_neg:
            m_name = re.search(
                r"(?:내\s*이름은|제\s*이름은|나를|저를)\s*([가-힣A-Za-z0-9]{1,10}?)(?:이라고|라고|야|이야|입니다|로\s*불러)",
                clean,
            )
            if m_name:
                cand = m_name.group(1).strip()
                if cand and cand != self.nickname:
                    self.nickname = cand
                    learned.append(f"호칭 기억: {cand}")
                    self._append_note("nickname", f"사용자 호칭은 '{cand}'")

        # 2. Favorite drink/food extraction
        if not has_neg:
            for kw in _DRINK_FOOD_KEYWORDS:
                if kw in clean and any(w in clean for w in ("좋아", "최애", "마시", "먹고", "땡기", "즐겨")):
                    if self.favorite_item != kw:
                        self.favorite_item = kw
                        learned.append(f"취향 기억: {kw}")
                        self._append_note("favorite", f"좋아하는 음료/간식: {kw}")
                    break
            else:
                m_like = re.search(r"나는\s+([가-힣A-Za-z]{2,10})(?:을|를|이|가)?\s*좋아", clean)
                if m_like:
                    fav = m_like.group(1).strip()
                    if fav and fav != self.favorite_item:
                        self.favorite_item = fav
                        learned.append(f"취향 기억: {fav}")
                        self._append_note("favorite", f"좋아하는 것: {fav}")

        # 3. Work/schedule topic extraction
        for wkw in _WORK_TOPIC_KEYWORDS:
            if wkw in clean:
                snippet = clean[:36]
                self.recent_topic = wkw
                learned.append(f"최근 관심사: {wkw}")
                self._append_note("topic", f"{wkw} 관련 대화 ({snippet})")
                break

        self.save()
        return learned

    def _append_note(self, kind: str, summary: str) -> None:
        today = time.strftime("%Y-%m-%d")
        # Deduplicate identical consecutive summaries
        self.notes = [n for n in self.notes if n.get("summary") != summary]
        self.notes.append({"date": today, "kind": kind, "summary": summary[:60]})
        if len(self.notes) > 10:
            self.notes = self.notes[-10:]

    def observe_gacha_pull(
        self,
        rarity: str,
        item_name: str,
        is_new: bool = True,
        pity_count: int = 0,
    ) -> dict[str, Any]:
        """Records Rare/Epic/Legendary pulls into bond_points, notes, and rare_memories (cap 8)."""
        rar = str(rarity or "Common")
        name = str(item_name or "").strip()[:32]
        today = time.strftime("%Y-%m-%d")
        saved = False
        bond_gain = 0

        if rar == "Rare":
            bond_gain = 3
            self.bond_points += bond_gain
            if name:
                self._append_note("gacha", f"★ 희귀 [{name}] 획득")
            saved = True
        elif rar == "Epic":
            bond_gain = 6
            self.bond_points += bond_gain
            if name:
                self._append_note("gacha", f"◈ 영웅 [{name}] 획득")
                self._append_rare_memory(today, rar, name, pity_count, is_new)
            saved = True
        elif rar == "Legendary":
            bond_gain = 12
            self.bond_points += bond_gain
            if name:
                self._append_note("gacha", f"♛ 전설 [{name}] 획득!")
                self._append_rare_memory(today, rar, name, pity_count, is_new)
            if "tone_royal_fanfare" not in self.unlocked_tones:
                self.unlocked_tones.append("tone_royal_fanfare")
            saved = True

        if saved:
            self.save()
        return {
            "recorded": saved,
            "rarity": rar,
            "bond_gain": bond_gain,
            "rare_memories_count": len(self.rare_memories),
        }

    def _append_rare_memory(
        self,
        date_str: str,
        rarity: str,
        item_name: str,
        pity_count: int,
        is_new: bool,
    ) -> None:
        self.rare_memories.append({
            "date": date_str,
            "rarity": rarity,
            "item": item_name,
            "pity": max(0, int(pity_count or 0)),
            "is_new": bool(is_new),
        })
        if len(self.rare_memories) > MAX_RARE_MEMORIES:
            self.rare_memories = self.rare_memories[-MAX_RARE_MEMORIES:]

    def unlock_tone(self, tone_id: str) -> bool:
        tid = str(tone_id or "").strip()
        if not tid or tid in self.unlocked_tones:
            return False
        self.unlocked_tones.append(tid)
        self.save()
        return True

    def set_active_tone(self, tone_id: str) -> None:
        tid = str(tone_id or "").strip()
        if tid == "" or tid in self.unlocked_tones:
            self.active_tone = tid
            self.save()

    def record_daily_diary(self, card: dict[str, Any]) -> dict[str, Any]:
        """Persists a 3-line daily work diary card in pet_memory.json (capped at 14)."""
        date_s = str(card.get("date") or time.strftime("%Y-%m-%d"))
        hour_i = int(card.get("diary_hour", 18) or 18)
        raw_lines = [str(ln).strip()[:120] for ln in (card.get("lines") or []) if str(ln).strip()][:3]
        entry: dict[str, Any] = {
            "date": date_s,
            "diary_hour": hour_i,
            "lines": raw_lines,
            "summary_line": str(card.get("summary_line") or (raw_lines[0] if raw_lines else ""))[:120],
            "source": str(card.get("source") or "offline_template"),
        }
        self.daily_diaries = [
            d for d in self.daily_diaries
            if not (d.get("date") == date_s and int(d.get("diary_hour", -1)) == hour_i)
        ]
        self.daily_diaries.append(entry)
        if len(self.daily_diaries) > MAX_DAILY_DIARIES:
            self.daily_diaries = self.daily_diaries[-MAX_DAILY_DIARIES:]
        self.save()
        return entry

    def build_prompt_context(self) -> str:
        """Returns a compact memory block to append to LLM system prompts."""
        lines: list[str] = []
        if self.nickname:
            lines.append(f"- 사용자 호칭: {self.nickname}")
        if self.favorite_item:
            lines.append(f"- 좋아하는 간식/음료: {self.favorite_item}")
        if self.recent_topic:
            lines.append(f"- 최근 주요 일정/화제: {self.recent_topic}")
        for rm in self.rare_memories[-3:]:
            it_name = rm.get("item", "")
            if it_name:
                lines.append(f"- 희귀 뽑기 기억({rm.get('date', '')}): {rm.get('rarity', '')} [{it_name}]")
        for n in self.notes[-3:]:
            s = n.get("summary", "")
            if s:
                lines.append(f"- 메모({n.get('date', '')}): {s}")
        if not lines:
            return ""
        return "\n[장기 기억 노트 — 대화 시 자연스럽게 참고]\n" + "\n".join(lines)

    def build_morning_greeting_hint(self) -> str:
        """Builds a warm 1-line personalized note for Morning Parcel delivery."""
        who = f"{self.nickname}님, " if self.nickname else ""
        if self.recent_topic and self.favorite_item:
            return f"{who}지난번 [{self.recent_topic}] 이야기가 생각나서 좋아하는 [{self.favorite_item}] 기운도 함께 담았어요!"
        if self.recent_topic:
            return f"{who}최근 챙기시던 [{self.recent_topic}] 오늘도 순조롭게 풀리길 응원해요!"
        if self.favorite_item:
            return f"{who}좋아하시는 [{self.favorite_item}]처럼 달콤하고 상쾌한 하루 보내세요!"
        if self.nickname:
            return f"{self.nickname}님! 오늘도 뽕뽕이와 트리가 곁에서 든든히 응원할게요!"
        return "오늘 하루도 기분 좋은 일만 가득하길 바라며 아침 선물을 챙겨왔어요!"

    def save(self) -> None:
        try:
            payload: dict[str, Any] = {
                "nickname": self.nickname,
                "favorite_item": self.favorite_item,
                "recent_topic": self.recent_topic,
                "bond_points": self.bond_points,
                "last_chat_date": self.last_chat_date,
                "notes": self.notes,
                "rare_memories": self.rare_memories[-MAX_RARE_MEMORIES:],
                "unlocked_tones": list(self.unlocked_tones),
                "active_tone": self.active_tone,
                "daily_diaries": self.daily_diaries[-MAX_DAILY_DIARIES:],
            }
            tmp_path = self.path.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_path, self.path)
        except Exception as e:
            sys.stderr.write(f"[PetMemoryStore] Save error: {e}\n")

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.nickname = str(data.get("nickname", "")).strip()[:16]
            self.favorite_item = str(data.get("favorite_item", "")).strip()[:20]
            self.recent_topic = str(data.get("recent_topic", "")).strip()[:24]
            self.bond_points = max(0, int(data.get("bond_points", 0)))
            self.last_chat_date = str(data.get("last_chat_date", ""))
            raw_notes = data.get("notes", [])
            if isinstance(raw_notes, list):
                self.notes = [
                    {
                        "date": str(it.get("date", "")),
                        "kind": str(it.get("kind", "memo")),
                        "summary": str(it.get("summary", ""))[:60],
                    }
                    for it in raw_notes[-10:]
                    if isinstance(it, dict) and it.get("summary")
                ]
            raw_rare = data.get("rare_memories", [])
            if isinstance(raw_rare, list):
                self.rare_memories = [
                    {
                        "date": str(it.get("date", "")),
                        "rarity": str(it.get("rarity", "Epic")),
                        "item": str(it.get("item", ""))[:32],
                        "pity": max(0, int(it.get("pity", 0) or 0)),
                        "is_new": bool(it.get("is_new", True)),
                    }
                    for it in raw_rare[-MAX_RARE_MEMORIES:]
                    if isinstance(it, dict) and it.get("item")
                ]
            raw_tones = data.get("unlocked_tones", [])
            if isinstance(raw_tones, list):
                self.unlocked_tones = [str(t).strip() for t in raw_tones if str(t).strip()]
            self.active_tone = str(data.get("active_tone", "") or "").strip()
            raw_diaries = data.get("daily_diaries", [])
            if isinstance(raw_diaries, list):
                self.daily_diaries = [
                    {
                        "date": str(d.get("date", "")),
                        "diary_hour": int(d.get("diary_hour", 18) or 18),
                        "lines": [str(ln)[:120] for ln in (d.get("lines") or [])][:3],
                        "summary_line": str(d.get("summary_line", ""))[:120],
                        "source": str(d.get("source", "offline_template")),
                    }
                    for d in raw_diaries[-MAX_DAILY_DIARIES:]
                    if isinstance(d, dict) and d.get("date")
                ]
        except Exception as e:
            sys.stderr.write(f"[PetMemoryStore] Load error: {e}\n")
