"""
人検出モジュール。
OpenCV の Haar Cascade（全身）を使用。
検出した人物の画面中心X座標と幅を返す。
"""

import cv2
import os
import logging

logger = logging.getLogger(__name__)

# モデルパス（絶対パス）
import pathlib
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
_MODEL_PATH = PROJECT_ROOT / "03_models" / "vision" / "haarcascade_fullbody.xml"

cascade = cv2.CascadeClassifier(_MODEL_PATH)

if cascade.empty():
    logger.error(f"Cascade モデルの読み込み失敗: {_MODEL_PATH}")
    logger.error("03_models/vision/ に haarcascade_fullbody.xml を配置してください。")


def detect_human(frame) -> dict | None:
    """
    フレームから人を検出する。

    Args:
        frame: OpenCV BGRフレーム

    Returns:
        {"x": 検出中心X, "size": 検出幅} または None
    """
    if frame is None:
        return None

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    humans = cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=4,
        minSize=(30, 30),
    )

    if len(humans) == 0:
        return None

    # 最初に検出された人物を使用
    x, y, w, h = humans[0]

    return {
        "x":    x + w // 2,
        "size": w,
    }
