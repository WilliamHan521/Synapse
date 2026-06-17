# TalentMap Cloud Deployment（tmap-cloud）

> 将 TalentMap 全栈部署到一台腾讯云轻量应用服务器（东京，OpenCloudOS / RHEL 系）
> 通过 Docker Compose 编排 PostgreSQL（pgvector）+ FastAPI 后端 + Nginx（前端静态文件 + API 反向代理）

## 架构

```
┌─────────────────────────────────────┐
│        腾讯云轻量应用服务器           │
│  OpenCloudOS (RHEL 系)             │
│                                     │
│  ┌──────┐  ┌───────┐  ┌──────────┐ │
│  │Nginx │→ │前端   │  │ FastAPI  │ │
│  │:80   │  │静态   │  │ :8000    │ │
│  │      │  │文件   │  │          │ │
│  │/api/*├─→│       │←→│          │ │
│  └──────┘  └───────┘  └─────┬────┘ │
│                              │      │
│                    ┌─────────▼────┐ │
│                    │ PostgreSQL   │ │
│                    │ + pgvector   │ │
│                    └──────────────┘ │
└─────────────────────────────────────┘

Docker 外：
  opencode server（宿主机运行，:4096）
```

## 重要说明

| 文件 | 从哪里来 |
|------|---------|
| `backend/` 源码 | 本地 Mac scp 上传 |
| `frontend/` 静态文件 | 本地 Mac build 后 scp 上传 |
| `prompts/` 提示词 | 本地 Mac scp 上传 |
| `docker-compose.yml` | **服务器上直接创建** |
| `.env` | **服务器上直接创建** |
| `nginx/default.conf` | **服务器上直接创建** |

## 目录结构

```
/opt/talentmap/
├── docker-compose.yml    # 服务器上创建
├── .env                  # 服务器上创建
├── nginx/
│   └── default.conf      # 服务器上创建
├── backend/
│   ├── Dockerfile         # 已在本地上存在，scp 上传
│   ├── .dockerignore      # 已在本地上存在，scp 上传
│   ├── requirements.txt   # scp 上传
│   ├── main.py            # scp 上传
│   ├── config.py          # scp 上传
│   ├── db_init.py         # scp 上传
│   ├── api/               # scp 上传
│   ├── models/            # scp 上传
│   └── services/          # scp 上传
├── frontend/
│   └── (静态文件)          # 本地 build 后 scp 上传
├── prompts/               # 本地 Mac scp 上传（邮件/验证提示词）
└── backup/                # 定时任务自动创建
```

## 一、服务器初始化

```bash
# 安装 Docker
dnf install -y curl
curl -fsSL https://get.docker.com | bash
systemctl enable --now docker

# 验证
docker compose version

# 关闭 SELinux（Nginx 反向代理需要）
setenforce 0
sed -i 's/^SELINUX=enforcing$/SELINUX=permissive/' /etc/selinux/config

# 防火墙放行端口（如果 80 被公司网络拦截，可以改用 8080）
firewall-cmd --add-port={80,8080}/tcp --permanent
firewall-cmd --reload

# 建目录
mkdir -p /opt/talentmap/{nginx,frontend,backend,backup}

## 二、在服务器上创建配置文件

> 以下 3 个配置文件直接在服务器上通过 SSH 创建，**不需要从本地上传**。

```bash
# 在服务器上创建 nginx 配置
cat > /opt/talentmap/nginx/default.conf << 'EOF'
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        client_max_body_size 10m;
    }
}
EOF
```

```bash
# 在服务器上创建 .env（填你的真实密钥）
cat > /opt/talentmap/.env << 'CMDECO'
# --- 数据库（Docker 内）---
# 注意：DATABASE_URL 要直接用密码值，不要用 ${DB_PASSWORD} 变量引用
# Docker Compose 的 env_file 不会做 shell 变量展开
DB_PASSWORD=<设一个随机密码>
DATABASE_URL=postgresql+asyncpg://talentmap:<同一个密码>@db:5432/talentmap

# --- LLM（全部走宿主机上运行的 opencode server）---
LLM_PROVIDER=opencode
OPENCODE_URL=http://host.docker.internal:4096
OPENCODE_MODEL=opencode/deepseek-v4-flash-free

# --- 嵌入向量（DashScope / 阿里云通义千问）---
DASHSCOPE_API_KEY=<你的 DashScope API Key>
EMBEDDING_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4

# --- 外部 API ---
S2_API_KEY=<你的 Semantic Scholar API Key>
GITHUB_TOKEN=<你的 GitHub Token>

# --- 限流 ---
EXTERNAL_API_QPS=10
EXTERNAL_API_RETRY=3
CMDECO
```

```bash
# 在服务器上创建 docker-compose.yml（注意：使用 pgvector/pgvector:pg16，不是 postgres:15）
cat > /opt/talentmap/docker-compose.yml << 'CMDECO'
services:
  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: talentmap
      POSTGRES_USER: talentmap
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    restart: always
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U talentmap"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build: ./backend
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      db:
        condition: service_healthy
    env_file: .env
    restart: always
    volumes:
      - ./prompts:/app/prompts   # 提示词模板（邮件生成、GitHub 验证等）

  nginx:
    image: nginx:alpine
    ports:
      - "8080:80"    # 左=宿主机端口。公司网络拦截 80 时改用高位端口，如 8080
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf
      - ./frontend:/usr/share/nginx/html
    depends_on:
      - backend
    restart: always

volumes:
  pgdata:
CMDECO
```

> ⚠️ db 镜像必须用 `pgvector/pgvector:pg16`，项目依赖 pgvector 扩展做语义搜索。用普通 `postgres` 镜像会导致向量嵌入功能崩溃。
> ⚠️ `extra_hosts` 是**必需的**。OpenCloudOS（Linux）的 Docker 默认不支持 `host.docker.internal`，不加这一项 backend 容器无法连接宿主机上运行的 opencode server。

## 三、前端构建（在本地 Mac 执行）

> `NEXT_PUBLIC_API_URL` 是前端 build 时的环境变量，**不是在服务器上配的**，而是在本地构建前端时设置。
>
> ⚠️ `NEXT_PUBLIC_API_URL` **不要加 `/api` 后缀**。前端代码 `api.ts` 会自动拼接 `/api/...`，加了会变成 `/api/api/search` 导致 404。

```bash
cd talentmap/frontend

# 设置 API 地址为服务器地址（build 时注入，不加 /api 后缀！）
echo "NEXT_PUBLIC_API_URL=http://43.167.212.39" > .env.production

# 构建静态文件
npm run build
# 产物在 out/ 目录
```

## 四、上传到服务器

在本地 Mac 执行：

```bash
# 上传前端
scp -r frontend/out/* root@43.167.212.39:/opt/talentmap/frontend/

# 上传后端（只传源码，排除 venv / __pycache__ 等）
# .dockerignore 会阻止 Docker build 时把 venv 等带进镜像
scp -r backend/api backend/models backend/services \
  backend/main.py backend/config.py backend/db_init.py \
  backend/requirements.txt backend/Dockerfile backend/.dockerignore \
  root@43.167.212.39:/opt/talentmap/backend/

# 上传提示词模板（邮件生成、GitHub 验证等）
scp -r prompts root@43.167.212.39:/opt/talentmap/
```

> 不需要上传 `docker-compose.yml`、`.env`、`nginx/default.conf`，这些已在第二步直接在服务器上创建。

### 后续更新

```bash
# 前端更新
npm run build
scp -r frontend/out/* root@43.167.212.39:/opt/talentmap/frontend/

# 后端更新
scp -r backend/api backend/services backend/models backend/main.py backend/config.py \
  root@43.167.212.39:/opt/talentmap/backend/
ssh root@43.167.212.39 "cd /opt/talentmap && docker compose build backend && docker compose up -d backend"
```

## 五、启动

```bash
ssh root@43.167.212.39

cd /opt/talentmap
docker compose up -d

# 查看日志
docker compose logs -f
```

访问 `http://43.167.212.39` 即可使用。

## 六、数据库迁移

### 首次迁移本地数据

以下命令在**本地 Mac（开发机）**上执行。

> 前置条件：本地需要安装 PostgreSQL 客户端工具。
> ```bash
> # 加 --force-bottle 避免从源码编译（某些 Mac 配置下编译需要 1 小时+）
> brew install libpq --force-bottle
> brew link --force libpq
> ```

```bash
# 1. 先在本地创建临时目录
mkdir -p ~/tmp/talentmap-db

# 2. 导出数据库到该目录（确认本地 PostgreSQL 在运行）
cd ~/tmp/talentmap-db
pg_dump -h localhost -U talentmap -d talentmap > tmap_dump.sql

# 3. 上传到服务器
scp tmap_dump.sql root@43.167.212.39:/tmp/

# 4. SSH 到服务器导入
ssh root@43.167.212.39 "docker exec -i talentmap-db-1 psql -U talentmap talentmap < /tmp/tmap_dump.sql"

# 5. 清理本地临时文件（可选）
rm -rf ~/tmp/talentmap-db
```

### 日常备份

```bash
# 服务器上定期执行（crontab）
docker exec talentmap-db-1 pg_dump -U talentmap talentmap > /opt/talentmap/backup/$(date +%Y%m%d_%H%M%S).sql
```

### 从备份恢复

```bash
# 找到要恢复的备份文件
ls /opt/talentmap/backup/

# 恢复
cat /opt/talentmap/backup/20260611_120000.sql | docker exec -i talentmap-db-1 psql -U talentmap talentmap
```

## 七、管理命令

```bash
# 重启所有服务
docker compose restart

# 查看各服务状态
docker compose ps

# 查看日志
docker compose logs -f backend
docker compose logs -f nginx
docker compose logs -f db

# 停止
docker compose down

# 更新后端代码后重建镜像并重启
docker compose build backend && docker compose up -d backend
```

## 八、生产环境建议

- 数据备份：配置定时任务 `crontab -e`，每天凌晨备份数据库
- 监控：docker compose 自带 restart policy，挂掉会自动重启
- 升级：前端后端的更新流程参考第四节"后续更新"
- 域名：有些浏览器/网络对 IP 地址访问敏感，建议使用免费域名替代裸 IP（见常见问题）

## 九、常见问题

### 端口被占用

```bash
# 启动 Nginx 时提示 address already in use
# 原因：宿主机或其他容器占了 80 端口
# 解决：停掉冲突的服务
systemctl stop nginx               # 停宿主机 Nginx
# 或 docker stop <冲突容器名>       # 停冲突容器
cd /opt/talentmap && docker compose up -d
```

### Nginx 无法解析 backend 主机名

```bash
# 报错：host not found in upstream "backend"
# 原因：Nginx 容器未正确接入 Docker 网络
# 解决：重建网络
cd /opt/talentmap && docker compose down && docker compose up -d
```

### Docker 容器内 DNS 解析失败

```bash
# pip install 时报 Temporary failure in name resolution
# 原因：容器内无法解析 pypi.org
# 解决：配置 Docker 全局 DNS
cat > /etc/docker/daemon.json << 'EOF'
{
  "dns": ["8.8.8.8", "223.5.5.5"]
}
EOF
systemctl restart docker
cd /opt/talentmap && docker compose build --no-cache backend && docker compose up -d
```

### docker-compose.yml YAML 解析报错

```bash
# 报错：mapping key "volumes" already defined
# 原因：文件内容被重复写入两次（用 >> 追加或多次执行了 cat >）
# 解决：用单箭头 > 覆盖重写，不要用 >> 追加
cat > /opt/talentmap/docker-compose.yml << 'CMDECO'
# ...（粘贴正确内容）
CMDECO
```

### 重启后宿主机 Nginx 又回来了

```bash
# 原因：systemctl stop nginx 只是临时停止，重启后 systemd 可能重新启动
# 解决：彻底禁用
systemctl disable --now nginx
```

### GitHub API 调用报 UnicodeEncodeError

```bash
# 报错：UnicodeEncodeError: 'ascii' codec can't encode characters
# 原因：.env 中 GITHUB_TOKEN 混入非 ASCII 字符（粘贴时带入了智能引号等）
# 解决：重新生成 token，确保纯文本粘贴，用 xxd 验证
grep GITHUB_TOKEN /opt/talentmap/.env | xxd
# 正常输出应全是 0-9a-f，没有 e2 80 9c 等字节
```

### .env 中 DATABASE_URL 不要用变量引用

```bash
# 错误写法（Docker Compose env_file 不会展开变量）：
# DATABASE_URL=postgresql+asyncpg://talentmap:${DB_PASSWORD}@db:5432/talentmap  ❌

# 正确写法：直接用密码值
# DATABASE_URL=postgresql+asyncpg://talentmap:MyP@ss123@db:5432/talentmap  ✅
```

### docker compose restart 后环境变量不生效

```bash
# 报错：修改 .env 后重启容器，错误依然存在
# 原因：docker compose restart 不会重新加载 .env
# 解决：用 --force-recreate 重建容器
docker compose up -d --force-recreate backend
```

### 改端口后浏览器报 502 或无法访问

```bash
# 报错：HTTP ERROR 502 或连接超时
# 原因一：服务器内防火墙未放行新端口
# 原因二：腾讯云控制台安全组未放行新端口（云服务器额外一层防火墙）

# 排查：确认端口在监听
ss -tlnp | grep 8080

# 修复：
# 1. 服务器内放行
firewall-cmd --add-port=8080/tcp --permanent
firewall-cmd --reload

# 2. 腾讯云控制台放行
# 轻量应用服务器 → 防火墙 → 添加规则 → TCP:8080 → 来源 0.0.0.0/0

# 3. 如果还不行：重建 Docker 网络
docker compose down && docker compose up -d
```

### 浏览器提示"请使用域名访问"或无法访问

```bash
# 原因：某些浏览器/公司网络代理/运营商对 IP 直连敏感
# 解决：使用免费域名服务替代裸 IP

# 方案一：nip.io（零配置，推荐应急）
# 访问地址改为：
#   http://43.167.212.39.nip.io

# 方案二：DuckDNS（稳定免费域名）
# 注册 https://duckdns.org，绑定 IP 后：
#   http://你的名称.duckdns.org

# 方案三：腾讯云控制台免费域名
# 轻量服务器套餐自带 xxx.v6.army 等域名
```
