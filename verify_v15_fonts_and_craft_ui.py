#!/usr/bin/env python3
"""Generates cute font comparison showcase and verifies v15 de-AI warm craft UI + +1 font step."""

from __future__ import annotations

import os
import sys
import time
import subprocess
from pathlib import Path

os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.qpa.*=false")

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication

import main as app_main

ART_DIR = Path(r"C:\Users\naoma\.gemini\antigravity\brain\ee02ac92-f77b-4737-bb19-32d62842273c")


def render_font_comparison_card() -> Path:
    w, h = 760, 560
    pix = QPixmap(w, h)
    pix.fill(QColor("#FBF8F4"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    p.setPen(QPen(QColor("#DFCBB5"), 2.0))
    p.setBrush(QColor("#FFFDF9"))
    p.drawRoundedRect(QRectF(12, 12, w - 24, h - 24), 18, 18)

    p.setPen(QColor("#C85A32"))
    p.setFont(QFont("Jua", 18))
    p.drawText(34, 52, "🦄 미니펫 캐릭터(뽕뽕이 & 트리) 추천 귀여운 폰트 비교 예시")

    fams = set(QFontDatabase.families())
    candidates = [
        ("1. 주아체 (Jua · 내장 적용됨)", "Jua", "안녕! 오늘도 힘내자~ 달콤한 딸기 케이크 줄래? 🍓✨", "동글동글 말랑한 붓터치 · 모찌 볼 캐릭터 최적"),
        ("2. 나눔스퀘어라운드 / 굴림", "NanumSquareRound" if "NanumSquareRound" in fams else "Gulim", "안녕! 오늘도 힘내자~ 달콤한 딸기 케이크 줄래? 🍓✨", "둥근 고딕 · 긴 문장 대화창 가독성 우수"),
        ("3. 맑은 고딕 Semilight", "Malgun Gothic", "안녕! 오늘도 힘내자~ 달콤한 딸기 케이크 줄래? 🍓✨", "윈도우 기본 · 또렷하고 단정한 업무 비서 감성"),
        ("4. 프리텐다드 (Pretendard · 내장)", "Pretendard", "안녕! 오늘도 힘내자~ 달콤한 딸기 케이크 줄래? 🍓✨", "깔끔한 모던 UI 서체 · 기존 대비 둥근 맛 적음"),
        ("5. 검은고딕 (Black Han Sans · 내장)", "Black Han Sans", "까꿍!! 바탕화면 폴더 들고 도망간다~!! 📁💨", "임팩트 있는 이벤트/보스 타이틀 강조용"),
    ]

    y = 78
    for title, fam, sample, desc in candidates:
        box = QRectF(28, y, w - 56, 84)
        is_top = fam == "Jua"
        p.setBrush(QColor("#FFF5EE" if is_top else "#FFFFFF"))
        p.setPen(QPen(QColor("#C85A32" if is_top else "#E4D7CA"), 2.0 if is_top else 1.2))
        p.drawRoundedRect(box, 12, 12)

        p.setPen(QColor("#C85A32" if is_top else "#7A675E"))
        p.setFont(QFont("Pretendard", 9, QFont.Weight.Bold))
        p.drawText(int(box.left() + 14), int(box.top() + 22), f"{title}   |   {desc}")

        p.setPen(QColor("#2B201B"))
        p.setFont(QFont(fam, 14))
        p.drawText(int(box.left() + 14), int(box.top() + 60), sample)
        y += 94

    p.end()
    out = ART_DIR / "v15_cute_font_comparison.png"
    pix.save(str(out))
    return out


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app_main.load_app_fonts(app_main.BUNDLE_DIR)

    cmp_path = render_font_comparison_card()
    print(f"[IMG] {cmp_path}")

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()
    shared_rpg = app_main.RPGWorldState(app_main.DATA_DIR)
    shared_chat = app_main.FloatingChatWindow(data_dir=app_main.DATA_DIR)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_rpg, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_rpg, chat_window=shared_chat)
    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    ppong._character_ready = True

    def _pump(sec: float) -> None:
        end_t = time.perf_counter() + sec
        while time.perf_counter() < end_t:
            app.processEvents()
            time.sleep(0.015)

    _pump(0.3)

    # Check warm craft SpeechBubbleWidget + Jua + +1 font size
    ppong._trigger_contextual_bubble("cursor_meet")
    _pump(0.25)
    sb = ppong.speech_bubble
    assert sb.isVisible() and sb.is_interactive()
    assert sb._label.font().family() == "Jua"
    assert sb._label.font().pointSizeF() >= 11.5
    sb_out = ART_DIR / "v15_warm_craft_speech_bubble.png"
    sb.grab().save(str(sb_out))
    print(f"[IMG] {sb_out} (font={sb._label.font().family()} {sb._label.font().pointSizeF()}pt, size={sb.width()}x{sb.height()})")

    # Check warm craft FloatingChatWindow Local AI tab
    shared_chat._switch_tab("local", load_now=False)
    shared_chat.add_message("user", "안녕 뽕뽕아! 폰트랑 창 디자인 어때?")
    shared_chat.add_message("pet", "헤헤! 따스한 크림 종이 디자인에 동글동글 주아체로 바꾸니까 훨씬 포근하고 귀엽죠~! 🦄✨")
    shared_chat.show()
    _pump(0.25)
    chat_out = ART_DIR / "v15_warm_craft_chat_window.png"
    shared_chat.grab().save(str(chat_out))
    print(f"[IMG] {chat_out}")

    print("[ALL V15 UI CHECKS PASSED]")
    sys.stdout.flush()
    for w in (ppong, tree):
        if w.tray_icon is not None:
            w.tray_icon.hide()
    asset_server.stop()
    try:
        subprocess.run(
            ["wmic", "process", "where", f"ParentProcessId={os.getpid()} and Name='QtWebEngineProcess.exe'", "delete"],
            capture_output=True,
            timeout=3,
        )
    except Exception:
        pass
    os._exit(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
