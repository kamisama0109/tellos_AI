"""
メインループモジュール。

処理フロー:
  1. initialize() で Tello を SDK モードに移行・離陸
  2. フレーム取得 → 人検出 → 手検出 → ジェスチャー確定 → 制御
  3. Ctrl+C で安全着陸
"""

import logging
import sys
import os
import time

# ログ設定
import pathlib
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
LOG_DIR = PROJECT_ROOT / "02_logs"
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "runtime.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

from main_app.io.camera import get_frame
from main_app.io.tello_client import send, receive_state
from main_app.vision.human_detector import detect_human
from main_app.vision.hand_detector import detect_hand
from main_app.core.controller import decide_and_execute
from main_app.core.state import get_state, set_battery
from main_app.core.gesture import update_gesture, get_hold_remaining


def initialize() -> None:
    """Tello を起動シーケンスで初期化する。"""
    logger.info("=== 初期化開始 ===")
    send("command")
    time.sleep(0.5)
    send("streamon")
    time.sleep(0.5)

    # ⚠️ 安全確認が取れたらコメントを外す
    # send("takeoff")
    # time.sleep(3)

    logger.info("=== 初期化完了 ===")


def run() -> None:
    """メインループを実行する。Ctrl+C で安全着陸して終了。"""
    initialize()

    state = get_state()
    logger.info("=== 追従ループ開始 ===")

    try:
        while True:
            # ---- フレーム取得 ----
            frame = get_frame()
            if frame is None:
                logger.warning("[LOOP] フレーム取得失敗 → スキップ")
                continue

            # ---- バッテリー更新 ----
            battery = receive_state()
            if battery is not None:
                set_battery(battery)
                if battery <= 10:
                    logger.warning(f"[BATTERY] 残量低下: {battery}%")

            # ---- 人検出 ----
            human = detect_human(frame)
            if human:
                logger.debug(f"[HUMAN] x={human['x']} size={human['size']}")
            else:
                logger.debug("[HUMAN] 未検出")

            # ---- 手検出 ----
            hand = detect_hand(frame)

            # ---- ジェスチャー変換（指の本数 → ジェスチャー文字列）----
            raw_gesture = None
            if hand is not None:
                fingers = hand["fingers"]
                if fingers == 0:
                    raw_gesture = "FOLLOW"
                elif fingers == 1:
                    raw_gesture = "STOP"
                elif fingers == 5:
                    raw_gesture = "LAND"
                logger.debug(f"[HAND] fingers={fingers} raw_gesture={raw_gesture}")

                # UIフィードバック: 確定まで残り秒数
                remaining_str = get_hold_remaining(state)
                if remaining_str and raw_gesture is not None:
                    logger.debug(f"[GESTURE] {raw_gesture}: {remaining_str}")

            # ---- ジェスチャー確定（3秒ホールド）----
            confirmed_gesture = update_gesture(state, raw_gesture)
            if confirmed_gesture:
                logger.info(f"[GESTURE] ✅ 確定: {confirmed_gesture}")

            # ---- 制御 ----
            decide_and_execute(human, hand, state, confirmed_gesture)

    except KeyboardInterrupt:
        logger.info("=== Ctrl+C 受信 → 着陸中 ===")
        send("land")
        logger.info("=== 終了 ===")
