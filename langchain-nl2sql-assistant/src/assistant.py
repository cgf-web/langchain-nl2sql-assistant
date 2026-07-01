from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass

import pandas as pd
from langchain_community.utilities import SQLDatabase

from src.config import DB_PATH
from src.sql_guard import extract_sql, validate_readonly_sql


# 数据库表结构提示信息，用于提供给 LLM 生成正确的 SQL
SCHEMA_HINT = """
数据库包含三张表：
1. customers：客户表
   - customer_id：客户ID
   - customer_name：客户名称
   - city：城市
   - register_date：注册日期
   - channel：注册来源渠道
2. products：商品表
   - product_id：商品ID
   - product_name：商品名称
   - category：商品品类
   - price：商品单价
3. orders：订单表
   - order_id：订单ID
   - customer_id：客户ID
   - product_id：商品ID
   - order_date：下单日期
   - quantity：购买数量
   - amount：订单金额
   - payment_status：支付状态，可能为 已支付 / 未支付
   - refund_amount：退款金额
   - sales_owner：销售负责人
"""


@dataclass
class QueryResult:
    """查询结果数据类，封装完整的问答结果"""
    question: str        # 用户原始问题
    sql: str             # 生成的 SQL 语句
    dataframe: pd.DataFrame  # 查询结果数据
    summary: str         # 分析总结文本
    used_llm: bool       # 是否使用了真实 LLM（True）还是离线规则（False）


def get_database() -> SQLDatabase:
    """获取 LangChain SQLDatabase 实例，用于与 SQLite 数据库交互"""
    return SQLDatabase.from_uri(f"sqlite:///{DB_PATH.as_posix()}")


def get_llm():
    """
    根据环境变量获取 LLM 实例

    优先级：
    1. 如果 FORCE_OFFLINE=1，则返回 None（强制离线模式）
    2. 如果配置了 DEEPSEEK_API_KEY，使用 DeepSeek 模型
    3. 如果配置了 OPENAI_API_KEY，使用 OpenAI 模型
    4. 否则返回 None（离线模式）

    Returns:
        ChatOpenAI 实例或 None
    """
    # 强制离线模式
    if os.getenv("FORCE_OFFLINE", "").lower() in {"1", "true", "yes"}:
        return None

    # 获取 API Key
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    # 未配置任何 API Key，返回 None
    if not deepseek_key and not openai_key:
        return None

    # 尝试导入 ChatOpenAI（可能未安装）
    try:
        from langchain_openai import ChatOpenAI
    except Exception:
        return None

    # 优先使用 DeepSeek
    if deepseek_key:
        return ChatOpenAI(
            api_key=deepseek_key,
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            temperature=0,  # 零温度确保结果确定性
        )

    # 使用 OpenAI
    if openai_key:
        return ChatOpenAI(
            api_key=openai_key,
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0,
        )

    return None


def get_sql_query_chain(llm, db: SQLDatabase):
    """
    获取 LangChain SQL 查询链

    兼容新旧版本的 langchain 导入方式
    """
    try:
        from langchain.chains import create_sql_query_chain
    except Exception:
        from langchain_classic.chains import create_sql_query_chain

    return create_sql_query_chain(llm, db)


def offline_sql(question: str) -> str:
    """
    离线 SQL 生成规则，当没有 API Key 时使用规则匹配生成 SQL

    根据用户问题中的关键词匹配预设的 SQL 模板，支持以下场景：
    - 按月份统计销售额
    - 按品类统计销售额
    - 按渠道统计订单数
    - 复购用户最多的城市
    - 销售人员业绩统计
    - 退款金额最高的订单
    - TOP 商品排行

    Args:
        question: 用户自然语言问题

    Returns:
        匹配到的 SQL 语句
    """
    q = question.lower()

    # 按月份统计销售额
    if "每个月" in question or "月份" in question or "月" in question:
        return """
        SELECT strftime('%Y-%m', order_date) AS month,
               ROUND(SUM(amount - refund_amount), 2) AS net_sales
        FROM orders
        WHERE payment_status = '已支付'
        GROUP BY month
        ORDER BY month
        """

    # 按品类统计销售额
    if "品类" in question or "类别" in question:
        return """
        SELECT p.category,
               ROUND(SUM(o.amount - o.refund_amount), 2) AS net_sales
        FROM orders o
        JOIN products p ON o.product_id = p.product_id
        WHERE o.payment_status = '已支付'
        GROUP BY p.category
        ORDER BY net_sales DESC
        """

    # 按渠道统计订单数和销售额
    if "渠道" in question:
        return """
        SELECT c.channel,
               COUNT(o.order_id) AS order_count,
               ROUND(SUM(o.amount - o.refund_amount), 2) AS net_sales
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.payment_status = '已支付'
        GROUP BY c.channel
        ORDER BY order_count DESC
        """

    # 复购用户最多的城市
    if "城市" in question or "复购" in question:
        return """
        SELECT c.city,
               COUNT(DISTINCT o.customer_id) AS repeat_customers
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.customer_id IN (
            SELECT customer_id
            FROM orders
            WHERE payment_status = '已支付'
            GROUP BY customer_id
            HAVING COUNT(*) >= 2
        )
        GROUP BY c.city
        ORDER BY repeat_customers DESC
        LIMIT 5
        """

    # 销售人员业绩统计
    if "销售员" in question or "销售" in question:
        return """
        SELECT sales_owner,
               COUNT(order_id) AS order_count,
               ROUND(SUM(amount - refund_amount), 2) AS net_sales
        FROM orders
        WHERE payment_status = '已支付'
        GROUP BY sales_owner
        ORDER BY net_sales DESC
        """

    # 退款金额最高的订单
    if "退款" in question:
        return """
        SELECT order_id, customer_id, product_id, order_date, refund_amount
        FROM orders
        WHERE refund_amount > 0
        ORDER BY refund_amount DESC
        LIMIT 5
        """

    # TOP 商品排行
    if "top" in q or "前" in question:
        return """
        SELECT p.product_name,
               COUNT(o.order_id) AS order_count,
               ROUND(SUM(o.amount - o.refund_amount), 2) AS net_sales
        FROM orders o
        JOIN products p ON o.product_id = p.product_id
        WHERE o.payment_status = '已支付'
        GROUP BY p.product_name
        ORDER BY net_sales DESC
        LIMIT 10
        """

    # 默认：统计已支付订单概况
    return """
    SELECT COUNT(*) AS paid_orders,
           ROUND(SUM(amount - refund_amount), 2) AS net_sales,
           ROUND(AVG(amount), 2) AS avg_order_amount
    FROM orders
    WHERE payment_status = '已支付'
    """


def generate_sql(question: str, llm, db: SQLDatabase) -> tuple[str, bool]:
    """
    根据用户问题生成 SQL 语句

    Args:
        question: 用户自然语言问题
        llm: LLM 实例（可能为 None）
        db: SQLDatabase 实例

    Returns:
        元组：(验证后的 SQL 语句, 是否使用了 LLM)
    """
    # 离线模式：使用规则匹配
    if llm is None:
        return validate_readonly_sql(offline_sql(question)), False

    # 在线模式：使用 LLM 生成 SQL
    sql_chain = get_sql_query_chain(llm, db)
    raw_sql = sql_chain.invoke(
        {
            "question": (
                "请根据 SQLite 语法生成一条只读 SQL。"
                "不要解释，不要使用 Markdown，只返回 SQL。"
                f"\n{SCHEMA_HINT}\n用户问题：{question}"
            )
        }
    )
    # 提取并验证 SQL
    return validate_readonly_sql(extract_sql(raw_sql)), True


def run_sql(sql: str) -> pd.DataFrame:
    """
    执行 SQL 语句并返回结果

    Args:
        sql: 要执行的 SQL 语句

    Returns:
        查询结果的 DataFrame
    """
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(sql, conn)


def offline_summary(question: str, df: pd.DataFrame) -> str:
    """
    离线模式下生成分析总结

    根据查询结果的结构，自动生成简洁的中文总结

    Args:
        question: 用户问题
        df: 查询结果 DataFrame

    Returns:
        分析总结文本
    """
    if df.empty:
        return "没有查询到符合条件的数据，可以换一个时间范围或分析维度再试。"

    rows = len(df)
    cols = "、".join(df.columns.astype(str).tolist())
    numeric_cols = df.select_dtypes(include="number").columns.tolist()

    # 如果有数值列，找出最大值所在行并生成总结
    if numeric_cols:
        metric = numeric_cols[-1]
        top_row = df.sort_values(metric, ascending=False).iloc[0]
        dimension_cols = [col for col in df.columns if col not in numeric_cols]
        if dimension_cols:
            dimension = dimension_cols[0]
            return (
                f"本次查询返回 {rows} 行数据，主要字段包括 {cols}。"
                f"其中 {dimension} 为 {top_row[dimension]} 的 {metric} 最高，数值为 {top_row[metric]}。"
            )

    # 默认总结
    return f"本次查询返回 {rows} 行数据，主要字段包括 {cols}，可结合表格继续查看明细。"


def generate_summary(question: str, sql: str, df: pd.DataFrame, llm) -> str:
    """
    生成分析总结

    Args:
        question: 用户问题
        sql: 执行的 SQL 语句
        df: 查询结果 DataFrame
        llm: LLM 实例（可能为 None）

    Returns:
        分析总结文本
    """
    # 离线模式：使用规则生成总结
    if llm is None:
        return offline_summary(question, df)

    # 在线模式：使用 LLM 生成总结
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate

    # 获取数据预览（前20行）
    preview = df.head(20).to_markdown(index=False)
    # 构建提示模板
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "你是一个业务数据分析助手。根据用户问题、SQL 和查询结果，"
                "用中文给出 2-3 句简洁分析，不要编造结果中没有的数据。",
            ),
            (
                "human",
                "用户问题：{question}\nSQL：{sql}\n查询结果预览：\n{preview}",
            ),
        ]
    )
    # 构建执行链：提示 → LLM → 输出解析
    chain = prompt | llm | StrOutputParser()
    return chain.invoke({"question": question, "sql": sql, "preview": preview})


def answer_question(question: str) -> QueryResult:
    """
    核心问答函数，完整处理用户问题

    处理流程：
    1. 检查数据库是否存在
    2. 获取数据库连接和 LLM 实例
    3. 根据问题生成 SQL（离线规则或 LLM）
    4. 执行 SQL 获取结果
    5. 生成分析总结
    6. 返回完整的查询结果

    Args:
        question: 用户自然语言问题

    Returns:
        QueryResult 对象，包含 SQL、结果数据和分析总结

    Raises:
        FileNotFoundError: 数据库文件不存在时
    """
    # 检查数据库是否存在
    if not DB_PATH.exists():
        raise FileNotFoundError("未找到样例数据库，请先运行：python scripts/init_db.py")

    # 获取数据库连接和 LLM
    db = get_database()
    llm = get_llm()

    # 生成 SQL
    sql = generate_sql(question, llm, db)[0]
    used_llm = llm is not None

    # 执行 SQL
    df = run_sql(sql)

    # 生成分析总结
    summary = generate_summary(question, sql, df, llm)

    # 返回结果，清理 SQL 中的多余空白
    return QueryResult(
        question=question,
        sql=re.sub(r"\s+", " ", sql).strip(),
        dataframe=df,
        summary=summary,
        used_llm=used_llm,
    )
