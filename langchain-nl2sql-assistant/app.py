from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.assistant import answer_question
from src.charting import build_chart
from src.config import DB_PATH
from src.sample_questions import SAMPLE_QUESTIONS


st.set_page_config(
    page_title="LangChain 数据分析助手",
    page_icon="AI",
    layout="wide",
)

st.title("LangChain 企业经营数据 AI 分析助手")
st.caption("自然语言提问 -> LangChain 生成 SQL -> 安全校验 -> 查询 SQLite -> 表格 / 图表 / 结论")

with st.sidebar:
    st.header("示例问题")
    selected = st.radio("选择一个问题快速体验", SAMPLE_QUESTIONS, label_visibility="collapsed")
    st.divider()
    st.write("数据库状态")
    if DB_PATH.exists():
        st.success(f"已加载：{DB_PATH.name}")
    else:
        st.error("未找到 business.db，请先运行 scripts/init_db.py")
    st.info("没有 API Key 时会自动启用离线演示规则；配置 DeepSeek/OpenAI Key 后会使用真实 LLM。")

question = st.text_area(
    "请输入你的业务问题",
    value=selected,
    height=90,
    placeholder="例如：统计每个月的销售额，并按月份升序展示",
)

run = st.button("生成分析", type="primary", use_container_width=True)

if run and question.strip():
    try:
        with st.spinner("正在生成 SQL 并查询数据..."):
            result = answer_question(question.strip())

        mode = "真实 LLM 模式" if result.used_llm else "离线演示模式"
        st.success(f"分析完成：{mode}")

        st.subheader("分析结论")
        st.write(result.summary)

        st.subheader("生成的 SQL")
        st.code(result.sql, language="sql")

        chart = build_chart(result.dataframe)
        col1, col2 = st.columns([1.2, 1])
        with col1:
            st.subheader("查询结果")
            st.dataframe(result.dataframe, use_container_width=True)
        with col2:
            st.subheader("可视化")
            if chart is None:
                st.write("当前结果不适合自动生成图表。")
            else:
                st.plotly_chart(chart, use_container_width=True)

    except Exception as exc:
        st.error(str(exc))
