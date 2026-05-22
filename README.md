# 🤖 智能客服与私域导购系统

基于大语言模型（LLM）的智能客服和导购推荐MVP系统。通过意图识别自动路由到客服Agent或导购Agent，实现售前咨询、售后问题、产品推荐、促销引导等场景的自动化处理，同时提供美观的Web聊天界面。

## ✨ 功能特性

- **🎯 智能意图路由**：基于LLM+关键词双重检测，自动识别用户意图（客服咨询/导购推荐/闲聊/投诉），路由到对应Agent
- **🤖 客服Agent**：处理售前咨询、售后问题、投诉、订单查询，专业耐心的客服语气
- **🛍 导购Agent**：基于用户需求推荐产品，支持产品对比、需求追问、自然促单，像朋友推荐不像推销
- **💬 双模式对话**：REST API + WebSocket流式输出，支持逐步显示AI回复
- **📦 产品管理**：完整的CRUD API，支持分类筛选、关键词搜索、价格区间过滤
- **👤 用户管理**：用户信息、标签体系、偏好管理
- **🔗 多渠道接入**：预留微信/小程序Webhook接口，HMAC签名验证
- **🎨 聊天界面**：简洁现代的Web界面，产品卡片、快捷回复、响应式布局

## 🛠 技术栈

| 组件 | 技术 |
|------|------|
| 后端框架 | FastAPI |
| ORM | SQLAlchemy 2.0 |
| 数据库 | SQLite（可切换其他数据库） |
| LLM调用 | OpenAI兼容协议（支持MiMo Pro/DeepSeek/OpenAI等） |
| 前端 | 原生HTML/CSS/JS |
| 实时通信 | WebSocket |
| 配置管理 | pydantic-settings |

## 🚀 快速开始

### 1. 安装依赖

```bash
cd cs-agent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入你的LLM API配置：

```env
LLM_API_KEY=sk-your-actual-api-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-3.5-turbo
```

> 💡 支持任何OpenAI兼容API，如：
> - DeepSeek: `LLM_BASE_URL=https://api.deepseek.com/v1`
> - 本地模型: `LLM_BASE_URL=http://localhost:8000/v1`

### 3. 初始化数据库

```bash
python -m database.init_db
```

### 4. 启动应用

```bash
python main.py
```

访问 http://localhost:8000 即可打开聊天界面。

API文档：http://localhost:8000/docs

## 📁 项目结构

```
cs-agent/
├── main.py                  # FastAPI入口
├── config.py                # 配置管理
├── database/
│   ├── models.py            # ORM模型（5张表）
│   └── init_db.py           # 建表+种子数据
├── agents/
│   ├── router.py            # 意图识别+路由分发
│   ├── customer_service.py  # 客服Agent
│   └── shopping_guide.py    # 导购Agent
├── api/
│   ├── chat.py              # 聊天API（REST+WebSocket）
│   ├── products.py          # 产品CRUD API
│   ├── users.py             # 用户API
│   └── webhook.py           # 外部平台Webhook
├── services/
│   ├── llm_service.py       # LLM调用封装
│   ├── product_service.py   # 产品业务逻辑
│   ├── user_service.py      # 用户业务逻辑
│   └── conversation_service.py  # 对话历史管理
├── prompts/
│   ├── system_cs.txt        # 客服系统提示词
│   └── system_guide.txt     # 导购系统提示词
├── static/
│   ├── index.html           # 聊天界面
│   ├── style.css            # 样式
│   └── app.js               # 前端逻辑
└── data/
    └── products.json        # 示例产品数据（12条）
```

## 📡 API文档摘要

### 聊天接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat` | 发送消息，返回AI回复 |
| WS | `/api/ws/chat/{conversation_id}` | WebSocket流式对话 |

**聊天请求体：**
```json
{
    "user_id": 1,
    "message": "推荐一款降噪耳机",
    "conversation_id": null,
    "channel": "webchat"
}
```

**聊天响应体：**
```json
{
    "reply": "嘿！想选耳机是吧～...",
    "intent": "导购推荐",
    "products": [...],
    "conversation_id": 1
}
```

### 产品接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/products` | 产品列表（分页、分类、搜索） |
| GET | `/api/products/categories` | 获取分类列表 |
| GET | `/api/products/{id}` | 产品详情 |
| POST | `/api/products` | 新增产品 |
| PUT | `/api/products/{id}` | 更新产品 |
| DELETE | `/api/products/{id}` | 删除产品 |

### 用户接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/users/{id}` | 用户信息 |
| POST | `/api/users` | 创建用户 |
| PUT | `/api/users/{id}` | 更新用户 |
| GET | `/api/users/{id}/conversations` | 用户对话历史 |

### Webhook接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/webhook/wechat` | 微信消息接入 |
| POST | `/api/webhook/miniapp` | 小程序消息接入 |

### 其他

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |

## ⚙️ 自定义配置

所有配置通过环境变量或 `.env` 文件设置：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| LLM_API_KEY | sk-placeholder | LLM API密钥 |
| LLM_BASE_URL | https://api.openai.com/v1 | LLM API地址 |
| LLM_MODEL | gpt-3.5-turbo | 模型名称 |
| LLM_TEMPERATURE | 0.7 | 温度参数 |
| LLM_MAX_TOKENS | 2048 | 最大输出token数 |
| LLM_TIMEOUT | 30 | 请求超时（秒） |
| DB_PATH | ./data/cs_agent.db | 数据库路径 |
| APP_HOST | 0.0.0.0 | 监听地址 |
| APP_PORT | 8000 | 监听端口 |
| WEBHOOK_SECRET | your-webhook-secret | Webhook签名密钥 |
| CONVERSATION_HISTORY_LIMIT | 20 | 对话历史保留条数 |
| INTENT_CONFIDENCE_THRESHOLD | 0.6 | 意图识别置信度阈值 |

## 🚢 部署建议

### Docker部署（推荐）

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m database.init_db
EXPOSE 8000
CMD ["python", "main.py"]
```

### 生产环境注意事项

1. **数据库**：切换为PostgreSQL/MySQL，修改 `main.py` 中的 engine 配置
2. **密钥管理**：使用环境变量或密钥管理服务，不要将 `.env` 提交到代码仓库
3. **CORS**：限制允许的源，不要使用 `*`
4. **反向代理**：使用Nginx做反向代理，配置HTTPS
5. **进程管理**：使用Gunicorn + Uvicorn workers
6. **日志**：配置日志收集和监控

### Gunicorn启动示例

```bash
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

## 🔮 后续迭代方向

1. **RAG知识库**：接入向量数据库，实现产品文档和FAQ的精准检索增强
2. **用户画像**：基于对话历史构建用户画像，实现个性化推荐
3. **多轮意图追踪**：对话级别的意图状态机，更精准的Agent切换
4. **人工客服接管**：Agent转人工的完整流程，包括排队、分配、会话转移
5. **微信/小程序完整接入**：对接微信开放平台API，实现消息收发和菜单管理
6. **订单系统对接**：连接真实订单系统，实现订单查询和售后处理
7. **A/B测试**：不同提示词策略的效果对比，优化转化率
8. **数据分析面板**：对话量、意图分布、推荐转化率等运营数据可视化
9. **多语言支持**：扩展到英文等语言场景
10. **Agent编排**：更复杂的Agent协作模式，如比价Agent、搭配Agent等

## 📄 License

MIT
