"""
ジェスチャー確定モジュール。

ロジック:
  - 同じジェスチャーが GESTURE_HOLD_TIME 秒継続 → 確定
  - LAND は緊急性あり → 即時確定（ホールド不要）
  - 手が消えた（None）→ 即リセット
  - 確定後は COOLDOWN_TIME 秒クールダウン（LAND は例外で即時割り込み可）
  - 不安定ジェスチャー（切り替え多発）はログに記録

UI フィードバック用:
  get_hold_remaining(state)  → 「あと X.X 秒」文字列
  get_hold_progress(state)   → 0.0〜1.0（プログレスバー用）
"""

import time
import logging

logger = logging.getLogger(__name__)

# ---- 設定値 ----
GESTURE_HOLD_TIME = 3.0    # 確定に必要な継続秒数
COOLDOWN_TIME     = 2.0    # 確定後の受付停止秒数


def update_gesture(state: dict, detected_gesture: str | None) -> str | None:
    """
    フレームごとに呼び出し、ジェスチャーの確定判定を行う。

    Args:
        state:             グローバル状態辞書
        detected_gesture:  今フレームのジェスチャー文字列 or None

    Returns:
        確定ジェスチャー文字列（"STOP" / "FOLLOW" / "LAND"）or None
    """
    now = time.time()

    # ================================================================
    # ① 手が消えた → 即リセット
    # ================================================================
    if detected_gesture is None:
        if state["current_gesture"] is not None:
            logger.debug("[GESTURE] 手消えた → 状態リセット")
        state["current_gesture"]    = None
        state["gesture_start_time"] = None
        return None

    # ================================================================
    # ② LAND は即時確定（緊急性最優先）
    # ================================================================
    if detected_gesture == "LAND":
        cooldown_end = (state.get("gesture_last_confirmed_time") or 0) + COOLDOWN_TIME
        # クールダウン中でも LAND は割り込み可
        logger.info("[GESTURE] 🚨 LAND 即時確定（緊急割り込み）")
        state["current_gesture"]              = None
        state["gesture_start_time"]           = None
        state["gesture_last_confirmed_time"]  = now
        return "LAND"

    # ================================================================
    # ③ クールダウン中（LAND 以外は無視）
    # ================================================================
    last_confirmed = state.get("gesture_last_confirmed_time") or 0
    if now - last_confirmed < COOLDOWN_TIME:
        remaining = COOLDOWN_TIME - (now - last_confirmed)
        logger.debug(f"[GESTURE] クールダウン中 ({remaining:.1f}s 残) → {detected_gesture} 無視")
        return None

    # ================================================================
    # ④ 同じジェスチャーの継続チェック
    # ================================================================
    if detected_gesture == state["current_gesture"]:
        # 初回フレーム → タイマー開始
        if state["gesture_start_time"] is None:
            state["gesture_start_time"] = now
            logger.debug(f"[GESTURE] タイマー開始: {detected_gesture}")
            return None

        elapsed = now - state["gesture_start_time"]

        # 3秒経過 → 確定
        if elapsed >= GESTURE_HOLD_TIME:
            logger.info(f"[GESTURE] ✅ 確定: {detected_gesture} ({elapsed:.1f}s 保持)")
            state["current_gesture"]             = None
            state["gesture_start_time"]          = None
            state["gesture_last_confirmed_time"] = now
            return detected_gesture

        # 継続中（未確定）
        logger.debug(f"[GESTURE] 保持中: {detected_gesture} {elapsed:.1f}/{GESTURE_HOLD_TIME}s")
        return None

    # ================================================================
    # ⑤ ジェスチャー切り替え検出
    # ================================================================
    if state["current_gesture"] is not None:
        logger.info(
            f"[GESTURE] ⚠️ 不安定 → 無視 ({state['current_gesture']} → {detected_gesture})"
        )

    state["current_gesture"]    = detected_gesture
    state["gesture_start_time"] = now
    return None


# ------------------------------------------------------------------ #
#  UI フィードバック用ヘルパー                                          #
# ------------------------------------------------------------------ #

def get_hold_remaining(state: dict) -> str:
    """
    現在のジェスチャーが確定するまでの残り時間を文字列で返す。

    Returns:
        例: "✋ HOLD 1.8s"  /  "" （保持中でない場合）
    """
    if state["current_gesture"] is None or state["gesture_start_time"] is None:
        return ""
    elapsed   = time.time() - state["gesture_start_time"]
    remaining = GESTURE_HOLD_TIME - elapsed
    if remaining <= 0:
        return f"[{state['current_gesture']}] 確定中..."
    return f"{state['current_gesture']} HOLD {remaining:.1f}s"


def get_hold_progress(state: dict) -> float:
    """
    ホールド進捗を 0.0〜1.0 で返す（プログレスバー用）。
    保持中でない場合は 0.0 を返す。
    """
    if state["current_gesture"] is None or state["gesture_start_time"] is None:
        return 0.0
    elapsed = time.time() - state["gesture_start_time"]
    return min(elapsed / GESTURE_HOLD_TIME, 1.0)
