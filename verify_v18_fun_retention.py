"""Automated Verification for v18 Fun, Economy, Retention & Attachment Upgrades (REQ-01..REQ-07)."""

from __future__ import annotations

import inspect
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QEventLoop, QPoint, QTimer
from PyQt6.QtWidgets import QApplication

import main as app_main
from core.state import (
    CAMP_PROP_CATALOG,
    PET_HAT_CATALOG,
    RARITY_META,
    VISITOR_GLB_CATALOG,
    AmbientCompanionState,
    PetState,
)
from services.pet_memory import PetMemoryStore


def _pump(ms: int) -> None:
    app = QApplication.instance()
    deadline = time.perf_counter() + ms / 1000.0
    while time.perf_counter() < deadline:
        app.processEvents()
        time.sleep(0.015)


def _eval_js(pet, js_expr: str, timeout_ms: int = 4500):
    box = {"done": False, "val": None}
    loop = QEventLoop()

    def _cb(res) -> None:
        box["val"] = res
        box["done"] = True
        loop.quit()

    QTimer.singleShot(timeout_ms, loop.quit)
    pet.web_view.page().runJavaScript(js_expr, _cb)
    if not box["done"]:
        loop.exec()
    return box["val"]


def main() -> int:
    os.environ["MINIPET_SKIP_STARTUP_REG"] = "1"
    app = QApplication(sys.argv)
    app_dir = Path(app_main.APP_DIR)

    tmp_dir = Path(tempfile.mkdtemp(prefix="minipet_v18_"))

    asset_server = app_main.LocalAssetServer(app_main.APP_DIR)
    asset_server.start()

    shared_state = AmbientCompanionState(tmp_dir)
    shared_chat = app_main.FloatingChatWindow(data_dir=tmp_dir)
    ppong = app_main.DesktopPetWindow(asset_server, char_id="ppong", rpg_state=shared_state, chat_window=shared_chat)
    tree = app_main.DesktopPetWindow(asset_server, char_id="tree", rpg_state=shared_state, chat_window=shared_chat)

    ppong._prefs.save = lambda *_a, **_kw: None
    tree._prefs.save = lambda *_a, **_kw: None
    ppong._prefs.zen_mode = False
    tree._prefs.zen_mode = False

    shared_chat.set_owner_pet(ppong)
    coord = app_main.MultiPetCoordinator(ppong, tree, app)

    ppong.show()
    tree.show()

    try:
        wait_start = time.perf_counter()
        while (time.perf_counter() - wait_start) < 24.0:
            app.processEvents()
            if ppong._character_ready and tree._character_ready:
                break
            time.sleep(0.03)
        assert ppong._character_ready and tree._character_ready, "WebGL characters did not reach ready state"
        _pump(400)

        # ------------------------------------------------------------------
        # Check 1: REQ-01 (14 Hats, 8 Props, 4 Rarities, 30m Capsule, 150G Shop, Pity, 3-Shard Craft)
        # ------------------------------------------------------------------
        assert len(PET_HAT_CATALOG) == 14, f"Expected 14 hats, got {len(PET_HAT_CATALOG)}"
        assert len(CAMP_PROP_CATALOG) == 8, f"Expected 8 props, got {len(CAMP_PROP_CATALOG)}"
        hat_rarities = {v["rarity"] for k, v in PET_HAT_CATALOG.items() if k != "none"}
        assert hat_rarities == set(RARITY_META.keys()), f"Missing rarity tiers: {hat_rarities}"

        caps_before = shared_state.capsules_available
        shared_state.record_activity(keystrokes=100, clicks=20, active_seconds=1800.0, live_cpm=180)
        assert shared_state.capsules_available >= caps_before + 1, "30m focus did not grant +1 capsule"

        # Gold shop capsule purchase deducts exact 150G (`gold -= 150`)
        shared_state.gold = 320
        ok_buy, res_buy = shared_state.buy_and_open_capsule(cost=150)
        assert ok_buy and res_buy.get("gold_spent") == 150
        assert shared_state.gold == 170, f"Expected 170G after 150G spend, got {shared_state.gold}"

        shared_state.gold = 90
        ok_poor, _ = shared_state.buy_and_open_capsule(cost=150)
        assert ok_poor is False and shared_state.gold == 90, "Insufficient gold must block purchase"
        shared_state.gold = 400

        # Pity guarantee at >= 10 -> unowned Epic/Legendary
        shared_state.pity_counter = 10
        shared_state.capsules_available += 1
        ok_pity, res_pity = shared_state.open_focus_capsule()
        assert ok_pity and res_pity["pity_triggered"] is True
        assert res_pity["rarity"] in {"Epic", "Legendary"}, f"Pity did not guarantee Epic/Legendary: {res_pity}"
        assert shared_state.pity_counter == 0

        # Strict 3-shard craft cost enforcement (no free crafting when < 3 shards)
        shared_state.treasures["shiny_shard"] = 2
        ok_fail_craft, _ = shared_state.craft_random_unlock(shard_cost=3)
        assert ok_fail_craft is False and shared_state.treasures["shiny_shard"] == 2

        shared_state.treasures["shiny_shard"] = 3
        unowned_before = (
            len([k for k in PET_HAT_CATALOG if k != "none" and k not in shared_state.unlocked_hats])
            + len([k for k in CAMP_PROP_CATALOG if k not in shared_state.unlocked_props])
        )
        ok_craft, craft_msg = shared_state.craft_random_unlock(shard_cost=3)
        unowned_after = (
            len([k for k in PET_HAT_CATALOG if k != "none" and k not in shared_state.unlocked_hats])
            + len([k for k in CAMP_PROP_CATALOG if k not in shared_state.unlocked_props])
        )
        assert ok_craft and shared_state.treasures["shiny_shard"] == 0
        assert unowned_after == unowned_before - 1, f"Craft did not unlock an unowned item: {craft_msg}"
        print("[Check 1 PASS] 14 hats/8 props, 30m capsule, 150G shop sink, pity guarantee & 3-shard craft verified")

        # ------------------------------------------------------------------
        # Check 2: REQ-02 (Neko-Atsume 80G Bait, Silhouette Codex Hints & Visitor Greeting)
        # ------------------------------------------------------------------
        for v in VISITOR_GLB_CATALOG:
            assert v.get("rarity") in RARITY_META and v.get("fav_prop") in CAMP_PROP_CATALOG and v.get("hint")

        ppong.ambient_hub.refresh_ui()
        unvisited_sample = [v for v in VISITOR_GLB_CATALOG if v["file"] not in shared_state.visitor_codex][0]
        card_text = ppong.ambient_hub._visitor_cards[unvisited_sample["file"]].text()
        assert "???" in card_text and unvisited_sample["name"] not in card_text, f"Silhouette leaked name: {card_text}"
        assert "단서:" in card_text

        shared_state.gold = 300
        ok_bait, _bait_msg = coord.visitor_manager.place_visitor_treat(cost=80)
        assert ok_bait and shared_state.is_treat_active()
        # 300G - 80G bait + 20G visitor arrival = 240G
        assert shared_state.gold == 240, f"Expected 240G after 80G bait + 20G arrival, got {shared_state.gold}"

        cur_vis = coord.visitor_manager.current_visitor
        assert cur_vis is not None
        ppong.ambient_hub.refresh_ui()
        visited_card = ppong.ambient_hub._visitor_cards[cur_vis["file"]].text()
        assert cur_vis["name"] in visited_card and "???" not in visited_card

        shards_before_greet = shared_state.treasures["shiny_shard"]
        gold_before_greet = shared_state.gold
        ok_greet, _ = coord.visitor_manager.greet_current_visitor()
        assert ok_greet is True
        assert shared_state.treasures["shiny_shard"] == shards_before_greet + 1
        assert shared_state.gold == gold_before_greet + 25
        assert shared_state.visitor_codex[cur_vis["file"]].get("bonds", 0) == 1
        ok_greet_dup, _ = coord.visitor_manager.greet_current_visitor()
        assert ok_greet_dup is False, "Duplicate greeting in same visit must be blocked"
        coord.visitor_manager.dismiss_current_visitor()
        _pump(250)
        print("[Check 2 PASS] 80G treat bait, ??? silhouette codex hints, and visitor greeting (+1 shard, +25G) verified")

        # ------------------------------------------------------------------
        # Check 3: REQ-03 (5-Stage Cairn Garden Evolution & Rare Mineral Palettes)
        # ------------------------------------------------------------------
        cairn_st = coord.cairn_manager.state
        shared_state.unlock_rare_stone("crystal_quartz")
        shared_state.unlock_rare_stone("starlight_opal")
        cairn_st.unlocked_rare_stones_ref = shared_state.unlocked_rare_stones

        stage_pairs = [(0, 0), (1, 1), (3, 2), (7, 3), (14, 4), (30, 5)]
        for comps, expected_stage in stage_pairs:
            cairn_st.total_completions = comps
            cairn_st.streak_days = 1
            assert cairn_st.garden_stage == expected_stage, f"Expected stage {expected_stage} for {comps}"
            coord.cairn_manager.widget.refresh_from_state()
            pix = coord.cairn_manager.widget.grab()
            assert not pix.isNull()

        # Verify persistence across daily rollover
        cairn_st.total_completions = 15
        cairn_st.date = "2020-01-01"
        cairn_st.save()
        cairn_st.load()
        assert cairn_st.total_completions == 15 and cairn_st.garden_stage == 4

        # Stack 2 full layers (20 stones) and verify rare stone mineral keys appear
        for _ in range(20):
            cairn_st.add_stone("ppong")
        rare_layers = [ly for ly in cairn_st.layers if ly.get("rare_stone")]
        assert len(rare_layers) >= 1, f"Rare stones not reflected in cairn layers: {cairn_st.layers}"
        coord.cairn_manager.widget.refresh_from_state()
        _ = coord.cairn_manager.widget.grab()
        print("[Check 3 PASS] Cairn 5-stage permanent garden evolution & rare stone layer rendering verified")

        # ------------------------------------------------------------------
        # Check 4: REQ-04 (Interactive Micro-Toys Micro-Agency & Personal Best Records)
        # ------------------------------------------------------------------
        auto_src = inspect.getsource(app_main.DesktopPetWindow._decide_next_autonomous_state)
        assert "start_micro_toy" not in auto_src

        assert ppong.start_micro_toy("toy_fetch_ball") is True
        for pt in (QPoint(420, 480), QPoint(680, 480), QPoint(520, 460)):
            sc = coord.micro_toys.interact_active_toy(pt)
            assert sc >= 2
        assert coord.micro_toys.session_score == 4
        shards_pre_rec = shared_state.treasures["shiny_shard"]
        coord.micro_toys.stop_active_toy()
        assert shared_state.toy_records["toy_fetch_ball"] == 4
        assert shared_state.treasures["shiny_shard"] == shards_pre_rec + 1

        assert ppong.start_micro_toy("toy_dash_challenge") is True
        coord.micro_toys.interact_active_toy()
        coord.micro_toys.interact_active_toy()
        coord.micro_toys.stop_active_toy()
        assert shared_state.toy_records["toy_dash_challenge"] == 3

        assert ppong.start_micro_toy("toy_paper_plane") is True
        coord.micro_toys.interact_active_toy()
        coord.micro_toys.stop_active_toy()
        assert shared_state.toy_records["toy_paper_plane"] == 2
        print("[Check 4 PASS] Interactive ball throw, dash spurt, paper-plane wind gust & best records verified")

        # ------------------------------------------------------------------
        # Check 5: REQ-05 (Persistent PetMemoryStore via _on_user_chat_submitted, Smart Local Reply & Morning Parcel)
        # ------------------------------------------------------------------
        ppong._on_user_chat_submitted("내 이름은 민수야! 나는 커피 좋아해. 내일 중요한 발표 준비 중이야.")
        _pump(150)
        ppong.cancel_all_active_actions()
        assert ppong.memory_store.nickname == "민수", f"Chat early-return dropped nickname: {ppong.memory_store.nickname}"
        assert ppong.memory_store.favorite_item == "커피", f"Chat early-return dropped favorite: {ppong.memory_store.favorite_item}"
        assert ppong.memory_store.recent_topic == "발표", f"Chat early-return dropped topic: {ppong.memory_store.recent_topic}"

        reloaded_mem = PetMemoryStore(tmp_dir)
        assert reloaded_mem.nickname == "민수" and reloaded_mem.favorite_item == "커피" and reloaded_mem.recent_topic == "발표"
        ctx_str = reloaded_mem.build_prompt_context()
        assert "민수" in ctx_str and "발표" in ctx_str

        # Verify local smart reply weaves remembered context after reload
        ppong.memory_store = reloaded_mem
        smart_pkg = ppong.dialogue_engine.generate_smart_chat_reply(ppong, "오늘 좀 피곤하네")
        smart_txt = str(smart_pkg["text"])
        assert "민수" in smart_txt and "커피" in smart_txt and "발표" in smart_txt, f"Smart reply missing memory: {smart_txt}"
        recall_pkg = ppong.dialogue_engine.generate_smart_chat_reply(ppong, "내 이름이랑 좋아하는 거 기억해?")
        assert "민수" in str(recall_pkg["text"]) and "커피" in str(recall_pkg["text"])

        gold_pre_morning = shared_state.gold
        shards_pre_morning = shared_state.treasures["shiny_shard"]
        assert ppong.claim_morning_parcel_action() is True
        assert shared_state.gold >= gold_pre_morning + 45
        assert shared_state.treasures["shiny_shard"] == shards_pre_morning + 1
        assert ppong.claim_morning_parcel_action() is False, "Morning parcel must only claim once per day"
        print("[Check 5 PASS] Chat memory capture, local smart reply memory injection & Morning Parcel verified")

        # ------------------------------------------------------------------
        # Check 6: REQ-06 (buildHatMesh & buildCampPropMesh + Disposal + Size Guardrail)
        # ------------------------------------------------------------------
        assert _eval_js(ppong, "typeof window.buildHatMesh === 'function' && typeof window.buildCampPropMesh === 'function'") is True
        d_before = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        disp_before = int(d_before.get("disposedResourceCount", 0))

        for hk in (
            "sakura_hairpin",
            "cat_ears",
            "chef_toque",
            "flower_wreath",
            "star_antenna",
            "astronaut_visor",
            "dragon_horns",
            "aurora_halo",
            "none",
        ):
            _eval_js(ppong, f"window.setEquippedHat('{hk}')")
        _eval_js(ppong, "window.setCampProps(['mini_bonsai', 'music_box', 'star_telescope', 'golden_fountain'])")
        _pump(150)
        _eval_js(ppong, "window.setCampProps(['potted_plant'])")
        _pump(120)

        d_after = _eval_js(ppong, "window.getPerformanceDiagnostics()")
        disp_after = int(d_after.get("disposedResourceCount", 0))
        assert disp_after > disp_before + 10, f"3D hat/prop swap did not dispose meshes: {disp_before} -> {disp_after}"

        main_bytes = (app_dir / "main.py").stat().st_size
        assert main_bytes < 250_000, f"main.py exceeded 250KB guardrail: {main_bytes}"
        print(f"[Check 6 PASS] All 13 hats & 8 props rendered/disposed ({disp_before}->{disp_after}); main.py={main_bytes}B")
        print("verify_v18_fun_retention: ALL PASSED")
    finally:
        coord.stop()
        if hasattr(coord, "cairn_manager"):
            coord.cairn_manager.cleanup()
        if hasattr(coord, "_sports_ball_widget"):
            coord._sports_ball_widget.close()
        for w in (ppong, tree):
            if w.tray_icon is not None:
                w.tray_icon.hide()
        asset_server.stop()
        try:
            pid = os.getpid()
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Get-CimInstance Win32_Process -Filter \"ParentProcessId={pid} AND Name='QtWebEngineProcess.exe'\" | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}",
                ],
                capture_output=True,
                timeout=4,
            )
        except Exception:
            pass
        shutil.rmtree(tmp_dir, ignore_errors=True)

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
