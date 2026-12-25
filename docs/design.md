# 5. 软件详细设计与可靠编程（Design）

> **W12 更新 · c4c77b5**　读者管理改为明确的 active 值和 revision。ReaderRevision 与 User 一对一，缺省版本 0，首次改动时创建。请求目标等于当前状态时直接返回，发生变化才比较版本并在事务中递增。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W5，Pressman Ch. 8、10；Sommerville Ch. 8
**需求** [SRS](srs.md) · [需求建模](requirements-model.md)

## 5.1 设计原则与模块独立性

以信息隐藏、高内聚和低耦合为设计原则。许可的时间与容量判断在 `LicensePolicy` 中独立实现，应用服务集中执行业务状态变更，读/写视图负责 HTTP、会话和交互消息。数据库模型承担持久化约束，页面不直接更新席位记录。修改授权算法可以集中复核策略模块、事务调用与策略测试，而不必复制规则到所有页面。

| 模块 | 公开职责 | 隐藏的实现细节 / 依赖 |
| --- | --- | --- |
| [`desk/policy.py`](../desk/policy.py) | 状态、准入、截止时间和余量计算 | 半开时间区间、预留容量判定；纯 Python，`Refusal` 表示拒绝 |
| [`desk/services.py`](../desk/services.py) | 申请/释放/候补、回收、读者停用、配置、库存快照 | 原子事务、同步到期、FIFO、通知、版本控制；依赖 ORM 与策略 |
| [`desk/models.py`](../desk/models.py) | Resource、Seat、Wait、Notice 等实体 | 数据字段、索引、外键、联合及检查约束 |
| [`desk/forms.py`](../desk/forms.py) | 登录、注册和资源配置的输入校验 | 表单清洗、账号规范化、日期、字段长度、密码校验 |
| [`desk/queries.py`](../desk/queries.py) | 搜索、分页、聚合报告、API 数据契约 | 查询聚合、过滤、排序和 DTO |
| [`desk/views.py`](../desk/views.py) / [`desk/staff.py`](../desk/staff.py) | 读者与馆员 HTTP 操作 | 角色守卫、CSRF、错误消息、重定向及渲染 |
| [`desk/middleware.py`](../desk/middleware.py) | 响应缓存控制及演示会话守卫 | CSP、权限策略、演示模式检查 |
| [`run.py`](../run.py) / [`start.py`](../start.py) | 启动、迁移、演示数据、定时检查 | Python venv、Waitress、WAL、后台线程、回环监听 |

## 5.2 独立许可策略（FR-04、FR-06、FR-08）

`LicensePolicy` 是 `frozen=True, slots=True` 的 dataclass，包含 `valid_from`、`valid_until`、`capacity`、`minutes` 和 `paused`。`for_resource(resource)` 提取领域配置，将策略参数与 ORM 实体映射集中在一处。

| 接口 | 输入 | 输出与失败契约 |
| --- | --- | --- |
| `status(now)` | 带时区的当前时刻 | paused 优先；`now < valid_from` pending；`now ≥ valid_until` expired；否则 open |
| `require_open(now)` | 当前时刻 | 正常继续，否则以 `paused/pending/expired` 的 `Refusal` 拒绝 |
| `grant_until(now, used, reserved, owns_hold)` | 当前时刻、在用数、预留数、请求者是否拥有预留 | 若 `used ≥ capacity` 或请求者无预留且 `used + reserved ≥ capacity` 则拒绝 `full`；否则返回 `min(valid_until, now + minutes)` |
| `availability(now, used, reserved)` | 同上，不需请求者身份 | 正常许可时 `max(0, capacity - used - reserved)`，其他状态 0 |

伪代码体现核心思路。

```text
status(now):
  if paused: return PAUSED
  if now < valid_from: return PENDING
  if now >= valid_until: return EXPIRED
  return OPEN

grant_until(now, used, reserved, owns_hold):
  require_open(now)
  if used >= capacity or (not owns_hold and used + reserved >= capacity):
      refuse FULL
  return min(valid_until, now + duration)
```

以 `capacity=1` 为例，在用 0、预留 1 时普通申请人的余量为 0；预留拥有者可以取得席位，也必须在同一个事务内关闭其预留，避免 `active + reserved` 瞬时超额提交。

## 5.3 核心服务、事务与并发

### 5.3.1 建立席位

`acquire(user, resource_id)` 的顺序为验证当前数据库中的读者身份、取 `timezone.now()`、`_sync` 到期状态、加载资源、核验许可、检查同一读者的现行 Seat、读取当前候补和容量、执行策略、关闭预留、创建 Seat。`@transaction.atomic` 和 SQLite `IMMEDIATE` 在写操作前取得保留写锁，以事务顺序处理同时争抢，避免两个请求以同一旧余量各创建一条记录。`one_live_seat` 是重复申请的附加数据库保护。

若已有 Seat，返回 `(seat, False)`，不追加历史；新授权返回 `(seat, True)`。`Refusal` 在事务中抛出，视图捕获并反馈。若同步与拒绝同处一事务，拒绝导致该事务的同步变更也回滚，后续有效请求或后台检查重新同步；被拒绝的请求不会发放访问权。

### 5.3.2 结束及候补预留

`release` 仅允许当前读者自己的席位。首次释放记录当前结束时间及 `released`；重复释放返回 False。`_sync(now)` 扫描过期 Seat 及超时/资源暂停/过期的 Wait，分别记录 `expired`、`lapsed` 或 `revoked`，写入站内 Notice，再对受影响资源调用 `_promote`。

预留算法按 `Wait.Meta.ordering = [joined_at, id]` 取候补队列前 `free` 条，计算 `hold_until = min(now + 5 minutes, resource.valid_until)`，创建 `offer` 通知。候补属于读者自身；其他读者直接申请时计入该预留，不能占用。取消、到期、停用读者及提高容量时调用同一顺延服务。

### 5.3.3 数据一致性和配置版本

馆员 `save_resource` 对字段赋值并执行 `full_clean`；基于数据库持久化 `version` 校验表单中的 `revision`。配置更改不得将容量缩至在用与预留之和以下，若存在在用/候补，则禁止将有效期改为当前不可授权。合法缩短许可截止会截短现行 Seat 和预留的截止。暂停调用 `_close_all` 收回现行 Seat 并关闭 Wait；停用读者会清理其相关记录并重新预留其他候补。

`save_resource()`、`pause()` 与 `toggle_reader()` 都在原子事务执行。当前读者启停端点采用反转布尔值，重复或陈旧表单可能重新启用账号，FTR 已登记该交付前缺陷（QA-01）。

### 5.3.4 读模型与报告

`inventory()` 同事务快照执行 `_sync`、加载不含正文的资源行、按资源聚合 active/reserved/waiting、关联当前读者的 Seat、Wait 与收藏，再通过策略计算可用性。`queries.search` 在 Python 中按关键词/条件筛选，结果由 Django `Paginator` 分页。`report_data()` 用同事务快照和 `Seat.started_at` 按北京时间近七个自然日计数；成功授予一次记一次，阅读刷新及重复申请不增加记录。CSV 通过 `safe_cell` 避免以公式操作符开始的资源名称被表格软件解释为公式。

## 5.4 数据字典与约束

| 表/模型 | 关键字段 | 约束与索引 |
| --- | --- | --- |
| Django `User` | username、password、first_name、is_staff、is_active | 用户名唯一，密码哈希，普通注册不接受 staff 字段 |
| Resource | title(72)、publisher(60)、kind、subject(28)、summary(340)、body(40000)、cover、capacity、duration、valid_from、valid_until、paused、version、created_at | `seat_limit`、`duration_range`、`date_order`、`resource_edition` 联合唯一 |
| Seat | user、resource、started_at、expires_at、ended_at、reason | `one_live_seat` 条件唯一；`seat_timeline` 保证开始早于截止；`seat_end_reason` 约束结束状态；expires_at、(resource,ended_at) 索引 |
| Wait | user、resource、joined_at、hold_until、ended_at、reason | `one_open_wait` 条件唯一、`wait_timeline`；(resource,ended_at,hold_until) 索引；按 joined_at/id 排序 |
| Notice | user、resource、event、message(180)、created_at、read_at | (user,read_at) 索引；同用户通知查询按时间倒序 |
| Bookmark | user、resource | `one_bookmark` 联合唯一 |
| DemoAccount | user（OneToOne）、code(16) | code 唯一，用户对应一个演示角色 |

`Seat`/`Wait` 对 User、Resource 使用 PROTECT 以保持历史关系，`Notice`/`Bookmark`/`DemoAccount` 使用代码定义的 CASCADE/PROTECT 关系。业务取消、过期和停用采用逻辑结束，留存历史。SQLite 不通过单行 CheckConstraint 表达跨记录容量总数，因此容量安全由服务事务和策略实现。迁移定义见 [0001_initial.py](../desk/migrations/0001_initial.py)。

## 5.5 可信边界与验证规则（S Ch.8）

| ID / 输入 | 规则 | 层次 | 失败行为 / 测试 |
| --- | --- | --- | --- |
| V-01 `capacity` | 整数 1–999 | Form、模型验证、DB Check | 表单错误/保存拒绝；`test_invalid_licenses_are_not_saved` |
| V-02 `duration` | 整数分钟 1–1440 | Form、模型、DB Check | 拒绝 0、负数、1441 等输入 |
| V-03 `valid_from`, `valid_until` | 合法带时区日期，开始严格小于结束 | Form、模型、DB | 无效时间或早于开始的终点不写入 |
| V-04 `username`/password | 3–32 位 ASCII 字母数字下划线、小写规范化、唯一、至少 8 位及 Django 验证，确认密码一致 | `RegisterForm`、User、事务 | 错误表单；并发重复注册处理 IntegrityError |
| V-05 路由 ID | 1 到 `2^63-1` 的十进制正整数；存在性及对象所有权 | `RecordID`、`get_object_or_404`、服务 | 非法及不存在返回 404，不能被解释为新建 |
| V-06 申请/释放 | 有效普通读者、每次一份席位、许可状态、容量、所有权、重复请求 | 登录守卫、服务、策略、DB | 拒绝且无额外记录；其他用户释放返回 404 |
| V-07 馆员配置 | 当前 staff、有 revision 且与记录一致，上限不得低于总占用，忙状态不能失效许可 | staff 守卫、服务事务 | 403、版本冲突、容量或忙状态提示 |
| V-08 搜索/类型/文本 | 关键词最长 100，馆员读者搜索最长 60，限定类别及可识别筛选；模板自动转义 | queries、forms、Django templates | 忽略未知筛选或报字段验证错误；避免注入及过长输入 |
| V-09 CSRF / HTTP 方法 | 状态变更采用 POST 并校验 CSRF | Django 中间件/装饰器 | 未提供 CSRF 403，错误方法 405 |

## 5.6 异常、安全失败和恢复

| 失败模式 | 当前设计 | 处理与边界 |
| --- | --- | --- |
| 策略拒绝 | `Refusal(message,code,status)`，视图按业务场景展示错误 | 业务事务回滚；正常导航使用消息重定向 |
| 数据库写入异常 | 原子事务与数据库约束 | 模拟 `Seat.create` IntegrityError 时保留原预留；部分页面未捕获通用 OperationalError，需完善友好错误 |
| 服务中断 | SQLite WAL、数据目录与签名密钥持久化 | 启动执行迁移及 sweep，已过期记录被复核 |
| 阅读连接故障 | `desk.js` 每 4 秒核验，失败时关闭正文 UI | 服务端每次读重新授权，浏览器离线无法取得新正文；已下载数据不能撤回 |
| 背景同步故障 | `tick()` 捕获 OperationalError、记录通用警告并下轮检查 | 5 秒是计划检查间隔，实际延迟受到事务、线程调度约束 |

## 5.7 设计评审与 AI 辅助

核心策略必须有边界预言机和并发测试。设计变更要检查条件唯一约束、API 兼容性、状态图与测试追踪表。AI 可辅助设计与测试，关键规则仍需由团队人工审核。已声明使用 Codex 的范围见 [README](../README.md)，FTR 发现详见 [qa-reviews.md](qa-reviews.md)。

**依据** Pressman Ch. 8、10；Sommerville Ch. 8；[课程 ProjectSpec](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectSpec.md)。
