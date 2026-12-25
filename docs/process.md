# 2. 软件过程模型与团队协作（Process）

> **W12 更新 · 39047c2**　后续增量包含 QA-01 和 QA-02 的修复、CI 与独立模型检查。课程周次为回顾整理顺序。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W2，Pressman Ch. 2–3、Sommerville Ch. 2

## 2.1 过程选择

许可证管理具备明确的课程 Must-have 能力，也包含需要在实际场景中反复确认的边界条件，例如最后一个席位的并发分配、FIFO 预留过期和馆员暂停授权。采用**增量式开发、Scrum 式迭代规划与风险驱动验证相结合**的过程。先形成授权策略与数据库事务的可测试核心，再交付读者/馆员界面、候补通知、报表和启动入口，最后进行安全、并发、持久化及交付验证。

瀑布模型可用于早期需求和架构基线，但需求与界面细节的反馈需要循环调整。完整螺旋模型适合风险规模更大的项目，本三人教学项目以明确的高风险专题、短周期实现和评审替代多层管理开销。每个增量需有运行代码、验收规则、测试及可追踪文档。

这是依据当前实现归纳的过程策略及后续封版执行方案。仓库提交记录能够验证开发增量；正式 Scrum 会议、历史 Sprint 日期、周报提交及成员工时需要团队提供实际记录。

## 2.2 Pressman 框架活动与 Scrum 映射

| Pressman 框架活动 | Scrum 相关活动/制品 | 项目落实方式与输出 |
| --- | --- | --- |
| Communication（沟通） | Product Backlog Refinement、用户反馈 | 识别学生/馆员需求，确定 M1–M10 与候补公平性，输出 [SRS](srs.md) |
| Planning（计划） | Sprint Planning、Sprint Backlog、Sprint Goal | 对阻断规则、目录、候补、报表和交付文档排序，定义可检验验收条件 |
| Modeling（建模） | Backlog Refinement、设计讨论 | 用例图、CRC、许可证/席位/候补状态图、模块接口和架构图 |
| Construction（构建） | 迭代内实现、Daily Scrum 的协作反馈 | Python/Django 实现、SQLite 迁移、pytest、Ruff，与 FR-ID 对齐 |
| Deployment（部署/交付） | Sprint Review、Increment | 本机可运行版本、演示、反馈、版本标记及 README |
| Umbrella activities（保护活动） | Definition of Done、Retrospective | 风险跟踪、SQA、代码评审、变更控制、配置管理、度量与经验改进 |

## 2.3 产品待办列表与迭代增量

| 条目 | 优先级 | 增量 | 需求 | 验收概要 | 基线状态 |
| --- | --- | --- | --- | --- | --- |
| PB-01 实体与策略 | Must | I1 核心 | FR-02/04/05/06 | 空库迁移，策略拒绝并发超额与无效许可 | 实现，核心测试通过 |
| PB-02 读者角色和目录 | Must | I2 可运行 Web | FR-01/02/03 | 注册、登录、搜索与详情，正文不公开 | 实现 |
| PB-03 申请释放与候补 | Must | I2 | FR-04/05/07/08/09 | 请求、释放、排队、预留、通知完整闭环 | 实现 |
| PB-04 安全及管理 | Must | I3 加固 | FR-10/11/12 | 馆员能管理，读者越权失败，合法 CSV | 实现 |
| PB-05 创新和易用性 | Should/Creative | I3 | FR-13/14 | 收藏及历史、公开余量接口、无身份信息 | 实现 |
| PB-06 可发布 | Must | I4 交付 | FR-15 / NFR | 启动、全部测试通过、CI、文档、正式标签 | 启动与本次测试验证，CI 和标签待完成 |

迭代目标以可演示的产品状态表达。I1 保证策略与持久化，I2 保证用户旅程，I3 加固故障、安全与公平性，I4 完成可复现交付。

## 2.4 真实版本演进证据

以下记录来自 `git log --reverse`，时间为 UTC+8。Git 记录可证实代码提交及先后顺序，不能推断未公开的会议、开发工时或每位成员贡献。

| 提交 | 日期时间 | 增量内容 |
| --- | --- | --- |
| [`2871c46`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/2871c46) | 12-24 23:10:39 | 授权策略、事务、FIFO 预留、持久化模型 |
| [`2454217`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/2454217) | 12-24 23:30:55 | 读者和馆员 Web 工作流、报表、本机启动 |
| [`39830da`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/39830da) | 12-24 23:34:26 | 会话和资源边界、独立账户 HTTP 测试 |
| [`2dc6419`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/2dc6419) | 12-24 23:39:56 | 管理端、封面、并发及重启恢复 |
| [`796dc37`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/796dc37) | 12-24 23:42:50 | 通知与阅读状态更新、界面资源验证 |
| [`8dccfcf`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/8dccfcf) | 12-24 23:50:58 | Windows 启动器、跨平台启动和中文 README |
| [`0adc2d3`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/0adc2d3) | 12-24 23:52:55 | 修正 Windows 启动测试中的路径引用 |
| [`d32fd51`](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/d32fd51) | 12-25 15:26:09 | 公开仓库访问与下载说明 |

基线共有 8 次可见提交，作者字段均为 `GemLiuini`。因此团队应在公开 README 和私下提交材料中据实确认实际成员、工作阶段及贡献证据；提交作者与贡献者身份可能并不等同。周报可以引用上述提交及真实课堂/讨论记录进行回顾整理，并保留真实整理日期。

## 2.5 课程里程碑和计划

| 周次 | 课程要求与验收门槛 | 基线可用证据 |
| --- | --- | --- |
| W1–W2 | 成员及选题、愿景、过程选择和仓库 | G5 README、仓库、本文和愿景；注册记录需核实 |
| W3–W4 | FR/NFR、2 个画像、≥4 Must 故事、CRC、状态和功能列表 | SRS 与需求建模文档、现有 UI/模型 |
| W5–W6 | 独立策略、≥3 验证规则、架构与运行切片 | `policy.py`、`services.py`、Django Web、SQLite |
| W7–W9 | ≥5 威胁、≥3 FTR 问题、阻断测试及形式化属性 | 安全、评审、测试与形式化文档，人工 FTR 签认待进行 |
| W10–W11 | 2 个 V(G)、COCOMO、3 个 DevOps 指标、≥6 RMMM、EVA、CI 与冻结 | 度量、风险、DevOps 文档；CI、实录 EVA 与冻结需执行确认 |
| W12 | v1.0、最终 LaTeX 报告、团队 12+3 分钟展示 | 当前 13 文档支撑汇编，最终报告、周报、标签与演示待交付 |

基线后的执行顺序为补齐课程证据、修复评审发现的关键问题并复测、配置 CI、确定冻结点、完成最终报告和答辩彩排。

## 2.6 团队协作与责任

建议以三种责任角色覆盖产品、实现和交付，成员可交叉复核。姓名及真实归属以团队确认的名单为准。

| 责任角色 | 主要对象 | 复核责任 |
| --- | --- | --- |
| 授权策略负责人 | `desk/policy.py`、`desk/models.py`、容量与到期规则、形式化安全属性 | 对并发安全预言机和边界测试负责 |
| 借还及候补负责人 | `desk/services.py`、读者/馆员工作流、API 与数据库 | 对端到端验收、角色权限和故障恢复负责 |
| 文档与质量负责人 | 需求追踪、SQA/FTR、测试结果、CI、风险、LaTeX 汇编 | 对数据真实性和可复现交付负责 |

采用每项工作一个负责人和至少一名复核人的方式。计划内进行短会、Sprint Review 和 Retrospective 并记录日期、结论和证据链接。每周的 WR01–WR12 要包含 lecture link、完成项、证据路径、数值检查、风险、计划与 AI note。

## 2.7 需求变更、配置和 Definition of Done

变更从需求 ID 或缺陷单开始，说明原因、影响功能与受影响的安全属性。涉及容量、日期与候补时须同时检查 `LicensePolicy`、事务、数据库约束、状态图和测试预言机。每个 PR 应说明关联 FR/NFR、运行验证及实际影响。安全或数据一致性问题在冻结后仍需处理并重新验收。

功能完成标准（DoD）如下。

- 需求验收条件有对应代码与测试证据，Must 范围全部覆盖。
- pytest、Ruff lint/format、Django 检查及迁移一致性通过，失败项有明确结论。
- 数据库事务、角色权限、输入验证、异常及隐私影响已人工复核。
- 文档、启动说明、需求矩阵与实现一致，AI 辅助内容已声明并由团队复核。
- 合并前至少一人审查（作为后续拟实施的门槛）；发布版本能在干净环境重现。

## 2.8 依据

- Pressman, R. S., *Software Engineering: A Practitioner's Approach*, 7th ed., 2010，Ch. 2–3。
- Sommerville, I., *Engineering Software Products*, 2019，Ch. 2。
- [课程对齐表](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/LectureProjectAlignment.md)、[提交历史](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commits/main/)、[DevOps](devops.md)、[风险与伦理](rmmm-ethics.md)。
