from pathlib import Path

from dotenv import load_dotenv


# 项目根目录路径（src/config.py 向上两级）
PROJECT_ROOT = Path(__file__).resolve().parents[1]
# 数据目录路径
DATA_DIR = PROJECT_ROOT / "data"
# SQLite 数据库文件路径
DB_PATH = DATA_DIR / "business.db"

# 加载项目根目录下的 .env 文件，导入环境变量（如 API Key）
load_dotenv(PROJECT_ROOT / ".env")
