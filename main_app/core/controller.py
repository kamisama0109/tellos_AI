"""
追従ロジック・ジェスチャー制御モジュール。

優先順位（上が高い）:
  1. バッテリー残量 ≤ BATTERY_CRITICAL → 強制着陸
  2. ジェスチャー確定時のみ → モード変更（ログ付き）
  3. 現在モードに応じた動作

動作モード:
  FOLLOW : 人を中央に追従
  STOP   : その場停止
  LAND   : 手の位置へ移動 → 中央に来たら着陸

改善点（今バージョン）:
  - ジェスチャーは「確定時のみ」モードを変更
  - LAND中に手が消えたら stop（安全処理）
  - FOLLOW復帰時は一瞬 stop → 安全に再開
  - モード変更時に明示ログ出力
  - 送信コマンドを state["last_command"] に記録
  - 1ループ1コマンド
"""

import time
import logging
from main_app.io.tello_client import send_safe
from main_app.config import CENTER_LEFT, CENTER_RIGHT, MIN_SIZE, MAX_SIZE

logger = logging.getLogger(__name__)

# ---- 設定値 ----
BATTERY_CRITICAL    = 5    # この%以下で強制着陸
LOST_THRESHOLD      = 10   # 人が消えてこのフレーム数で stop
FOLLOW_RESUME_PAUSE = 0.2  # FOLLOW復帰時の一時停止秒数

_lost_count    = 0          # 人ロストカウンター（モジュールレベル）
_prev_mode     = "FOLLOW"   # 前フレームのモード（FOLLOW復帰検出用）


def _send(state: dict, cmd: str) -> None:
    """send_safe を呼び、コマンドを state["last_command"] に記録する。"""
    send_safe(cmd)
    state["last_command"] = cmd


def decide_and_execute(
    human:   dict | None,
    hand:    dict | None,
    state:   dict,
    gesture: str  | None,
) -> None:
    """
    状態・検出結果を受け取り、Tello へコマンドを送信する。

    Args:
        human:   人検出結果 {"x": int, "size": int} or None
        hand:    手検出結果 {"fingers": int, "x": int, "size": int} or None
        state:   グローバル状態辞書
        gesture: 確定済みジェスチャー文字列 or None
    """
    global _lost_count, _prev_mode

    # ================================================================
    # ① バッテリー最優先
    # ================================================================
    if state["battery"] <= BATTERY_CRITICAL:
        logger.warning(f"[BATTERY] 🔋 残量 {state['battery']}% → 強制着陸")
        _send(state, "land")
        return

    # ================================================================
    # ② ジェスチャー確定時のみモード変更
    # ================================================================
    if gesture:
        prev = state["mode"]
        state["mode"] = gesture          # "STOP" / "FOLLOW" / "LAND"
        logger.info(f"[MODE CHANGE] {prev} → {state['mode']} ✅")

    mode = state["mode"]

    # ================================================================
    # ③ FOLLOW 復帰検出 → 一瞬 stop して安全に再開
    # ================================================================
    if mode == "FOLLOW" and _prev_mode != "FOLLOW":
        logger.info("[FOLLOW] 復帰 → 一時 stop してから追従再開")
        _send(state, "stop")
        time.sleep(FOLLOW_RESUME_PAUSE)
        _prev_mode = mode
        return

    _prev_mode = mode

    # ================================================================
    # ④ モード別動作
    # ================================================================

    # ---- STOP ----
    if mode == "STOP":
        _send(state, "stop")
        logger.debug("[ACTION] stop")
        return

    # ---- LAND（手の位置へ移動 → 中央で着陸）----
    if mode == "LAND":
        if hand is None:
            logger.warning("[LAND] ⚠️ 手が消えた → stop")
            _send(state, "stop")
            return

        x    = hand["x"]
        size = hand.get("size", 150)
        cmd  = None

        if x > CENTER_RIGHT:
            cmd = "right 20"
        elif x < CENTER_LEFT:
            cmd = "left 20"
        elif size < MIN_SIZE:
            cmd = "forward 20"
        elif size > MAX_SIZE:
            cmd = "back 20"
        else:
            # 手が中央・適切距離 → 着陸
            cmd = "land"

        _send(state, cmd)
        logger.info(f"[LAND] hand x={x} size={size} → {cmd}")
        return

    # ---- FOLLOW ----
    if human is None:
        _lost_count += 1
        logger.debug(f"[FOLLOW] 人ロスト {_lost_count}/{LOST_THRESHOLD}")
        if _lost_count >= LOST_THRESHOLD:
            _send(state, "stop")
            logger.info("[FOLLOW] ロスト閾値超え → stop")
        return

    _lost_count = 0   # 人を再検出したらリセット

    x    = human["x"]
    size = human["size"]
    cmd  = None

    # 左右優先、前後は次フレームで対応（1ループ1コマンド）
    if x > CENTER_RIGHT:
        cmd = "right 20"
    elif x < CENTER_LEFT:
        cmd = "left 20"
    elif size < MIN_SIZE:
        cmd = "forward 30"
    elif size > MAX_SIZE:
        cmd = "back 30"

    if cmd:
        _send(state, cmd)
        logger.info(f"[FOLLOW] human x={x} size={size} → {cmd}")
    else:
        logger.debug(f"[FOLLOW] 中央維持中 x={x} size={size}")
