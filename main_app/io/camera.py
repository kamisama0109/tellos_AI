"""
Telloカメラ映像取得モジュール。
UDP 11111 から H.264 ストリームを受信し、フレームを返す。

改善点:
  - CAP_PROP_BUFFERSIZE=1 で古いフレームを捨てて遅延を最小化
  - 取得失敗時は None を返す（呼び出し元で continue すること）
  - 遅延初期化（streamon後に初期化）
"""

import cv2
import logging

logger = logging.getLogger(__name__)

STREAM_URL = "udp://0.0.0.0:11111"

cap = None  # 遅延初期化用


def _init_camera():
    """カメラストリームを初期化する。"""
    global cap
    if cap is not None:
        return

    cap = cv2.VideoCapture(STREAM_URL, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # 古いフレームを捨てて遅延を削減

    if not cap.isOpened():
        logger.warning(f"カメラストリームを開けませんでした: {STREAM_URL}")
    else:
        logger.info("カメラストリームを初期化しました")


def get_frame():
    """
    最新フレームを取得して返す。
    取得失敗時は None を返す。

    Returns:
        numpy.ndarray | None: BGRフレーム
    """
    _init_camera()

    if cap is None or not cap.isOpened():
        logger.debug("カメラが初期化されていません")
        return None

    ret, frame = cap.read()
    if not ret:
        logger.debug("フレーム読み取り失敗")
        return None
    return frame
