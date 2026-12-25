# 8. 质量保证与正式技术评审（SQA & FTR）

> **W12 更新 · 39047c2**　QA-01、QA-02 已在原始版本复现并完成代码修复和回归。QA-01 使用目标状态与独立 ReaderRevision，覆盖重复、并发和陈旧提交。QA-02 在视图事务回滚后处理 SQLite 锁错误，返回 503 与 Retry-After。QA-06 已提供 CI 工作流，人工评审和正式封版须以真实记录为准。补充 QA-07，Windows 区域设置导致中文预留通知报错，已在 39047c2 修复并通过[Windows 与 Ubuntu 检查](https://github.com/GemLiuini/DigitalResourceLicenseDesk/actions/runs/51778342332)。下文的开放状态保留原检查时间点。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**评审基线** `d32fd51` · 检查日期 2026-12-25
**课程对应** W7，Pressman Ch. 15–16、Sommerville Ch. 9.5

## 8.1 质量计划与目标

SQA 从需求、模型、设计、实现、测试和发布全过程预防缺陷。核心质量目标是阻断无效授权、保证满额并发安全、候补公平、守住角色和对象权限，并提供可复现的本机运行与测试证据。质量标准引用 [SRS](srs.md) 中的 FR/NFR，不用覆盖率代替功能正确性。

| 质量活动 | 阶段 | 检查标准与证据 |
| --- | --- | --- |
| 需求评审 | 分析 | M1–M10、FR 唯一编号、Must 故事、可量化 NFR 与验收条件 |
| 模型/设计评审 | 设计 | CRC、ER、状态机、容量不变量、独立策略及校验规则 |
| 静态代码检查 | 构建 | `ruff check .`、`ruff format --check .`、模块边界、异常与隐私 |
| 自动化测试 | 构建/验收 | pytest 单元、集成、HTTP、并发、DB 回滚和启动器验证 |
| 安全评审 | 构建/验收 | Authn/Authz、CSRF、数据最小化、demo 边界、敏感配置 |
| 发布验收 | 交付 | 新环境启动、测试绿、展示流程、CI、标签和文档一致 |

缺陷放大机制表明越晚发现需求或设计错误，修复时涉及的代码、测试、文档、部署越多。因此在本次回顾性评审中先处理容量、权限及故障一致性，再处理扩展性和交互缺陷。

## 8.2 FTR 流程和角色

| 角色 | 职责 |
| --- | --- |
| Producer（制品负责人） | 提供需求/代码/测试基线，解释设计，落实修改 |
| Review leader（主持人） | 确定范围、检查表、评审时限及结论 |
| Recorder（记录人） | 记录问题 ID、证据、严重级别、负责人、状态、复核结果 |
| Reviewers（评审者） | 独立阅读、验证需求和设计，提出可执行修改及回归方案 |

基线评审采用准备 → 独立检查 → 汇总问题 → 修改 → Follow-up 的步骤。三人团队可在不同制品上交叉担任作者和评审者。评审关注制品及证据，不对成员个人作评价。提交课程要求的人工 FTR 时需记录实际会议日期、人员、审查范围和签认结论。

## 8.3 本次静态/自动化评审实录

本次检查由 Codex 辅助开展，范围为当前仓库的 SRS 对应功能、模型、许可策略、服务、Web 权限、查询和测试。以下问题来自实际代码阅读及测试结果；已完成的是辅助审查和本地复测，尚无证据显示团队此前组织了正式人工 FTR 或批准以下结论。团队需围绕本问题日志开展人工复核，确认责任人及关闭情况。

| 检查项 | 证据 | 结果 |
| --- | --- | --- |
| 课程核心功能 | [srs.md](srs.md) M1–M10 追踪、真实代码 | 均有对应实现和自动化证据 |
| 单元/集成/真实 HTTP | `python -m pytest -q --cov --cov-report=term-missing` | 55 passed in 18.78s；`desk` 97%、`policy` 100%、`services` 98% |
| Ruff | `ruff check .` 与 `ruff format --check .` | All checks passed；33 files already formatted |
| Django | `manage.py check` 与 `makemigrations --check --dry-run` | no issues；No changes detected |
| 授权事务 | `services.acquire/release/_promote`，SQLite IMMEDIATE | 核心规则与并发测试通过 |
| 安全与隐私 | [security-privacy.md](security-privacy.md) 的 T-01 至 T-11 | 当前本机教学边界，存在下列残余问题 |

### 8.3.1 FTR 问题日志（≥3 项）

| 缺陷 ID | 严重度 | 可定位的缺陷及影响 | 建议整改与复核 | 当前状态 |
| --- | --- | --- | --- | --- |
| QA-01 | Major | `desk/services.py::toggle_reader` 直接 `user.is_active = not user.is_active`，`templates/readers.html` 表单只提交 CSRF。两个相同停用请求可将账号再次启用，读者已撤销的席位并不会恢复，界面意图与状态不一致 | 提交明确目标状态及基准状态/版本，在事务中比较，重复 POST 幂等或拒绝陈旧请求；增加重复停用与并发管理回归 | 开放；负责人待团队确认 |
| QA-02 | Major | `licensedesk/settings.py` 设 SQLite timeout=8；`services.inventory` 等 IMMEDIATE 事务在长时间锁冲突可抛 `OperationalError`。`run.tick` 有重试，但部分 Web 入口无友好的临时不可用处理 | 在合适的边界识别锁超时，保留回滚且返回明确重试提示/503，记录不含个人数据的故障；独立连接持锁后验证恢复 | 开放；待故障注入实测 |
| QA-03 | Normal | `services.inventory` 全量 Resource 加载再由 `queries.search` 在内存筛选/分页，目录扩大时查询成本增长；每次库存查看触发全局 `_sync` | 保留现有 1,000 条基准，增加更大数据和并发基准；需要时把筛选/分页下推 ORM 并维持快照一致性 | 开放；1,000 项参考 p95 91.1ms，规模上限待确认 |
| QA-04 | Normal | `staff.edit/pause/toggle_reader` 缺少独立的馆员操作审计对象。现有 Seat/Wait 的结束原因可追溯业务结果，但无法完整地回答谁何时改变了许可和账号 | 对敏感管理操作新增最小化事件记录（操作者内部 ID、动作、对象、时间），明确保留策略与授权访问，测试不泄露到公开 API/CSV | 开放；课程演示可在已知限制下记录风险 |
| QA-05 | Normal | `views.login` 使用本机缓存执行 get→set 实现按地址节流，多个并发失败可能丢失计数，成功登录也会清空同 IP 计数 | 增加并发失败回归，若超出演示部署采用合适的原子限流与账号/来源策略 | 开放；顺序阈值测试通过 |
| QA-06 | Major（交付） | 基线无 `.github/workflows/`、无远程 `v1.0` 标签、公开 PR/Actions 记录缺失，README 成员责任待确认 | 实施 [devops.md](devops.md) 的 CI、团队人工 review 与绿色封版，记录实际贡献和标签 | 开放；本地质量门禁已通过 |

QA-01 可由源码和现有 `test_reader_registration_preserves_staff_permissions` 中对同一 toggle 端点的先停用后启用行为核查；状态反转属于当前语义，待修复时须保留明确的启用与停用能力。QA-02、QA-03、QA-05 记为根据代码识别的风险，不将未进行的极端压力/锁故障测试描述成已复现故障。

## 8.4 评审检查表与 Follow-up

| 检查领域 | 验收检查 | 当前情况 |
| --- | --- | --- |
| 需求准确 | Must 覆盖；边界值、预留优先、过期即拒绝、权限清晰 | 已核对，文档已补充 |
| 设计可维护 | 分层职责、策略隔离、数据库约束与事务范围明确 | 已核对 |
| 代码正确 | 失败不超额、重复申请不多写、回滚保持信息 | 已核对；QA-01/02 开放 |
| 安全 | 角色校验、对象归属、CSRF、密码、输出最小化 | 基线测试通过；QA-04/05 开放 |
| 性能 | 可量化 NFR 及可复现参考场景 | 参考实测；QA-03 开放 |
| 合并与版本 | CI、人工评审、固定发布版本、可复现入口 | 本地绿；QA-06 待完成 |

整改记录应采用 `问题 ID / 负责人 / 处理提交或 PR / 回归测试 / 复核人 / 日期 / 状态`。修改后由非作者成员按验收预言机再次运行测试，再将问题从 Open 改为 Resolved/Verified；需要延期的 Normal 项应由团队确认影响与风险。禁止只有文字“已修复”而缺少提交和测试证据。

## 8.5 Definition of Done 及评审结果

本项目的 DoD 包含：FR 验收通过、关键事务和安全规则复核、pytest 全绿、lint/format 和迁移检查清洁、文档追踪与 AI 声明完整、人工 review 更新、无明文秘密和真实身份信息、候补/许可证阻断可现场演示。

**辅助评审结论** 当前基线通过本地质量检查与核心业务测试。发布前仍需处理 Major 事项并由 G5 团队实际签认。课程要求的人工 FTR 人员、时间和审签结果尚未确认。建议团队用本文 ≥3 项实体问题作为正式评审会议输入，补充实际处理和跟踪记录。

**依据** Pressman, 7th ed., Ch. 15（Quality Concepts）、Ch. 16（Review Techniques）；Sommerville, 2019, Ch. 9.5；[ProjectSpec](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectSpec.md)。
