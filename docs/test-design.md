# 9. 测试设计、自动化与验收（Test Design）

> **W12 更新 · c4c77b5**　新增 7 个回归用例，62/62 通过，desk 综合 97.46%。Chrome 三会话自动验收通过，真实答辩计时仍须由小组完成。下方的测试数量与耗时属于原基线。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**测试基线** `d32fd51` · 2026-12-25
**课程对应** W8，Pressman Ch. 17–18、Sommerville Ch. 9

## 9.1 测试目标、策略与准入条件

验收对象为 M1–M10 和 G5 余量扩展。首要测试目标是保证并发上限与许可截止阻断，其次覆盖候补公平性、身份与对象隔离、输入边界、失败恢复、馆员维护、报表和启动。测试采用独立数据库、模拟时钟、独立会话和真实 WSGI 服务分层实施。

| 层次 | 目标 | 当前测试载体 |
| --- | --- | --- |
| 单元/政策 | 不依赖 Web 的授权状态及时间边界 | `test_half_open_license`，策略及服务 tests |
| 集成 | 服务、ORM、事务、状态迁移、约束、并发及故障注入 | `test_seat_policy.py`、`test_staff.py` |
| Web 功能 | Django Test Client 对路由、表单、角色、CSRF、报告和 API 断言 | `test_web.py`、`test_admin_web.py` |
| 系统/验收 | 真正启动 Waitress 进程，经三个独立 HTTP Cookie 会话争抢及重启 | `test_server.py` |
| 交付与界面资源 | 本机环境启动路径、脚本参数转发、失败处理、SVG 与图标 | `test_start.py`、`test_assets.py` |
| 浏览器人工验收 | 实际 JavaScript 倒计时、视觉状态、键盘操作及跨浏览器 | 本文后述清单，待团队执行和留存截图 |

测试开始条件为固定源码、Python≥3.11、锁定依赖、数据库迁移可执行、数据目录与日常使用隔离。结束条件为全部自动化测试通过，Must 需求有验收证据，阻断规则、权限、事务和形式化不变量无未处理的阻塞缺陷，人工演示在最终版本通过。

## 9.2 黑盒测试：等价类、边界值及预言机

对 `LicensePolicy` 采用半开时间区间 `[valid_from,valid_until)`；对于正常许可，`A` 代表在用记录数、`R` 代表已预留数、`C` 代表容量，`owns_hold` 表示本次申请者拥有预留。

| TC | 输入/等价类 | 预期输出（Oracle） | 关联需求 / 已有测试证据 |
| --- | --- | --- | --- |
| TC-01 | `now = valid_from -1s` | pending，拒绝授予 | FR-06，`test_half_open_license[-1-pending]`、`test_early_request_and_future_activation` |
| TC-02 | `now = valid_from` | open，有空位时成功 | FR-06，`test_half_open_license[0-open]` |
| TC-03 | `now = valid_until -1s` | open，结束时间不晚于 valid_until | FR-06，`test_half_open_license[59-open]`、`test_session_expires_exactly_at_license_end` |
| TC-04 | `now = valid_until` | expired，拒绝、`remaining=0` | FR-06，`test_half_open_license[60-expired]`、`test_session_expires_exactly_at_license_end` |
| TC-05 | paused=True（时间有效） | paused 优先，旧正文/申请被拒 | FR-06/10，`test_immediate_staff_pause_revokes_content` |
| TC-06 | C=1、A=0、R=0，普通申请 | 创建一条 Seat，remaining=0 | FR-04，`test_repeated_request_and_repeated_return` |
| TC-07 | C=1、A=1、R=0，不同读者 | `Refusal('full')`，Seat 数仍为 1 | FR-04，`test_repeated_request_and_repeated_return`、并发测试 |
| TC-08 | C=1、A=0、R=1、非预留人 | 余量 0，拒绝，预留不动 | FR-08，`test_reservation_is_fifo_private_and_cannot_be_taken` |
| TC-09 | C=1、A=0、R=1、本人拥有预留 | 成功，关闭预留，A=1、R=0 | FR-08，`test_fifo_offer_claim_and_cancel_in_independent_sessions` |
| TC-10 | 单次授权 30 分钟，许可证只剩 10 秒 | expiry 等于许可证截止 | FR-06，`test_session_expires_exactly_at_license_end` |
| TC-11 | 本人重复申请/释放；他人释放 | 返回原 Seat；重复释放无状态变化；他人操作 404 | FR-04/05，`test_repeated_request_and_repeated_return` |
| TC-12 | 容量 0、1000 及合法范围边界 1/999 | 非法值拒绝；合法范围允许（实际用量受事务限制） | FR-02/10，`test_invalid_licenses_are_not_saved` 覆盖 0/1000，容量 1 常用，999 可专门补测 |
| TC-13 | 时长 -1、1441（上下界之外） | 表单错误、Resource 不落库 | FR-02，`test_invalid_licenses_are_not_saved`；合法极值还可独立补测 |
| TC-14 | 截止早于/等于开始，非法日期格式 | 表单或模型拒绝，禁止保存 | FR-02，`test_invalid_licenses_are_not_saved` 已测早于和非法格式；等值边界可增强测试 |
| TC-15 | ID=0、负数、文本、大于 `2^63-1`、超长数字 | 404，不误入创建流程 | FR-02/04，`test_invalid_identifiers_do_not_resolve_to_create_or_access` |
| TC-16 | 日期缩短但仍正常，容量 < A+R，过期/未来设置且已有开放记录 | 合法缩短截断当前 expiry；非法容量或日期拒绝；过时 revision 拒绝 | FR-10，`test_capacity_and_version_controls` |

## 9.3 白盒测试与路径覆盖

对 `LicensePolicy.status(now)` 根据控制流图（CFG）计算圈复杂度。三个判定（paused、now<from、now≥until），因此连通图 `V(G) = P + 1 = 3 + 1 = 4`，与 [度量文档](metrics-estimate.md) 的计数口径一致。

```mermaid
flowchart TD
    Start([start]) --> P{paused?}
    P -->|yes| A[return PAUSED]
    P -->|no| B{now < valid_from?}
    B -->|yes| Pending[return PENDING]
    B -->|no| C{now >= valid_until?}
    C -->|yes| Expired[return EXPIRED]
    C -->|no| Open[return OPEN]
    A --> End([exit])
    Pending --> End
    Expired --> End
    Open --> End
```

按图将 `Start/P/A/B/Pending/C/Expired/Open/End` 计为 9 个节点。边逐条计为 Start→P 1、P→A/B 2、B→Pending/C 2、C→Expired/Open 2、四个返回→End 4，共 11 条，`V(G)=11−9+2=4`。4 条基础路径分别对应暂停、未生效、已过期、正常。暂停路径由馆员暂停测试覆盖，其他三个见 `test_half_open_license`。

`grant_until` 的独立路径还包括未开放许可、已满在用、被他人预留占满、有本人的预留、正常空位；`test_reservation_is_fifo_private_and_cannot_be_taken` 与边界测试给出这些路径的预言机。策略模块已经达到语句和分支综合覆盖率 100%。

## 9.4 集成和系统验收用例

| ID | 操作与预言机 | 对应已通过的自动化测试 |
| --- | --- | --- |
| IT-01 并发容量 | 创建容量1资源；5 个独立数据库连接用 Barrier 同时调用 `acquire`；断言恰好 1 success、4 full，开放 Seat=1 | `test_only_one_winner_across_independent_connections` |
| IT-02 FIFO 与隐私 | A 占用；B/C 排队；A 释放后 B 预留，C 位次 1；C/D 请求拒绝；B 领取后 R=0 | `test_reservation_is_fifo_private_and_cannot_be_taken` |
| IT-03 候补超时/取消 | Seat 到期后调用两次 sweep，不重复通知；取消当前预留，下一位得到预留；5 分钟失效顺延 | `test_wait_cancel_and_expired_offer` |
| IT-04 原子回滚 | 对预留者模拟 `Seat.objects.create` 抛 `IntegrityError`；断言 active=0、原预留仍开放 | `test_roll_back_on_storage_error` |
| IT-05 DB 约束 | 已有在用 Seat，再保存同 user/resource 的新开放 Seat；断言 IntegrityError、总数不变 | `test_schema_blocks_duplicate_active_seats` |
| IT-06 暂停和停用 | 馆员暂停或停用读者，旧阅读/校验 403，结束 Seat/Wait，候补移交 | `test_immediate_staff_pause_revokes_content`、`test_deactivate_reader_hands_off_a_vacancy` |
| WEB-01 认证 | 注册、正确/错误密码、恶意 next、退出、非 POST logout；断言无法提升 staff | `test_signup_password_login_and_safe_return`、`test_throttle_does_not_check_password_while_limited` |
| WEB-02 RBAC/CSRF | 读者访问管理路由或伪造修改，缺少 CSRF 的 POST；断言 403、无额外写入 | `test_reader_cannot_change_privileged_state`、`test_requires_csrf_for_changes` |
| WEB-03 查询、正文和 API | 匿名获取目录、详情、聚合 API 均无正文；未知资源返回 404、字段结构固定 | `test_no_seat_no_text_and_anonymous_api_is_aggregate_only` |
| WEB-04 报表 | 重复阅读与重复申请不重复计数；CSV 资源名公式前缀惰性化，普通读者不可导出 | `test_reports_count_grants_not_visits_and_safe_csv` |
| E2E-01 真实服务 | 启动临时 Waitress、3 独立 Cookie 会话同时申请资源5；胜者1名；失败者候补；停止及重启后释放→预留→领取；第三者不得抢预留 | `test_last_seat_race_and_queue_survive_server_restart` |
| OPS-01 启动与初始化 | 虚拟环境路径、参数转发、安装失败、Windows 实际批处理入口（替换 Python payload）；种子不覆盖已有库 | `test_start.py`、`test_seeding_never_overwrites_the_library` |

`tests/conftest.py` 使用 pytest fixtures 提供独立资源、5 读者、馆员和可控制 `timezone.now` 的 `clock`。时间到期测试直接移动时钟，测试不依赖等待真实分钟；真实服务测试经临时端口、临时数据目录和 CookieJar 执行，不接触使用者数据库。

## 9.5 本次实际运行结果

环境为 Windows（build 26300）、Python 3.11.9、Django 5.2.20、pytest 9.2.0、Ruff 0.17.8（由仓库 requirements-dev 安装），Intel Core i7-12700H。基线为同一份完整仓库主分支的独立克隆，测试数据库隔离。运行命令如下。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q --cov --cov-report=term-missing
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

2026-12-25 复测，实际输出为 `55 passed in 18.78s`。

| 测试文件 | 用例数（含参数化实例） | 通过 |
| --- | ---: | ---: |
| `test_seat_policy.py` | 12 | 12 |
| `test_staff.py` | 4 | 4 |
| `test_web.py` | 18 | 18 |
| `test_admin_web.py` | 13 | 13 |
| `test_server.py` | 1 | 1 |
| `test_start.py` | 5 | 5 |
| `test_assets.py` | 2 | 2 |
| **合计** | **55** | **55** |

| 覆盖指标（`desk`；见 `pyproject.toml`） | 实测 |
| --- | ---: |
| 语句覆盖 | 851/868 = 98.04% |
| 分支覆盖 | 175/186 = 94.09% |
| 综合 coverage | (851+175)/(868+186) = 97.34%（终端显示 97%） |
| `desk/policy.py` 综合 | 100% |
| `desk/services.py` 综合 | 98%（终端四舍五入） |
| `desk/views.py` 综合 | 97% |
| `desk/staff.py` 综合 | 93% |

Ruff 两项通过（33 个 Python 文件已格式化）；Django `System check identified no issues (0 silenced)`；`No changes detected`。覆盖率配置范围为 `desk`，不代表整个 Python 启动器、前端 JavaScript 或模板的覆盖率。

### 9.5.1 参考性能实测

另用临时运行目录迁移并载入 12 项默认资源，再使用 ORM `bulk_create` 生成 988 项合成资源，合计 1,000 项。通过项目真实 `run.py`/Waitress 在回环随机端口启动，Python `urllib` 禁用代理，串行 45 次请求（丢弃前 5 次预热），包含 HTTP 往返及读取响应体，检查 200 和搜索/API 内容。p95 为升序第 `ceil(40×.95)=38` 个样本。环境同上述测试。

| 请求 | n | P50(ms) | P95(ms) | Max(ms) | NFR |
| --- | ---: | ---: | ---: | ---: | --- |
| GET `/?q=Benchmark-09&kind=book&free=1` | 40 | 78.9 | 91.1 | 95.1 | NFR-P1 ≤500ms，通过 |
| GET `/api/resources/5/availability/` | 40 | 31.0 | 33.5 | 35.6 | NFR-P2 ≤200ms，通过 |

此测试是单机串行性能快照，误差受其他进程、设备和数据规模影响；不覆盖公网网络、浏览器渲染、高负载并发延迟。测量数据未被加入原 pytest 用例数。

## 9.6 人工演示验收及待加强测试

| 手工验收 ID | 步骤及通过条件 | 当前证据 |
| --- | --- | --- |
| UAT-01 | 干净克隆双击 `start.bat`，浏览器打开首页，4 可演示身份与12项资源 | 自动化入口、真实服务验证；完整双击交互待记录 |
| UAT-02 | 两独立浏览器会话打开天文学导论，A 申请并显示 1 分钟倒计时，B 被拒后排队 | 服务端测试已绿；倒计时与前端视觉待记录 |
| UAT-03 | 等待到期或 A 释放，B 收到通知，领取；第三方不能抢占；记录 API before/after | 真实 HTTP 和 FIFO 已绿；浏览器刷新、通知展示待记录 |
| UAT-04 | 打开过期资源并申请，旧阅读 URL 被拒；普通读者访问馆员管理失败 | 自动化通过；浏览器确认待记录 |
| UAT-05 | 馆员改变容量、暂停、导出 CSV；验证剩余量及公式安全 | Web 测试通过；Excel/浏览器经验待记录 |
| UAT-06 | 准备席位和候补后停服务，重启；保留数据、会话，刷新状态 | 真实服务测试已绿 |

后续增强用例关联 FTR QA-01/02/05：重复/陈旧读者停用请求、超过 timeout 的 SQLite 锁与恢复、并发登录节流；并涵盖合法数量/日期边界、较大目录、多浏览器 JavaScript 验收。现阶段不虚构这些尚未运行的结果。

## 9.7 TDD 与责任

仓库已有策略、服务和 Web 自动化测试，但无法仅由可见提交确定所有历史功能均采用先测试后编码。后续修复按 Red（新增能复现的失败断言）→ Green（最小修复）→ Refactor（保持所有测试绿色）并记录提交证据。参考 [SRS](srs.md) 的 FR 追踪和 [SQA](qa-reviews.md) 的问题记录，确保验收能复现。

**依据** Pressman Ch. 17–18，Sommerville Ch. 9；McCabe, 1976, *A Complexity Measure*；[课程 Week 8 对齐](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/LectureProjectAlignment.md)、[项目测试源码](../tests/)。
