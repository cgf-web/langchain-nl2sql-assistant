import re

import sqlparse


# SQL 安全校验：禁止的 DDL/DML 关键字集合
# 这些操作可能会修改或破坏数据库，因此在 NL2SQL 场景中严格禁止
FORBIDDEN_KEYWORDS = {
    "alter",      # 修改表结构
    "attach",     # 附加数据库
    "create",     # 创建表/数据库
    "delete",     # 删除数据
    "detach",     # 分离数据库
    "drop",       # 删除表/数据库
    "insert",     # 插入数据
    "merge",      # 合并数据
    "pragma",     # 修改数据库设置
    "replace",    # 替换数据
    "truncate",   # 清空表
    "update",     # 更新数据
    "vacuum",     # 整理数据库空间
}


def extract_sql(text: str) -> str:
    """
    从模型响应中提取 SQL 语句，处理可能包含的 Markdown 格式

    Args:
        text: 模型返回的文本，可能包含 Markdown 代码块或 "SQL:" 前缀

    Returns:
        提取并清理后的纯 SQL 语句
    """
    # 尝试从 Markdown 代码块中提取 SQL（匹配 ```sql ... ``` 或 ``` ... ```）
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        text = match.group(1)

    # 移除首尾空白
    text = text.strip()
    # 移除可能的 "SQL:" 前缀
    text = re.sub(r"^\s*SQL\s*:\s*", "", text, flags=re.IGNORECASE)
    # 移除末尾可能存在的分号
    return text.strip().rstrip(";")


def validate_readonly_sql(sql: str) -> str:
    """
    验证 SQL 语句是否为只读查询，防止恶意或危险操作

    校验规则：
    1. 只允许执行一条 SQL 语句
    2. 必须以 SELECT 或 WITH 开头（WITH 常用于复杂查询的 CTE）
    3. 不允许包含任何禁止的 DDL/DML 关键字

    Args:
        sql: 待验证的 SQL 语句

    Returns:
        验证通过后的 SQL 语句

    Raises:
        ValueError: SQL 不符合安全规则时抛出
    """
    # 先提取纯 SQL（去除 Markdown 格式）
    cleaned = extract_sql(sql)

    # 使用 sqlparse 解析 SQL，验证语句数量
    parsed = [statement for statement in sqlparse.parse(cleaned) if statement.tokens]
    if len(parsed) != 1:
        raise ValueError("只允许执行一条 SQL 查询语句。")

    # 验证语句类型，必须是 SELECT 或 WITH 开头
    statement = parsed[0]
    first_token = statement.token_first(skip_cm=True)  # 跳过注释
    first_value = first_token.value.lower() if first_token else ""
    if first_value not in {"select", "with"}:
        raise ValueError("只允许执行 SELECT 或 WITH 开头的只读查询。")

    # 检查是否包含禁止的关键字
    lowered = cleaned.lower()
    for keyword in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{keyword}\b", lowered):
            raise ValueError(f"SQL 中包含禁止关键字：{keyword}")

    return cleaned
