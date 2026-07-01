from __future__ import annotations

import pandas as pd
import plotly.express as px


def build_chart(df: pd.DataFrame):
    """
    根据查询结果自动生成合适的可视化图表

    图表选择策略：
    1. 数据量较少（<=8行）且分类唯一值较少时，生成柱状图
    2. X轴字段包含日期/月份/天数等时间概念时，生成折线图
    3. 默认生成柱状图，最多显示前20条数据

    Args:
        df: 查询结果的 DataFrame

    Returns:
        Plotly 图表对象，或 None（数据不适合可视化时）
    """
    # 数据为空或列数不足2时，无法生成图表
    if df.empty or len(df.columns) < 2:
        return None

    # 获取数值型列（用于Y轴）
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if not numeric_cols:
        return None

    # 选择X轴和Y轴：X轴优先选择非数值列，Y轴选择第一个数值列
    x_col = next((col for col in df.columns if col not in numeric_cols), df.columns[0])
    y_col = numeric_cols[0]

    # 数据量较少时，生成带数值标签的柱状图
    if len(df) <= 8 and df[x_col].nunique() <= 8:
        return px.bar(df, x=x_col, y=y_col, text_auto=True)

    # 时间序列数据，生成带标记点的折线图
    if "date" in x_col.lower() or "month" in x_col.lower() or "day" in x_col.lower():
        return px.line(df, x=x_col, y=y_col, markers=True)

    # 默认情况：生成柱状图，最多显示前20条数据
    return px.bar(df.head(20), x=x_col, y=y_col, text_auto=True)
