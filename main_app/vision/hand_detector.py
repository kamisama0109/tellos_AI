"""
手検出・ジェスチャー認識モジュール。
MediaPipe Hands を使用して指の本数と手の位置を返す。

ジェスチャー定義:
  0本（✊ グー）  → 追従モード（FOLLOW）
  1本（☝️ 人差し指）→ 停止モード（STOP）
  5本（✋ パー）  → 着陸モード（LAND）

安定化:
  同じジェスチャーが CONFIRM_FRAMES フレーム連続で確認されたときのみ確定。
  これにより誤検出・チャタリングを防ぐ。

Returns:
    dict | None:
        {
            "fingers": int,  # 0〜5
            "x": int,        # 手首の画面X座標（px）
            "y": int         # 手首の画面Y座標（px）
        }
        検出失敗時は None
"""

import logging

logger = logging.getLogger(__name__)

# ジェスチャー確定に必要な連続フレーム数
CONFIRM_FRAMES = 5

# ---------- MediaPipe の遅延インポート（import エラーを一箇所で捕捉） ----------
try:
    import mediapipe as mp

    _mp_hands = mp.solutions.hands
    _hands = _mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.5,
    )
    _MEDIAPIPE_OK = True
    logger.info("MediaPipe Hands 初期化完了")
except (ImportError, AttributeError) as e:
    _MEDIAPIPE_OK = False
    logger.warning(
        f"MediaPipe の初期化に失敗しました: {e}"
        " 'pip install mediapipe' を実行してください。"
        " 手ジェスチャー機能は無効です。"
    )

# ---------- 安定化バッファ ----------
_prev_fingers: int | None = None
_confirm_count: int = 0
_confirmed_fingers: int | None = None


def _count_fingers(hand_landmarks) -> int:
    """
    MediaPipe の手のランドマークから立っている指の本数を数える。

    親指: 左右の方向（X座標比較）
    人差し〜小指: 先端が第2関節より上にあるか
    """
    lm = hand_landmarks.landmark

    # 指先・第2関節のランドマーク番号
    tips = [4, 8, 12, 16, 20]   # 親指〜小指の先端
    pip_ids = [3, 6, 10, 14, 18]  # 親指〜小指の第2関節

    fingers = 0

    # 親指（X座標で判定：先端が第2関節より外側）
    if lm[tips[0]].x < lm[pip_ids[0]].x:
        fingers += 1

    # 人差し指〜小指（Y座標で判定：先端が第2関節より上 = Y値が小さい）
    for tip, pip in zip(tips[1:], pip_ids[1:]):
        if lm[tip].y < lm[pip].y:
            fingers += 1

    return fingers


def _stabilize(current: int) -> int | None:
    """
    CONFIRM_FRAMES 連続で同じジェスチャーが来たら確定値を返す。
    それ以外は None を返す。
    """
    global _prev_fingers, _confirm_count, _confirmed_fingers

    if current == _prev_fingers:
        _confirm_count += 1
    else:
        _prev_fingers = current
        _confirm_count = 1

    if _confirm_count >= CONFIRM_FRAMES:
        _confirmed_fingers = current
        return current

    return _confirmed_fingers  # 確定前は前回の確定値を継続


def detect_hand(frame) -> dict | None:
    """
    フレームから手を検出し、ジェスチャーと位置を返す。

    Args:
        frame: BGR 形式の numpy 配列（OpenCV フレーム）

    Returns:
        dict | None: {"fingers": int, "x": int, "y": int} または None
    """
    if not _MEDIAPIPE_OK or frame is None:
        return None

    import cv2

    h, w = frame.shape[:2]

    # MediaPipe は RGB を要求
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = _hands.process(rgb)

    if not results.multi_hand_landmarks:
        # 手が見えない → 安定化バッファはリセットしない（一瞬の消失を無視）
        return None

    hand = results.multi_hand_landmarks[0]
    fingers_raw = _count_fingers(hand)
    fingers = _stabilize(fingers_raw)

    # 手首（ランドマーク 0）を手の位置として使用
    wrist = hand.landmark[0]
    x = int(wrist.x * w)
    y = int(wrist.y * h)

    logger.debug(f"[HAND] fingers_raw={fingers_raw} confirmed={fingers} x={x} y={y}")

    if fingers is None:
        return None

    return {"fingers": fingers, "x": x, "y": y}
