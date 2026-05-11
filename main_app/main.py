import sys
import pathlib

# プロジェクトルートをPythonパスに追加
PROJECT_ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from main_app.core.loop import run

if __name__ == "__main__":
    run()
