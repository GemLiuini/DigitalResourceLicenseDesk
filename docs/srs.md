# 3. 软件需求规格说明书（SRS）

> **W12 更新 · 39047c2**　FR-10 补充验收条件为重复停用不得重新启用，旧表单不可覆盖后续变更。新增 reader_revision 关系和 services.set_reader_active，回归见 [test_recovery.py](../tests/test_recovery.py)。数据库锁冲突时网页和 API 均提示重试并返回 503。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W3，Pressman Ch. 5、Sommerville Ch. 3

## 3.1 目的与术语

本规格以课程 M1–M10 为共同验收基线，采用 G5 领域语义。要求由 FR（Functional Requirement）和 NFR（Non-functional Requirement）唯一编号，用户故事及测试以这些编号建立追踪。规则提取自已有系统与课程任务，性能等量化目标作为本次文档基线。

| 术语 | 定义 |
| --- | --- |
| Resource | 一项数字资源，含公开元数据、授权正文与单项许可证配置 |
| License | `Resource` 中的 `capacity`、`duration`、`valid_from`、`valid_until`、`paused` |
| Seat | 一条读者获得资源访问权的记录，含开始、到期、结束时间及原因 |
| Wait | 候补记录，可处于等待、已预留、已领取、已取消、已失效或已关闭状态 |
| 正常授权 | 许可证未暂停且当前时刻处于 `[valid_from, valid_until)` |
| 可直接申请余量 | 授权正常时 `capacity - active - reserved`，下限为 0；其他授权状态为 0 |

## 3.2 利益相关者、需求冲突与画像

| 角色 | 需求与约束 |
| --- | --- |
| 读者（学生） | 检索和访问资源，及时知道可用性，公平候补，只看到自己的借阅与通知 |
| 馆员 | 登记资源与读者、调整授权配置、查看资源级用量，保护其他读者的已取得权利 |
| 系统维护者 | 本机配置可复现、备份数据和密钥、及时发现故障 |
| 课程验收者 | 能追踪 M1–M10，观察规则阻断，复现测试及 API |

**Persona A（林晓，虚构学生画像）** 为完成课程作业寻找电子资源，时间有限，经常使用公共电脑。他希望搜索后马上得知剩余容量，在一份许可已被占用时有公平候补机会；目标是清晰完成搜索、申请、释放，无需了解许可证实现。

**Persona B（许老师，虚构馆员画像）** 负责多种电子资源的日常使用管理。每项许可有不同并发与有效日期，他需要快速修改配置、停用违规账号并导出汇总用量；任何修改均须避免导致当前容量超限或无告警地丢失候补记录。

需求冲突的解决规则包括：读者追求即时访问、馆员追求许可合规，因此在用与预留优先占用容量；读者希望获取候补排位，系统仅展示自己的排位，公开接口不暴露姓名；馆员可暂停许可，但应收回席位、关闭队列并通知相关读者，而非任意降低容量破坏现有授权。

## 3.3 功能需求

| ID | 优先级 / 课程映射 | 系统应实现的行为 | 验收标准 |
| --- | --- | --- | --- |
| FR-01 | Must / M1、M9 | 访客注册普通读者，以账号密码登录；提供仅本机演示登录；退出会话 | 合法注册创建非 staff 用户，密码不可明文存储；无效/重复注册拒绝；普通账户不能通过表单提升权限 |
| FR-02 | Must / M1、M10 | 馆员登记读者、创建或编辑数字资源及许可证 | 保存有效字段，重复资源（标题、提供方）拒绝，容量/时长/日期不合法拒绝 |
| FR-03 | Must / M2 | 搜索标题、提供方、学科、类型（多词 AND），按种类、状态、可用性筛选，按余量/新建/时长排序并分页 | 13 条匹配、每页 12 条，第二页 1 条；无匹配提示；目录和详情不泄露正文 |
| FR-04 | Must / M3、M10 | 登录读者在许可正常且容量允许时申请单席位，重复申请返回原在用席位 | 许可上限 1 时 5 个并发独立连接恰好 1 成功；同一读者重复请求只生成 1 条在用 Seat |
| FR-05 | Must / M4 | 读者释放自己席位，记录 `released`；重复释放无二次结束 | 释放后容量增加或保留给候补；他人释放返回 404，不修改状态 |
| FR-06 | Must / M3、M4 | 独立授权策略拒绝未生效、过期、已暂停或满额申请，单次到期取许可截止与单次时长的较早值 | `[from, until)` 在起点有效、终点无效；无效许可拒绝且无新记录，剩余量为 0 |
| FR-07 | Must / M5 | 满额时加入候补，按加入时间及 ID FIFO，重复加入保留同一等待记录 | 有可直接申请席位或已有席位时拒绝加入；重复入队不增加记录；不同读者排名正确 |
| FR-08 | Must / M5 | 释放/到期/取消预留后优先向等待者发出预留，时限最多 5 分钟且不晚于许可截止；超时顺延 | 预留计入容量，第三方不可占用；持有者领取原预留并形成 Seat；失效进入下一位 |
| FR-09 | Must / M4、M5、M9 | 只允许在用、有效、属于当前读者的席位访问正文，展示到期计时；向有关用户发出站内通知及提供标为已读 | 无席位、他人席位、已过期、已暂停或已停用账号访问返回 403；截止后正文不再由服务端返回；通知仅按当前用户查询 |
| FR-10 | Must / M1、M3、M9、M10 | 馆员可更新许可条件、暂停/恢复及启用/停用读者 | 容量不得低于在用+预留；有现行记录时禁止失效日期；版本冲突拒绝；暂停收回席位并关闭候补，停用收回该用户记录 |
| FR-11 | Must / M6、M9 | 馆员查看用量汇总和近七天成功申请数、导出 CSV | CSV 含资源级状态、上限、在用、预留、候补、剩余、近七天授予数及截止日期；读者访问馆员报告/导出返回 403 |
| FR-12 | Must / M7、M8、M10 | 通过 SQLite 事务存储资源、账号、访问与候补记录；事务失败回滚；服务重启数据保留 | 失败插入 Seat 时原预留保留；数据库约束拒绝同一读者同资源双活；重启后会话、队列和授权恢复 |
| FR-13 | Should | 收藏/取消收藏、个人席位与候补、访问历史、未读通知状态 | 收藏重复请求不重复写入，用户只能访问自己的记录，支持取消 |
| FR-14 | Creative increment | 公开只读 `GET /api/resources/<id>/availability/` 提供资源余量信息 | 成功返回固定 9 字段 JSON，未知资源返回 404/`not_found`；禁止返回用户标识和正文 |
| FR-15 | Must（交付） | 本机快速启动、独立虚拟环境、数据库迁移、仅空库演示数据初始化 | 初始演示数据 12 资源、4 演示身份；已有数据不被覆盖；可关闭演示模式并指定端口 |

**规则补充** 对候补领取使用与普通申请相同的服务入口 `acquire`。席位管理操作实际为每次获取/释放一份访问资格，因此 M10 的数量验证体现为容量正整数边界、单读者单席位和正合法记录 ID，而非客户端自由指定借阅数量。

## 3.4 非功能需求

| ID | 类型与量化门槛 | 验证方法及当前状态 |
| --- | --- | --- |
| NFR-P1 | 性能。1,000 条合成目录数据、单个回环 HTTP 服务、预热 5 次后 40 次串行搜索，p95 ≤500 ms | 实测 p95 91.1 ms，通过本机参考场景；不包含网络、浏览器渲染或高负载 |
| NFR-P2 | 余量 API。相同环境下 40 次查询 p95 ≤200 ms | 实测 33.5 ms，通过参考场景 |
| NFR-R1 | 可靠性。任何授权事务完成后 `active + reserved ≤ capacity`；单读者同资源至多一个在用 Seat/开放 Wait | 独立连接测试、状态检查、事务和约束通过；形式化见 [formal.md](formal.md) |
| NFR-R2 | 到期实时性。申请和阅读须以服务端当前时刻核验，任意到达边界后的请求即时拒绝；空闲后台检查计划间隔 5 秒 | 边界测试通过；实际后台调度延迟尚需浏览器彩排中记录，间隔受锁等待和调度影响 |
| NFR-S1 | 安全。100% 已列出的馆员端操作拒绝读者越权，正文读取检查身份和对象；POST 受 CSRF 保护 | 角色与对象访问测试、CSRF 测试通过 |
| NFR-S2 | 隐私。公开 API 9 个规定字段，不含读者 ID/学号、姓名、凭据、正文；CSV 仅资源级统计 | API 字段与报表测试通过；数据保留策略为后续管理约定 |
| NFR-V1 | 输入正确性。容量 1–999、单次时长 1–1440 分钟、开始早于结束、ID 为 SQLite 正整数范围 | 参数化非法输入与模型约束测试通过 |
| NFR-M1 | 可维护性。策略模块可独立测试；pytest 全绿、`desk` 覆盖率 ≥90%、`policy.py` 100%、Ruff 无错误 | 55 passed，97%/100%，Ruff lint/format 通过 |
| NFR-O1 | 可运维/可移植。Python 3.11+、本机启动且不需要独立前端构建，重启后状态可靠 | Windows 3.11 独立环境与 HTTP 重启测试通过；macOS/Linux 全程人工运行待验证 |
| NFR-U1 | 易用性。登录后用户可在课程演示旅程内完成单席位申请/释放/候补/领取，错误说明原因与下一步 | README 规定三分钟流程，服务端测试验证行为；需实际计时和前端人工验收 |

## 3.5 用户故事与验收标准（故事附录）

采用 `Given/When/Then`，共 10 条 Must 故事及 2 条扩展故事。

| 故事 | MoSCoW / FR | 用户故事 | Given / When / Then |
| --- | --- | --- | --- |
| US-01 | Must / FR-01 | 作为学生，我希望注册和登录，以维护自己的访问记录 | Given 合法且未使用的账号、匹配的密码；When 提交注册；Then 普通读者账户建立并登录，非法数据提示错误 |
| US-02 | Must / FR-02 | 作为馆员，我希望登记资源及配置许可证，以管理数字馆藏 | Given 馆员登录且容量和日期合法；When 保存；Then 资源可检索，非法数值不落库 |
| US-03 | Must / FR-03 | 作为学生，我希望检索可用资源，以选择适合的资料 | Given 多种资源；When 输入关键词并筛选；Then 只展示匹配元数据，余量与状态可见 |
| US-04 | Must / FR-04、06 | 作为读者，我希望申请一席访问资格，以合法阅读 | Given 有效许可且有未预留余量；When 申请；Then 创建唯一 Seat；Given 满额/失效；Then 明确拒绝，无超额席位 |
| US-05 | Must / FR-05、09 | 作为读者，我希望释放席位或自动到期，以归还访问权 | Given 我的有效席位；When 释放或到期；Then 记录结束原因、无法读取旧链接、余量按队列更新 |
| US-06 | Must / FR-07、08 | 作为未抢到席位的读者，我希望公平候补 | Given 满额且我未占用；When 加入；Then 排位可见；When 空位产生；Then 首位获预留和通知，其他人不可抢占 |
| US-07 | Must / FR-09、12 | 作为读者，我希望仅访问自己当前有效的资源 | Given 他人 Seat 或失效 Seat；When 打开旧阅读链接/校验接口；Then 403 且无正文 |
| US-08 | Must / FR-10 | 作为馆员，我希望在许可失效时暂停并恢复 | Given 现行授权及候补；When Pause；Then 收回席位与候补，后续申请拒绝；When 恢复有效许可；Then 可重新申请 |
| US-09 | Must / FR-11 | 作为馆员，我希望查看利用率与导出汇总 | Given 有申请、释放历史；When 查看报表；Then 统计近七个自然日成功授权，CSV 不暴露个体信息 |
| US-10 | Must / FR-12、15 | 作为使用者，我希望重启服务时保留已有授权 | Given 已持席/候补且服务终止；When 使用同一数据目录重启；Then 原会话和数据可继续核验，过期状态被清理 |
| US-11 | Should / FR-13 | 作为学生，我希望收藏常用资源并查看历史 | Given 普通读者登录；When 收藏或取消；Then 收藏状态幂等更新，个人访问历史可查看 |
| US-12 | Creative / FR-14 | 作为目录集成者，我希望获取余量 JSON | Given 已登记资源；When GET 余量；Then 返回 9 个聚合字段；未知 ID 返回 404 |

Won't 范围包括实体书罚款、真实 DRM、外部馆际互借等，详见 [产品愿景](vision.md)。

## 3.6 核心用例 UC-04 申请席位与候补

| 项目 | 内容 |
| --- | --- |
| 主参与者 | 已登录的有效普通读者 |
| 触发器 | 点击申请/领取席位 |
| 前置条件 | 资源存在，用户有效且非 staff |
| 主成功场景 | 1. POST 申请。2. 服务在 SQLite 原子事务中复核用户及当前时间。3. 同步到期席位和候补。4. 核验许可状态。5. 已占用则返回原席位；有自己的预留或尚有可分配余量则创建 Seat。6. 关闭本人开放候补（如有）。7. 重定向到阅读页显示倒计时。 |
| 扩展 A | 未生效/过期/暂停：拒绝并显示状态提示，不创建 Seat。 |
| 扩展 B | 已满：提示加入候补；读者提交候补请求后可查看排位，等待预留通知。 |
| 扩展 C | 并发最后一席：事务串行化使首个成功提交的申请取得席位，其余重新检查余量并拒绝。 |
| 扩展 D | 非法身份、ID、CSRF：返回登录重定向、403 或 404，禁止业务写入。 |
| 后置条件 | 成功时新增一个有效 Seat（或返回同一 Seat），满足容量约束、本人预留已消费；失败分支无额外授予记录。 |

## 3.7 外部接口与数据契约

| 接口 | 方法 / 权限 | 输入和输出 |
| --- | --- | --- |
| `/`、`/resources/<id>/` | GET / 公开 | 关键词、筛选、排序、分页；返回目录或资源详情 |
| `/register/`、`/login/` | GET/POST / 访客 | 表单凭据；成功建会话并重定向，错误表单提示 |
| `/resources/<id>/acquire/`、`/resources/<id>/wait/` | POST / 读者 | 正 ID + CSRF；重定向阅读或页面反馈 |
| `/seats/<id>/release/`、`/wait/<id>/cancel/` | POST / 所有者 | 正 ID + CSRF；更新本人记录 |
| `/read/<id>/`、`/api/seats/<id>/` | GET / 有效席位拥有者 | 受保护 HTML 或 JSON `active, expires, now, unread`；无权 403 |
| `/manage/…` | GET/POST / 馆员 | 资源配置、读者管理、报表及导出；表单写操作 POST + CSRF |
| `/api/resources/<id>/availability/` | GET / 公开 | JSON `id,status,capacity,active,reserved,waiting,remaining,valid_from,valid_until`；未知资源 404 |

余量接口时间为带时区的 ISO 8601，`status` 为 `open`、`pending`、`expired`、`paused`。读取可触发到期同步，接口对外提供聚合值而无用户变更指令。普通读者错误操作通常使用消息和 302 页面重定向；阅读/校验及对象越权则使用指定的 403/404。详见 [路由](../desk/urls.py) 和 [查询实现](../desk/queries.py)。

## 3.8 需求追踪矩阵（FR → 代码 → 测试）

| FR | 课程项 | 实现入口 | 验收测试（文件 / 测试函数） |
| --- | --- | --- | --- |
| FR-01 | M1、M9 | `views.login/register/demo_login/logout`、`RegisterForm` | `test_web.py::test_signup_password_login_and_safe_return`、`test_demo_accounts_are_opt_in_and_local_only` |
| FR-02 | M1、M10 | `staff.edit/add_reader`、`ResourceForm`、`Resource` | `test_admin_web.py::test_invalid_licenses_are_not_saved`、`test_reader_registration_preserves_staff_permissions` |
| FR-03 | M2 | `views.home/detail`、`queries.search/page_of` | `test_web.py::test_catalog_search_filters_favorites_and_pagination` |
| FR-04 | M3 | `services.acquire`、`LicensePolicy.grant_until` | `test_seat_policy.py::test_repeated_request_and_repeated_return`、`test_only_one_winner_across_independent_connections` |
| FR-05 | M4 | `services.release` | `test_seat_policy.py::test_repeated_request_and_repeated_return` |
| FR-06 | M3/M4 | `LicensePolicy.status/require_open/grant_until`、`sweep` | `test_seat_policy.py::test_half_open_license`、`test_session_expires_exactly_at_license_end`、`test_early_request_and_future_activation`；`test_staff.py::test_immediate_staff_pause_revokes_content` |
| FR-07/08 | M5 | `join_waitlist`、`_promote`、`cancel_wait` | `test_seat_policy.py::test_reservation_is_fifo_private_and_cannot_be_taken`、`test_wait_cancel_and_expired_offer` |
| FR-09 | M4/M5/M9 | `live_seat`、`views.reader/validate_seat/notifications` | `test_web.py::test_seat_expiry_invalidates_reading_and_refuses_stale_post`、`test_fifo_offer_claim_and_cancel_in_independent_sessions` |
| FR-10 | M9/M10 | `save_resource`、`pause`、`toggle_reader` | `test_staff.py::test_capacity_and_version_controls`、`test_deactivate_reader_hands_off_a_vacancy`；`test_admin_web.py::test_librarian_creates_updates_and_pauses_license` |
| FR-11 | M6/M9 | `queries.report_data`、`staff.reports/export` | `test_admin_web.py::test_reports_count_grants_not_visits_and_safe_csv`、`test_staff.py::test_reader_cannot_change_privileged_state` |
| FR-12 | M7/M8 | SQLite、`@transaction.atomic`、模型约束 | `test_seat_policy.py::test_roll_back_on_storage_error`、`test_schema_blocks_duplicate_active_seats`；`test_server.py::test_last_seat_race_and_queue_survive_server_restart` |
| FR-13 | 扩展 | `views.bookmark/seats/read_notices` | `test_web.py::test_catalog_search_filters_favorites_and_pagination`、`test_fifo_offer_claim_and_cancel_in_independent_sessions` |
| FR-14 | 创新 | `views.api_availability`、`queries.availability` | `test_web.py::test_no_seat_no_text_and_anonymous_api_is_aggregate_only`；`test_server.py::test_last_seat_race_and_queue_survive_server_restart` |
| FR-15 | 交付 | `start.py/run.py`、`seed_demo.py` | `test_start.py::test_setup_uses_the_local_environment_and_forwards_options`、`test_native_double_click_entry_point`；`test_web.py::test_seeding_never_overwrites_the_library` |

测试源文件见 [tests](../tests/)，具体验收结果见 [test-design.md](test-design.md)。需求模型、设计、安全及形式化制品均使用本文件 FR/NFR-ID。

## 3.9 依据

- Pressman, 7th ed., Ch. 5（Requirements Engineering）；Sommerville, 2019, Ch. 3（Features, Scenarios and Stories）。
- [课程项目规范](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectSpec.md)、[G5 主题](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectIdeas_Groups.md)。
