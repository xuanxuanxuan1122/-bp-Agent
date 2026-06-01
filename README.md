# bp-Agent

行业分析专家 Agent 后端项目，基于 FastAPI、LangGraph 和 DeepSeek V4 Pro 构建。

## 功能

- 对话式行业/赛道/创业方向初步判断
- 问题边界识别，非行业分析问题不会进入专家分析流程
- LangGraph 分步编排：意图边界、问题理解、轻量机会/风险分析、答案生成、QA 守卫
- 临时会话测试页面
- BP 上传、解析和分析相关后端能力保留

## 本地运行

1. 创建 `.env`：

```bash
copy .env.example .env
```

2. 填写 DeepSeek 密钥：

```env
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_MODEL=deepseek-v4-pro
```

3. 安装依赖：

```bash
pip install -r requirements.txt
```

4. 启动服务：

```bash
python run_server.py
```

默认页面：

```text
http://127.0.0.1:8030
```

## 测试

```bash
pytest tests -q
```

## 安全说明

- `.env`、本地数据库、运行日志和上传文件不会提交到 Git。
- 当前鉴权仍是开发模式的 `X-User-Id`，生产环境需要替换为正式登录/JWT/SSO。
