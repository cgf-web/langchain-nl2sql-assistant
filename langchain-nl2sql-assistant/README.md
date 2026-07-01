# LangChain 企业经营数据 AI 分析助手

一个 AI 应用项目：用户输入中文业务问题，系统使用 LangChain 生成 SQL，经过安全校验后查询 SQLite 数据库，并返回表格、图表和中文分析结论。

## 项目亮点

- 使用 LangChain 串联 Prompt、LLM、SQLDatabase 和结果解析。
- 支持 DeepSeek / OpenAI API，也支持无 Key 的离线演示模式。
- 对模型生成的 SQL 做只读安全校验，只允许执行单条 SELECT / WITH 查询。
- 内置模拟经营数据，包括客户、商品、订单三张表。
- 使用 Streamlit 搭建可演示页面，适合录屏、截图和面试展示。

## 技术栈

- Python
- LangChain
- DeepSeek API / OpenAI API
- SQLite
- Pandas
- Plotly
- Streamlit
- SQLAlchemy

## 项目结构

```text
langchain-nl2sql-assistant/
├── app.py                    # Streamlit 页面
├── data/
│   └── business.db           # 运行 init_db.py 后生成
├── scripts/
│   └── init_db.py            # 初始化模拟业务数据
├── src/
│   ├── assistant.py          # LangChain 主流程
│   ├── charting.py           # 自动图表生成
│   ├── config.py             # 项目配置
│   ├── sample_questions.py   # 示例问题
│   └── sql_guard.py          # SQL 安全校验
├── tests/
│   └── test_sql_guard.py
├── .env.example
├── requirements.txt
└── README.md
```

## 快速运行

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 初始化数据库

```bash
python scripts/init_db.py
```

### 3. 可选：配置大模型 API Key

复制 `.env.example` 为 `.env`，填入 DeepSeek 或 OpenAI 的 Key。

```bash
cp .env.example .env
```

如果不配置 Key，项目会自动使用离线演示规则，也能正常展示页面、SQL、表格和图表。若电脑里已有全局 API Key，但只想看离线演示，可以在 `.env` 中设置 `FORCE_OFFLINE=1`。

### 4. 启动页面

```bash
streamlit run app.py
```

浏览器打开：

```text
http://localhost:8501
```

## 可以提问的问题

- 统计每个月的销售额，并按月份升序展示
- 哪个商品品类的销售额最高？
- 近 30 天各渠道订单数量是多少？
- 查询复购用户数量最多的前 5 个城市
- 计算每个销售员的成交金额和订单数
- 找出退款金额最高的 5 个订单

## 核心实现思路

1. 通过 LangChain 的 `SQLDatabase` 读取数据库表结构。
2. 将用户问题、数据库结构和约束提示传入 LLM。
3. 使用 LangChain 生成 SQL 查询语句。
4. 通过 `sqlparse` 校验 SQL，只允许执行只读查询。
5. 使用 Pandas 执行并处理查询结果。
6. 使用 LLM 生成中文分析结论。
7. 使用 Plotly 根据结果自动生成图表。



**企业经营数据 AI 分析助手**  
技术栈：Python、LangChain、DeepSeek API、SQLite、Pandas、Plotly、Streamlit、SQLAlchemy

基于 LangChain 开发自然语言转 SQL 的业务数据分析助手，支持用户通过中文问题查询订单、客户、商品等经营数据；系统自动生成 SQL、进行只读安全校验、执行数据库查询，并返回表格、图表和中文分析结论。项目内置模拟业务数据和离线演示模式，同时支持接入 DeepSeek / OpenAI API，方便本地演示与简历展示。

**项目工作：**

1. 使用 LangChain 构建 NL2SQL 流程，结合数据库 Schema 和 Prompt 约束生成 SQLite 查询语句。
2. 设计 SQL 安全校验模块，限制模型只能执行单条 SELECT / WITH 查询，拦截 DELETE、UPDATE、DROP 等风险语句。
3. 使用 Pandas 处理查询结果，并通过 Plotly 自动生成柱状图、折线图等可视化结果。
4. 使用 Streamlit 搭建交互式页面，支持自然语言提问、SQL 展示、结果表格和分析结论展示。
5. 增加离线演示模式，在无 API Key 环境下仍可完成项目演示，提升作品可展示性。



这个项目主要解决非技术人员不会写 SQL、但需要快速查询业务数据的问题。用户输入中文问题后，我用 LangChain 把数据库表结构和问题一起传给大模型，让模型生成 SQL。后端不会直接执行模型输出，而是先做 SQL 安全校验，只允许只读查询。查询结果会用 Pandas 处理，再用 Plotly 展示图表，并生成一段业务分析结论。
