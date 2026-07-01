from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path


# 项目根目录路径（脚本所在位置向上两级）
PROJECT_ROOT = Path(__file__).resolve().parents[1]
# SQLite数据库文件路径
DB_PATH = PROJECT_ROOT / "data" / "business.db"


# 产品数据：(产品ID, 产品名称, 分类, 价格)
PRODUCTS = [
    ("P001", "AI 编程课", "课程", 399),
    ("P002", "数据分析训练营", "课程", 699),
    ("P003", "智能办公会员", "软件", 99),
    ("P004", "企业知识库套餐", "软件", 1299),
    ("P005", "Prompt 工程手册", "电子书", 59),
    ("P006", "Python 自动化课", "课程", 499),
]

# 客户来源渠道列表
CHANNELS = ["官网", "小红书", "公众号", "B站", "朋友推荐"]
# 客户所在城市列表
CITIES = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京"]
# 销售人员列表
SALES = ["张敏", "李洋", "陈晨", "王宁"]


def reset_database(conn: sqlite3.Connection) -> None:
    """
    重置数据库，删除现有表并重新创建表结构

    涉及三张表：
    - customers: 客户信息表
    - products: 产品信息表
    - orders: 订单信息表

    Args:
        conn: SQLite数据库连接对象
    """
    cursor = conn.cursor()
    cursor.executescript(
        """
        -- 删除现有表（如果存在），按外键依赖顺序删除
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS customers;
        DROP TABLE IF EXISTS products;

        -- 创建客户信息表
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,   -- 客户ID（主键）
            customer_name TEXT NOT NULL,    -- 客户名称
            city TEXT NOT NULL,             -- 所在城市
            register_date TEXT NOT NULL,    -- 注册日期（ISO格式）
            channel TEXT NOT NULL           -- 来源渠道
        );

        -- 创建产品信息表
        CREATE TABLE products (
            product_id TEXT PRIMARY KEY,    -- 产品ID（主键）
            product_name TEXT NOT NULL,     -- 产品名称
            category TEXT NOT NULL,         -- 产品分类
            price REAL NOT NULL             -- 产品价格
        );

        -- 创建订单信息表
        CREATE TABLE orders (
            order_id TEXT PRIMARY KEY,      -- 订单ID（主键）
            customer_id TEXT NOT NULL,      -- 客户ID（外键）
            product_id TEXT NOT NULL,       -- 产品ID（外键）
            order_date TEXT NOT NULL,       -- 下单日期（ISO格式）
            quantity INTEGER NOT NULL,      -- 购买数量
            amount REAL NOT NULL,           -- 订单金额
            payment_status TEXT NOT NULL,   -- 支付状态（已支付/未支付）
            refund_amount REAL NOT NULL DEFAULT 0,  -- 退款金额（默认0）
            sales_owner TEXT NOT NULL,      -- 销售人员
            FOREIGN KEY(customer_id) REFERENCES customers(customer_id),
            FOREIGN KEY(product_id) REFERENCES products(product_id)
        );
        """
    )
    conn.commit()


def seed_database(conn: sqlite3.Connection) -> None:
    """
    填充示例数据到数据库

    生成规则：
    - 80个客户（注册日期在2026年1月1日至5月1日之间）
    - 240个订单（下单日期在2026年1月1日至6月1日之间）
    - 支付成功率约92%
    - 退款率约8%，退款比例为30%/50%/100%

    Args:
        conn: SQLite数据库连接对象
    """
    random.seed(42)  # 设置随机种子，保证每次生成的数据一致
    cursor = conn.cursor()

    # 插入产品数据
    cursor.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?)",
        PRODUCTS,
    )

    # 生成客户数据
    start_day = date(2026, 1, 1)
    customers = []
    for index in range(1, 81):
        # 注册日期在起始日之后0-120天内随机
        register_day = start_day + timedelta(days=random.randint(0, 120))
        customers.append(
            (
                f"C{index:03d}",          # 客户ID：C001-C080
                f"客户{index:03d}",       # 客户名称：客户001-客户080
                random.choice(CITIES),    # 随机选择城市
                register_day.isoformat(), # 注册日期（ISO格式字符串）
                random.choice(CHANNELS),  # 随机选择来源渠道
            )
        )
    cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)

    # 生成订单数据
    orders = []
    for index in range(1, 241):
        # 随机选择产品
        product_id, _, _, price = random.choice(PRODUCTS)
        # 购买数量：1件占70%，2件占20%，3件占10%
        quantity = random.choices([1, 2, 3], weights=[0.7, 0.2, 0.1])[0]
        amount = price * quantity  # 订单金额 = 单价 × 数量
        # 下单日期在起始日之后0-150天内随机
        order_day = start_day + timedelta(days=random.randint(0, 150))
        # 支付状态：约92%概率已支付
        paid = random.random() > 0.08
        # 退款金额：约8%概率产生退款，退款比例随机为30%/50%/100%
        refund_amount = round(amount * random.choice([0.3, 0.5, 1.0]), 2) if random.random() < 0.08 else 0
        orders.append(
            (
                f"O{index:04d}",          # 订单ID：O0001-O0240
                random.choice(customers)[0],  # 随机选择客户ID
                product_id,               # 产品ID
                order_day.isoformat(),    # 下单日期（ISO格式字符串）
                quantity,                 # 购买数量
                amount,                   # 订单金额
                "已支付" if paid else "未支付",  # 支付状态
                refund_amount,            # 退款金额
                random.choice(SALES),     # 随机选择销售人员
            )
        )
    cursor.executemany(
        """
        INSERT INTO orders (
            order_id, customer_id, product_id, order_date, quantity, amount,
            payment_status, refund_amount, sales_owner
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        orders,
    )
    conn.commit()


def main() -> None:
    """主函数，执行数据库初始化流程"""
    # 确保数据目录存在
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # 连接数据库并执行重置和填充操作
    with sqlite3.connect(DB_PATH) as conn:
        reset_database(conn)
        seed_database(conn)
    print(f"Sample database created: {DB_PATH}")


if __name__ == "__main__":
    main()
