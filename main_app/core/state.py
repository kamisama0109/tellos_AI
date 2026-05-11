"""
Tello の状態管理モジュール。

管理する状態:
  mode                      : 動作モード ("FOLLOW" / "STOP" / "LAND")
  battery                   : バッテリー残量 (int, %)
  current_gesture           : 現在保持中のジェスチャー文字列 or None
  gesture_start_time        : 保持開始タイムスタンプ (float) or None
  gesture_last_confirmed_time: 直前確定タイムスタンプ (float) or None
  last_command              : 最後に送信したコマンド文字列 or None
"""


def make_state() -> dict:
    """初期状態辞書を生成して返す。"""
    return {
        # ---- 動作制御 ----
        "mode":    "FOLLOW",
        "battery": 100,

        # ---- ジェスチャー確定管理 ----
        "current_gesture":            None,
        "gesture_start_time":         None,
        "gesture_last_confirmed_time": None,

        # ---- デバッグ / ログ用 ----
        "last_command": None,          # 最後に送信されたコマンド
    }


def get_state() -> dict:
    """グローバル状態辞書を返す。"""
    return _state


def set_battery(value: int) -> None:
    """バッテリー残量を更新する。"""
    _state["battery"] = value


# グローバル状態インスタンス（関数定義後に初期化）
_state = make_state()
