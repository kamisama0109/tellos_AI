"""
Tello へのコマンド送信・状態受信モジュール。

改善点:
  - send_safe() でレート制限（SEND_INTERVAL 秒に1回）
  - SAFE_MODE=True のときはコマンドを print するだけ
  - バックグラウンドスレッドで UDP 8890 からバッテリー値を受信
  - 受信したバッテリー値を core.state.set_battery() で共有
"""

import socket
import time
import threading
import logging

logger = logging.getLogger(__name__)

# ---------- 設定 ----------
TELLO_IP   = "192.168.10.1"
TELLO_PORT = 8889
TELLO_ADDR = (TELLO_IP, TELLO_PORT)

SEND_INTERVAL = 0.2   # コマンド送信の最小間隔（秒）

# True: 実際には送信せず print のみ（安全確認モード）
SAFE_MODE = True

# ---------- ソケット ----------
_cmd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
_cmd_sock.bind(("", 9000))

_last_send_time: float = 0.0

# ---------- バッテリー値共有 ----------
_latest_battery: int | None = None


# ---------- コマンド送信 ----------

def send(cmd: str) -> None:
    """
    コマンドを即時送信する（レート制限なし）。
    初期化シーケンス用。

    Args:
        cmd: Tello SDK コマンド文字列
    """
    if SAFE_MODE:
        print(f"[SAFE] >>> {cmd}")
        return

    _cmd_sock.sendto(cmd.encode(), TELLO_ADDR)
    logger.info(f"[CMD] {cmd}")


def send_safe(cmd: str) -> None:
    """
    レート制限付きコマンド送信。
    SEND_INTERVAL 秒以内に連続送信しない。

    Args:
        cmd: Tello SDK コマンド文字列
    """
    global _last_send_time

    now = time.time()
    if now - _last_send_time < SEND_INTERVAL:
        return  # まだ待機中

    _last_send_time = now

    if SAFE_MODE:
        print(f"[SAFE] >>> {cmd}")
        return

    _cmd_sock.sendto(cmd.encode(), TELLO_ADDR)
    logger.info(f"[CMD] {cmd}")


# ---------- バッテリー受信（バックグラウンド） ----------

def _listen_state() -> None:
    """
    UDP 8890 から Tello のテレメトリを受信し続け、
    バッテリー値を共有する。
    """
    # インポートは循環参照を避けるため遅延
    from main_app.core import state as state_module

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("", 8890))
    except OSError as e:
        logger.warning(f"状態ポート 8890 のバインドに失敗: {e}")
        return

    logger.info("状態受信スレッド開始（UDP 8890）")

    while True:
        try:
            data, _ = sock.recvfrom(1024)
            text = data.decode("utf-8").strip()

            # "pitch:0;roll:0;bat:85;..." をパース
            for item in text.split(";"):
                item = item.strip()
                if item.startswith("bat:"):
                    bat_val = int(item.split(":")[1])
                    global _latest_battery
                    _latest_battery = bat_val
                    state_module.set_battery(bat_val)
                    break

        except Exception as e:
            logger.debug(f"状態受信エラー: {e}")


def receive_state() -> int | None:
    """
    最新のバッテリー値を返す。
    受信していない場合は None を返す。

    Returns:
        int | None: バッテリー残量（%）または None
    """
    return _latest_battery


# モジュールロード時にバックグラウンド受信を開始
_state_thread = threading.Thread(target=_listen_state, daemon=True)
_state_thread.start()
