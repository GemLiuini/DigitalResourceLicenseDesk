# 4. 需求建模与功能模型（Requirements Modeling）

> **W12 更新 · 39047c2**　新增 ReaderRevision，User 对应零或一条修订记录，仅记录状态版本。原图对应业务主流程。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W4，Pressman Ch. 6–7、Sommerville Ch. 3.4
**关联规格** [SRS](srs.md)

## 4.1 系统上下文与参与者

项目边界为本机运行的 Web 授权台。访客浏览公共目录和余量，读者在认证后申请/释放席位与候补，馆员配置许可证和读者、查看聚合报表，后台任务负责时间事件。外部资源供应商、邮件网关和真实校园身份服务属于本期范围之外。

```mermaid
flowchart LR
    guest[访客] --> browse([浏览及搜索目录])
    guest --> account([注册与登录])
    reader[读者] --> browse
    reader --> obtain([申请或领取席位])
    reader --> release([释放席位])
    reader --> reading([校验并阅读])
    reader --> waiting([加入或取消候补])
    reader --> notices([个人记录与通知])
    obtain -. include .-> check([复核身份、许可及容量])
    reading -. include .-> check
    release -. include .-> offer([候补预留与通知])
    timer[后台定时检查] --> expire([同步到期状态])
    expire --> offer
    staff[馆员] --> config([维护资源及许可])
    staff --> users([管理读者])
    staff --> reports([使用报表与导出])
    visitor[API 调用方] --> availability([公开资源余量])
```

## 4.2 场景与业务流程

| Use Case | 参与者 | FR | 正常结果 | 主要异常 |
| --- | --- | --- | --- | --- |
| UC-01 注册/登录 | 访客 | FR-01 | 建立读者会话 | 无效表单、账号被停用、节流 |
| UC-02 资源与读者登记 | 馆员 | FR-02/10 | 持久化合法配置 | 权限、重复、日期、版本冲突 |
| UC-03 搜索目录 | 访客、读者、馆员 | FR-03/13 | 展示匹配资源与状态信息 | 空结果、非法记录 ID |
| UC-04 申请席位 | 读者 | FR-04/06/12 | 在用 Seat、访问地址 | 满额、暂停、过期、并发冲突 |
| UC-05 结束访问 | 读者、定时检查 | FR-05/06/09 | 结束 Seat，按条件预留 | 非所有者、重复释放 |
| UC-06 候补与领取 | 读者、系统 | FR-07/08/09 | FIFO 队列和有时限预留 | 有空位、已在用、超时、暂停 |
| UC-07 授权管理 | 馆员 | FR-10 | 变更许可或停用读者，回收相关权利 | 上限过小、版本冲突 |
| UC-08 统计及 API | 馆员、公开调用方 | FR-11/14 | 汇总/CSV 或固定 JSON | 越权、未找到资源 |

以「天文学导论」为例，容量为 1 时两个独立读者的候补场景如下。

```mermaid
sequenceDiagram
    actor A as 读者 A
    actor B as 读者 B
    participant V as Django Views
    participant S as Seat Services
    participant P as LicensePolicy
    participant D as SQLite
    A->>V: POST acquire
    V->>S: acquire(A, resource)
    S->>D: BEGIN IMMEDIATE，复核并统计
    S->>P: grant_until(now,0,0,false)
    P-->>S: endTime
    S->>D: 创建 A 的 Seat 并提交
    V-->>A: 302 阅读地址
    B->>V: POST acquire
    V->>S: acquire(B, resource)
    S->>D: 重新统计 active=1
    S->>P: grant_until(now,1,0,false)
    P-->>S: Refusal full
    V-->>B: 拒绝并提示候补
    B->>V: POST wait
    V->>S: join_waitlist
    S->>D: 创建 Wait 并提交
    A->>V: POST release
    V->>S: release(A, seat)
    S->>D: 结束 Seat，FIFO 预留 B 并创建 Notice
    B->>V: GET notifications
    V-->>B: 有效预留通知
    B->>V: POST acquire
    V->>S: acquire(B, resource)
    S->>D: 消费 B 的预留、创建 Seat，原子提交
    V-->>B: 302 阅读地址
```

图中事务边界对应 `services.py` 的 `@transaction.atomic` 与 SQLite IMMEDIATE；实际 `Refusal` 导致业务事务回滚，视图用消息反馈，API/页面数据通过查询层展示。

## 4.3 CRC 模型（Class–Responsibility–Collaborator）

基于真实类/模块给出职责卡。`User` 使用 Django 认证模型，License 是 Resource 的配置而非独立数据库表。

| 类或组件（Class） | 职责（Responsibility） | 协作者（Collaborator） |
| --- | --- | --- |
| `User`（Django） | 账号、密码哈希、是否有效、是否 staff；保存身份信息与关系 | Django Auth、`Seat`、`Wait`、`Notice`、`Bookmark`、`DemoAccount` |
| `Resource` | 维护元数据、正文、许可时间/容量/时长、暂停和版本号，模型级约束 | `LicensePolicy`、`ResourceForm`、`Seat`、`Wait` |
| `LicensePolicy` | 屏蔽授权时间及容量计算细节，输出状态、余量和取得授权的截止时间，拒绝非法授予 | `Resource`、`services`、`Refusal` |
| `Seat` | 记录一次授予、开始、截止、结束及原因；同一用户资源唯一开放记录 | `User`、`Resource`、`services` |
| `Wait` | 管理入队时间、预留截止与结束原因，定义稳定排序 | `User`、`Resource`、`services`、`Notice` |
| `Notice` | 面向单用户的站内通知、事件类型和已读状态 | `Wait`、`Seat`、`Resource`、views/queries |
| `Bookmark` | 保存个人收藏关系及联合唯一性 | `User`、`Resource`、`views.bookmark` |
| `DemoAccount` | 在指定本机模式下关联无密码的演示身份 | `User`、`demo_login`、`seed_demo` |
| `services`（应用服务模块） | 编排授权事务、过期同步、FIFO 预留、配置变更和授权态查询 | `LicensePolicy`、`Resource`、`Seat`、`Wait`、`Notice`、Django ORM |
| `queries`（查询模块） | 目录搜索与分页、API DTO、通知链接、聚合统计 | `services.inventory`、`Seat`、模板/JSON、`staff` |

## 4.4 领域数据模型

```mermaid
erDiagram
    USER ||--o{ SEAT : acquires
    RESOURCE ||--o{ SEAT : grants
    USER ||--o{ WAIT : joins
    RESOURCE ||--o{ WAIT : queues
    USER ||--o{ NOTICE : receives
    RESOURCE ||--o{ NOTICE : concerns
    USER ||--o{ BOOKMARK : saves
    RESOURCE ||--o{ BOOKMARK : marked
    USER ||--o| DEMO_ACCOUNT : optional_demo
    USER {
        int id PK
        string username UK
        string password_hash
        boolean is_staff
        boolean is_active
    }
    RESOURCE {
        int id PK
        string title
        string publisher
        string kind
        string subject
        text body
        int capacity
        int duration
        datetime valid_from
        datetime valid_until
        boolean paused
        int version
    }
    SEAT {
        int id PK
        int user_id FK
        int resource_id FK
        datetime started_at
        datetime expires_at
        datetime ended_at
        string reason
    }
    WAIT {
        int id PK
        int user_id FK
        int resource_id FK
        datetime joined_at
        datetime hold_until
        datetime ended_at
        string reason
    }
    NOTICE {
        int id PK
        int user_id FK
        int resource_id FK
        string event
        datetime created_at
        datetime read_at
    }
    BOOKMARK {
        int id PK
        int user_id FK
        int resource_id FK
    }
    DEMO_ACCOUNT {
        int id PK
        int user_id FK
        string code UK
    }
```

约束包括 `(title,publisher)` 唯一；同一 `user/resource` 只能有一条 `ended_at IS NULL` 的 Seat 和一条未结束的 Wait；收藏唯一；容量 1–999、时长 1–1440，开始早于结束。完整数据字典与索引见 [详细设计](design.md)；ORM 定义见 [models.py](../desk/models.py)。

## 4.5 状态模型

### 4.5.1 许可证状态

```mermaid
stateDiagram-v2
    [*] --> Pending: 未暂停 且 now < valid_from
    [*] --> Open: 未暂停 且 valid_from <= now < valid_until
    [*] --> Expired: 未暂停 且 now >= valid_until
    Pending --> Open: 到达开始时刻
    Pending --> Expired: 跨过截止时刻
    Open --> Expired: 到达截止时刻
    Pending --> Paused: 馆员暂停
    Open --> Paused: 馆员暂停并收回
    Expired --> Paused: 馆员暂停
    Paused --> Pending: 恢复且尚未生效
    Paused --> Open: 恢复且期间有效
    Paused --> Expired: 恢复且已过期
    Expired --> Open: 合法续期后有效
    Open --> Pending: 合法改未来起点且无开放记录
```

状态由 `LicensePolicy.status(now)` 计算，暂停优先于时间判断；日期修改也可能使正常/未来/过期状态重新计算，只要符合服务层限制。`pending`、`expired`、`paused` 状态均禁止授予访问。暂停会主动收回 Seat/Wait。

### 4.5.2 席位状态

```mermaid
stateDiagram-v2
    [*] --> Active: acquire 成功或预留领取
    Active --> Active: 相同读者重复申请
    Active --> Released: 本人释放
    Active --> Expired: 到达 expires_at 后同步
    Active --> Revoked: 许可暂停或账号停用
    Released --> [*]
    Expired --> [*]
    Revoked --> [*]
```

数据库中开放记录为 `ended_at=None`；访问有效以同时满足身份、`started_at ≤ now < expires_at` 和正常许可为准。终态保留记录，新的申请产生新 Seat。业务同步与授权验证确保已经到期但尚未物理更新的记录不再有访问权。

### 4.5.3 候补状态

```mermaid
stateDiagram-v2
    [*] --> Queued: 正常许可且满额
    Queued --> Queued: 重复加入同一候补
    Queued --> Reserved: 空位产生，按 FIFO 预留
    Reserved --> Claimed: 本人按时领取
    Queued --> Cancelled: 本人取消
    Reserved --> Cancelled: 本人取消
    Reserved --> Lapsed: 预留到期
    Queued --> Closed: 许可过期或暂停 / 账号停用
    Reserved --> Closed: 许可过期或暂停 / 账号停用
    Claimed --> [*]
    Cancelled --> [*]
    Lapsed --> [*]
    Closed --> [*]
```

预留最长 5 分钟且不晚于许可证截止。取消、预留失效、归还及容量增加可能引起下一人预留。预留状态消费后创建 Seat 在同一事务内发生。非法转换示例包括他人直接领取已预留席位、Expired 许可下创建 Seat、已有有效 Seat 时加入候补；均被拒绝。

## 4.6 数据流及 Epic → Feature → Story

| Epic | Feature | Story / FR | 优先级 |
| --- | --- | --- | --- |
| E1 数字资源发现 | 目录登记/信息展示 | US-02，FR-02 | Must |
| E1 | 关键词、分类、分页 | US-03，FR-03 | Must |
| E1 | 收藏与历史 | US-11，FR-13 | Should |
| E2 授权流通 | 申请、幂等授予及释放 | US-04/05，FR-04/05 | Must |
| E2 | 策略和到期拒绝 | US-04/05/07，FR-06/09 | Must |
| E3 公平访问 | 候补队列、预留、领取/取消 | US-06，FR-07/08 | Must |
| E3 | 站内通知 | US-06/07，FR-09 | Must |
| E4 安全和管理 | 账号/角色权限和许可维护 | US-01/02/08，FR-01/02/10 | Must |
| E4 | 利用率和 CSV | US-09，FR-11 | Must |
| E5 可交付基础 | 持久化、启动、重启与测试 | US-10，FR-12/15 | Must |
| E6 资源服务扩展 | 公开余量 API | US-12，FR-14 | Creative |

## 4.7 模型校验

1. 需求覆盖检查见 SRS 的追踪矩阵，M1–M10 均能映射模型与测试。
2. 容量为跨记录约束，ER 图的普通字段约束无法单独保证它，须由事务和策略共同维持，见 [形式化方法](formal.md)。
3. 授权状态、席位状态和候补状态必须分层；`available` 由在用和预留计数计算，并非独立持久化的资源状态。
4. 表示同一读者的界面流程必须用会话检查和 POST 输入验证实现，不能依赖客户端按钮隐藏。
5. 从测试 `test_reservation_is_fifo_private_and_cannot_be_taken`、`test_session_expires_exactly_at_license_end` 与 `test_last_seat_race_and_queue_survive_server_restart` 可复核关键场景。

## 4.8 依据

- Pressman, 7th ed., Ch. 6–7；Sommerville, 2019, Ch. 3.4。
- [SRS](srs.md)、[模型实现](../desk/models.py)、[服务实现](../desk/services.py)、[路由](../desk/urls.py)、[课程对齐](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/LectureProjectAlignment.md)。
