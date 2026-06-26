# OpenAPI Proxy Tool

FastAPI 实现的 OpenAI 兼容代理，支持：
- `/v1/*` 接口透传到上游 OpenAI 兼容服务
- 实时记录 token 消耗（usage）
- 估算上下文长度（字符数与 token 估算）
- `/dashboard` 页面查看统计和最近请求

## 1) 本地安装依赖

```bash
pip install -r requirements.txt
```

## 2) 本地配置环境变量

```bash
copy .env.example .env
```

编辑 `.env`：
- `DATABASE_URL`：PostgreSQL 连接串
- `UPSTREAM_BASE_URL`：上游地址，默认 `https://api.openai.com`
- `UPSTREAM_API_KEY`：上游 Key（可选；配置后会覆盖请求头中的 Authorization）

## 3) 本地启动

```bash
uvicorn app.main:app --reload --port 8000
```

## 4) 生产环境一键部署（Docker Compose）

确保机器已安装 Docker 与 Docker Compose，然后在项目根目录执行：

```bash
docker compose up -d --build
```

服务说明：
- 应用：`http://localhost:8000`
- 看板：`http://localhost:8000/dashboard`
- 内置 PostgreSQL（持久化卷：`postgres_data`）

可选环境变量（可在 shell 中导出后再执行 compose）：
- `UPSTREAM_BASE_URL`
- `UPSTREAM_API_KEY`
- `UPSTREAM_TIMEOUT_SECONDS`

停止服务：

```bash
docker compose down
```

## 5) GitHub Actions 流水线打包

已提供工作流：`.github/workflows/docker-image.yml`

触发规则：
- `pull_request`：只构建镜像（校验 Dockerfile）
- `push` 到 `main/master` 或 `v*` tag：构建并推送到 GHCR

推送镜像地址格式：
- `ghcr.io/<owner>/<repo>:<tag>`

## 使用方式

- 把客户端的 base_url 指向：`http://localhost:8000`
- 正常调用如：`POST /v1/chat/completions`
- 看板地址：`http://localhost:8000/dashboard`

## 说明

- `usage.prompt_tokens / completion_tokens / total_tokens` 从上游响应解析。
- 上下文 token 为本地估算值（按约 4 字符 ≈ 1 token）。
