# AI_Tello — Tello 人追従システム（ジェスチャー制御対応版）

Wi-Fi 接続した DJI Tello のカメラ映像から人を検出し、自動で追従します。
MediaPipe を使ったジェスチャーで停止・追従・着陸をリアルタイム制御できます。

---

## セットアップ

**⚠️ 重要**: 以下の手順はPCがインターネットに接続されている状態で実行してください（Tello Wi-Fi接続前）

### 1. 依存パッケージのインストール

```bash
pip install opencv-python mediapipe
```

### 2. モデルファイルの配置

```bash
python 03_models/download_model.py
```

`03_models/vision/haarcascade_fullbody.xml` が配置されます。

---

## 起動手順

1. PC を Tello の Wi-Fi（例: `TELLO-XXXXXX`）に接続
2. 以下を実行：

```bash
python -m main_app.main
```

3. 自動で以下が実行されます：
   - `command` → SDK モード開始
   - `streamon` → カメラ ON
   - `takeoff` → 離陸（※ 最初はコメントアウト推奨）
   - 人追従ループ開始

4. 終了：`Ctrl + C` で自動着陸

---

## ジェスチャー操作

| ジェスチャー | 指の本数 | 動作 |
|------------|---------|------|
| ✊ グー     | 0本     | 追従モード（FOLLOW）に切替 |
| ☝️ 人差し指 | 1本     | 停止モード（STOP）に切替 |
| ✋ パー     | 5本     | 着陸モード（LAND）に切替 → 手の位置へ移動して着陸 |

> **安定化**: 同じジェスチャーが 5 フレーム連続で確認されたときのみ確定（誤検出防止）

---

## 優先順位

```
① バッテリー ≤ 5% → 強制着陸（最優先）
② ジェスチャー → モード切替
③ 現在のモードに応じた動作
```

---

## 改善点まとめ

| # | 項目 | 内容 |
|---|------|------|
| ① | レート制限 | `send_safe()` で 0.2秒に1回だけ送信 |
| ② | フレーム失敗対策 | `None` なら `continue`（クラッシュしない）|
| ③ | ロストカウント | 10フレーム連続で人消失 → `stop` 送信 |
| ④ | 自動初期化 | `initialize()` で起動シーケンスを自動実行 |
| ⑤ | 安全着陸 | `Ctrl+C` で `land` を自動送信 |
| ⑥ | SAFE_MODE強化 | コマンドログも常時表示 |
| ⑦ | ログ強化 | 人の位置・サイズ・アクションを毎フレーム出力 |
| ⑧ | バッテリー安全 | 5%以下で自動着陸（UDP 8890 で常時受信）|
| ⑨ | コマンド衝突防止 | 1ループ1コマンド（左右優先、前後は次） |
| ⑩ | カメラ遅延対策 | `CAP_PROP_BUFFERSIZE=1` で古いフレームを破棄 |
| ⑪ | ジェスチャー制御 | MediaPipe Hands で指の本数を検出 |
| ⑫ | ジェスチャー安定化 | 5フレーム連続確定でチャタリング防止 |

---

## フォルダ構成

```
AI_Tello/
├── README.md
├── main_app/
│   ├── main.py                  # エントリーポイント
│   ├── config.py                # 調整パラメータ
│   ├── core/
│   │   ├── loop.py              # メインループ・初期化・安全着陸
│   │   ├── controller.py        # 追従ロジック・優先順位制御
│   │   └── state.py             # モード管理・バッテリー管理
│   ├── io/
│   │   ├── camera.py            # 映像取得・バッファ最適化
│   │   └── tello_client.py      # コマンド送信・バッテリー受信
│   └── vision/
│       ├── human_detector.py    # 人検出（Haar Cascade）
│       └── hand_detector.py     # 手検出・ジェスチャー認識（MediaPipe）
├── 02_logs/
│   └── runtime.log
└── 03_models/
    ├── download_model.py
    └── vision/
        └── haarcascade_fullbody.xml
```

---

## config.py で調整できる値

| 変数 | 意味 | デフォルト |
|------|------|-----------|
| `CENTER_LEFT` | 左移動の閾値（画素） | 200 |
| `CENTER_RIGHT` | 右移動の閾値（画素） | 400 |
| `MIN_SIZE` | 前進の閾値（人の幅） | 100 |
| `MAX_SIZE` | 後退の閾値（人の幅） | 200 |

その他の調整値：

| ファイル | 変数 | 意味 | デフォルト |
|---------|------|------|-----------|
| `tello_client.py` | `SEND_INTERVAL` | 送信間隔（秒） | 0.2 |
| `tello_client.py` | `SAFE_MODE` | 安全確認モード | True |
| `controller.py` | `LOST_THRESHOLD` | ロスト判定フレーム数 | 10 |
| `controller.py` | `BATTERY_CRITICAL` | 強制着陸しきい値（%） | 5 |
| `hand_detector.py` | `CONFIRM_FRAMES` | ジェスチャー確定フレーム数 | 5 |

---

## 注意事項

- GPS なし → 絶対位置不明。室内での使用を推奨
- Wi-Fi 依存のため遅延あり
- **最初は `SAFE_MODE = True` かつ `takeoff` コメントアウトで動作確認すること**
- ジェスチャーは Tello カメラ映像内の手を対象とします（PCカメラではありません）
