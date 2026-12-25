# 6. 软件架构与质量属性（Architecture）

> **W12 更新 · 39047c2**　视图事务因 SQLite 锁冲突回滚后由 DatabaseBusy 返回 503。页面不再查询数据库，API 响应采用 JSON。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W6，Pressman Ch. 9、Sommerville Ch. 4–6

## 6.1 选择的架构风格

系统采用分层的模块化单体（layered modular monolith）。所有 Web 路由、应用服务、领域策略、ORM、SQLite 与定时同步均在同一应用部署单元内运行。浏览器通过 HTTP 请求服务；展示层提供 HTML、CSS、JavaScript，Django 进行路由、会话、权限、表单和模板管理，应用服务负责事务及业务规则，领域策略只负责许可判断。查询模型可直接通过 ORM 获得聚合数据，同时复用应用服务中的库存快照。

```mermaid
flowchart TB
    subgraph client[浏览器 / 客户端]
        Web[原生 HTML CSS JavaScript]
        ApiClient[公开余量 API 调用方]
    end
    subgraph monolith[本机 Waitress WSGI · Django 模块化单体]
        MW[Django URL / Auth / CSRF / PrivateResponses]
        V[desk.views / desk.staff]
        F[desk.forms]
        Q[desk.queries]
        S[desk.services 原子事务]
        P[desk.policy LicensePolicy]
        M[desk.models / Django ORM]
        T[run.tick 定时同步线程]
        Static[WhiteNoise 静态资源]
    end
    subgraph storage[本机数据目录 .var]
        DB[(SQLite desk.sqlite3 / WAL)]
        Key[secret.key]
    end
    Web --> MW
    ApiClient --> MW
    MW --> V
    MW --> Static
    MW --> Key
    V --> F
    V --> S
    V --> Q
    Q --> S
    Q --> M
    S --> P
    S --> M
    F --> M
    T --> S
    M --> DB
```

关联 [数据与状态模型](requirements-model.md) 及 [详细设计](design.md)。图中 `run.tick` 每 5 秒计划调用 `sweep`，HTTP 处理同样可触发同步。`LicensePolicy` 不访问数据库或 HTTP 运行时，便于单元验证。

## 6.2 组件与连接关系

| 层或组件 | 实际文件 | 接口与职责 |
| --- | --- | --- |
| 用户界面 | `templates/`、`static/ui/desk.css`、`desk.js` | Django 模板、表单、动态详情、搜索与状态刷新、阅读计时 |
| Presentation/HTTP | `desk/urls.py`、`views.py`、`staff.py` | GET 读、POST 变更、会话与角色权限、JSON/CSV/HTML |
| Trust boundary | `forms.py`、`middleware.py`、Django CSRF/Auth | 输入清洗、身份和角色、禁止缓存、CSP、演示守卫 |
| Application services | `services.py` | 席位、候补、授权配置、到期同步、通知与库存事务 |
| Domain policy | `policy.py` | 纯规则、状态、余量、准入及期限 |
| Persistence + query | `models.py`、`queries.py`、migrations | 实体、关系、约束、统计、搜索及 API 投影 |
| Runtime | `run.py`、`start.py`、`licensedesk/settings.py` | 虚拟环境、依赖、Django、Waitress、数据库 WAL、后台检查 |

分层边界允许目录/报告等读模型通过 ORM 聚合，也允许 Form 执行模型校验；关键业务变更统一进入服务事务。Django 提供通用框架而未引入额外 repository 框架，简化部署和维护。

## 6.3 关键运行切片与架构时序

以搜索并取得席位为例。公开搜索访问 `views.home` → `services.inventory` → `queries.search` → 模板。用户认证后 POST `/resources/<id>/acquire/` → `views.action` → `services.acquire`。服务在 IMMEDIATE 事务内加载资源、同步到期、通过 `LicensePolicy.grant_until` 决定是否授予，并写 Seat。成功返回 302 到 `/read/<seat_id>/`；`reader` 再调用 `live_seat` 以当前数据库快照验证所有权和时间，才返回正文。失败用业务消息反馈，禁止生成新 Seat。

并发写的事务顺序（A/B 争抢最后一席）如下。

```mermaid
sequenceDiagram
    participant A as Session A
    participant B as Session B
    participant S as 应用服务
    participant DB as SQLite IMMEDIATE
    A->>S: acquire
    S->>DB: A BEGIN IMMEDIATE
    B->>S: acquire
    S->>DB: B 请求事务（等待）
    DB-->>S: A 可写，active=0
    S->>DB: A 插入 Seat 并 COMMIT
    DB-->>S: B 获锁，重新读取 active=1
    S-->>A: 申请成功
    S->>DB: B 规则拒绝、ROLLBACK
    S-->>B: 席位已满
```

独立连接及真实 HTTP 测试均验证此切片，详见 [test-design.md](test-design.md)。

## 6.4 部署视图及运行配置

```mermaid
flowchart LR
    subgraph laptop[同一台演示计算机]
        A[普通浏览器会话 A]
        B[隐私浏览器会话 B]
        C[馆员会话]
        Service[127.0.0.1:8735 Waitress 6 线程]
        Tick[后台检查线程]
        Local[(.var 数据库 / 密钥)]
        A --> Service
        B --> Service
        C --> Service
        Tick --> Local
        Service --> Local
    end
    Git[GitHub 源码] -.下载或 clone.-> laptop
```

所有会话访问同一端口和数据目录才能争抢同一席位。不同电脑的 SQLite 实例相互独立。首次启动需安装依赖，`start.py` 使用项目本地 `.venv`，`run.py` 开启 WAL、迁移并仅在空库导入 12 项资源，默认本机演示登录。WhiteNoise 服务本地静态文件；环境可通过 `LICENSEDESK_DATA`、`LICENSEDESK_SECRET` 等设置改变数据位置/密钥。常驻进程使用回环地址，`DEBUG=False`。

## 6.5 技术和部署决策

| ADR | 选择 | 依据 / 权衡 |
| --- | --- | --- |
| ADR-01 | Python/Django 同源 Web | 课程规定 Python≥3.11；ORM、认证、CSRF、表单、模板一体化，减少框架拼装；客户端与服务端同源 |
| ADR-02 | SQLite + IMMEDIATE + WAL | 单机少量并发、安装简单、具备 ACID 与约束；写事务串行并受 8 秒 busy timeout，瓶颈可度量 |
| ADR-03 | Waitress + WhiteNoise | 本机 WSGI 运行、6 工作线程和本地静态资源，避免独立服务器与 JS 打包链 |
| ADR-04 | 独立 `LicensePolicy` + 服务事务 | 策略可直接单测，跨记录不变量由服务和事务组合保证，所有变更入口统一 |
| ADR-05 | 加载资源汇总后内存搜索 | 小型目录简单易读；1,000 行场景 p95 91.1 ms，目录规模明显扩大后须评估数据库分页与索引 |
| ADR-06 | 定时同步 + 请求时重新检查 | 空闲后台周期处理到期与通知，权限决策不完全依赖后台；重启也能追赶过期时间 |

## 6.6 质量属性场景（Quality Attribute Scenarios）

| QA | 刺激来源 / 刺激 | 环境和制品 | 期望响应 / 度量 | 实际证据 |
| --- | --- | --- | --- | --- |
| QA-1 可靠/完整性 | 5 读者同时请求最后 1 席 | 同一 SQLite、多数据库连接；`acquire` | 恰好 1 成功，4 次 `full`；在用+预留不超过容量 | `test_only_one_winner_across_independent_connections` 通过 |
| QA-2 安全 | 已登录普通读者请求馆员编辑/报表或他人的 Seat | Web 视图与服务 | 403/404，不返回他人正文，不发生越权写入 | `test_reader_cannot_change_privileged_state`、`test_seat_expiry_invalidates_reading_and_refuses_stale_post` 通过 |
| QA-3 性能 | 访客搜索与余量查询 | 1,000 条合成记录、本机 HTTP、40 次样本 | 搜索 p95 ≤500ms，API ≤200ms | 搜索 91.1ms / API 33.5ms，通过参考场景 |
| QA-4 可修改性 | 业务规则调整（例如预留窗口） | `settings.OFFER_MINUTES`、策略函数及服务 | 一个配置或策略位置调整，相关测试更新；重复逻辑无扩散 | 配置和策略集中，变化需复测 `_promote` 与截止规则 |
| QA-5 可恢复性 | 服务进程终止后重启 | 同 `.var`、已登录会话与候补 | 启动后可查询原记录，释放→预留→领取继续正常，过期被复核 | 真实 `test_server` 重启测试通过 |
| QA-6 可用性 | 许可或单次席位到期 | 请求到达服务器，后台检查 | 到期后新授权/读请求被拒；5 秒计划检查间隔 | 时间边界测试通过；后台调度与浏览器视觉延迟待人工记录 |

## 6.7 单体、微服务与云部署的权衡

课程产品约为三人团队、单校演示、单一事务边界。席位、预留和通知高度关联，跨服务拆分会增加网络故障、分布式一致性、消息补偿、日志追踪、鉴权和部署流水线成本。采用同进程模块化单体，允许在一个 SQLite 事务内完成关键状态变更，降低对最终一致性的处理开销，部署也只需要一台电脑和 Python 环境。

云服务可提供远程访问与集中数据、备份与可用性优势，但项目当前的本机演示模式、数据与登录安全假设没有覆盖公网。若规模扩大，需要优先把真实身份、HTTPS、会话安全、生产数据库、负载测试、日志审计和数据治理纳入需求，再评估是否将独立的报表/目录查询拆分。跨服务授权仍须维持容量一致性。现阶段一体化部署与课程约束更匹配。

## 6.8 约束与可演进性

- SQLite 单写者和全量目录加载是明确的扩展边界；并发很高时 HTTP 可能锁超时，优先复核服务异常处理。
- 在用正文发送给浏览器，客户端倒计时和缓存控制无法等同于真正的 DRM。
- 通知与业务状态同库事务，工作流可靠且易测试；如引入外部通知，应采用事件记录和重试，避免失败产生半写记录。
- 设计保留可替换的领域策略和查询边界，后续可对存储、页面与通知机制局部演进。

**依据** Pressman, 7th ed., Ch. 9；Sommerville, 2019, Ch. 4–6；[课程对齐表](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/LectureProjectAlignment.md)。
