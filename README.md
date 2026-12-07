# 归幅 · 照相馆底片与纸本相册归辑

怀路照相馆资料室有一批原纸本相册和保留卷序的散装底片。两名编目人员曾靠联系印样在纸页旁贴便签。候选相册容易跨捐赠批，近似底片可能把物理页序颠倒，已有人签认的空袋也会被第二个修订占用。服务将数字测量、档案捐赠批、空袋位和纸本复证串联，交由馆员确认最终索引。

| 角色 | 操作 |
|---|---|
| `admin` | 展开入藏批、底片袋、相册和纸页袋位，归档已知联系印样，独立签章 |
| `operator` | 记录底片扫描摘要，发起候选比较，提出或撤回归辑勘误 |
| `viewer` | 阅读物理袋位、候选证据和归辑凭据 |

## 快速启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl http://127.0.0.1:18439/health
docker compose exec -T backend python -m scripts.seed_demo
docker compose down -v --remove-orphans
```

网关、FastAPI 和 PostgreSQL 为 18439、19439、17939，API 契约在 `/openapi.json`。服务使用 Python 3.11、FastAPI、scikit-learn、PostgreSQL、Redis 与 Nginx。业务留存及工作队列使用 PostgreSQL，Redis 提供 worker 心跳。也可在本地进入 `backend` 安装 `requirements.txt`，设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID`，运行 `uvicorn main:app` 和 `python -m core.queue_worker`。示例环境默认启用 `SEED_DEMO`，用户名 admin、operator、viewer，密码分别是 admin-wangxu-demo、operator-wangxu-demo、viewer-wangxu-demo。可用 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD` 覆盖新建演示账户密码。许可证见 LICENSE。

## 工作剧本

1. 08:45 打开收藏批 `ACC-HUAI` 和底片袋 `FILM-14A`，确认该批许可重新归页。
2. 08:55 查两册共 18 张已著录的联系印样，并核验第 8 帧的扫描记录 `SCAN-STREET-008`。
3. 09:20 生成候选清单，得到最接近的街景册 `VOL-STREET`。
4. 09:35 先提第 8 帧入第 5 页袋 2，由独立馆员按纸本凭签 `FOLIO-058` 归页。
5. 09:50 发现第 9 帧计划误放到袋 1，签章被页序拦截。编目人员撤回该单，再提袋 3。
6. 10:20 馆员签章后，页图可见两张底片的帧号与袋位。另一个卷若欲使用已占的袋 2，受占用约束阻止。
7. 11:30 临借批 `ACC-LOAN` 仍可研究候选，但任何归页动作均被馆藏许可挡住。

## 模型与证据

每张扫描用灰阶中心、灰度展宽、视平位置、片框响应四个 0–100 数值描述。按同捐赠批对已著录证据做标准化，使用全 SVD 拟合两条主成分。将未知帧投影到两条轴，以欧氏距离找每册最近联系印样。归辑候选同时要求投影距离不大于 1.8，重建残差不大于 0.9。每批至少两个相册和八张已著录联系印样，且各册至少三张、各列至少有两条独立变化轴。训练行按印样编号排序并保存 SHA-256。数值为合成演示量测。

`backend/domain` 划分入藏、底片、联系样本、降维和勘误印章，`backend/migrations` 定义纸本序号与占位等持久约束。勘误状态在迁移 030 和 `filing.py` 定义，角色在基础迁移和路由里定义。

## 目录结构

```text
├── backend/                   FastAPI 应用、业务处理和后台任务
│   ├── main.py                应用入口，注册 API 路由并在启动时执行数据库迁移
│   ├── Dockerfile             构建 API 和 worker 共用的 Python 镜像
│   ├── requirements.txt       Python 依赖清单
│   ├── core/                  运行配置、权限、数据库、审计与任务队列
│   │   ├── config.py          读取数据库、Redis 和应用运行配置
│   │   ├── auth_routes.py     登录和身份查询接口
│   │   ├── jobs.py            后台任务入队与状态查询
│   │   └── queue_worker.py    从 PostgreSQL 取任务，执行后记录结果并更新 Redis 心跳
│   ├── domain/                底片归辑、联系印样复证、相册袋位占用与索引
│   │   ├── routes.py          业务 API 的路由入口
│   │   ├── negatives.py       登记散装底片与实物卷序
│   │   ├── projection.py      计算底片特征投影与相似度
│   │   ├── contact_proofs.py  保存纸本联系印样的复证记录
│   │   ├── filing.py          确认相册袋位和最终归辑记录
│   │   ├── tasks.py           为 worker 注册本项目的异步任务
│   │   └── seed.py            准备业务演示数据
│   ├── migrations/            按编号执行的 PostgreSQL 迁移，覆盖相册馆藏、联系印样和袋位占用
│   │   └── 001_core.sql       创建账号、审计事件和任务队列表
│   └── scripts/               演示环境初始化命令
│       └── seed_demo.py       初始化演示账号并导入业务样例
├── gateway/                   Nginx 网关配置
│   └── default.conf           转发 HTTP 请求到 API，并限制登录频率
├── .env.example               本地启动所需的环境变量示例
└── docker-compose.yml         编排网关、API、worker、PostgreSQL 与 Redis
```
