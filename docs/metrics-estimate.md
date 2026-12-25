# 11. 软件度量、工作量估算与 DevOps 指标（Metrics & Estimation）

> **W12 更新 · 39047c2**　生产代码更新为 23 个文件、1,762 行，使用原算法时额外排除 tools/。按原有机型参数得 5.19 人月，4.67 个月。原始 1,713 行与 5.04 人月保留作基线比较。复测覆盖率为 97.46%。在 PR #1 第二轮构建时，标签发布 0 次，合并交付周期尚不可测，前两次工作流失败 1 次。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**测量基线** `d32fd51` · 2026-12-25
**课程对应** W10，Pressman Ch. 23、26；Sommerville Ch. 10.3

## 11.1 度量目的与数据来源

度量用于确认产品规模、代码结构复杂度、测试可靠性、响应性能和交付过程是否适合课程范围。数据分为实际测量（源文件、测试、性能、Git 历史）及模型估算（COCOMO），两者使用不同口径。人员实际工时与历史预算未在仓库记录，不能从提交间隔推导。以下值由独立克隆清点、命令运行和本机合成数据测量获得。

## 11.2 产品及过程实测度量

| 指标 | 定义 / 范围 | 实测值 | 解读 |
| --- | --- | ---: | --- |
| 跟踪文件总数 | `git ls-files` | 86 | 基线含源码、测试、README 与静态资源 |
| 生产 Python | 不含 `tests/`、`desk/migrations/`，含启动、配置 | 23 文件，1,983 物理行 | 后端业务和启动基线 |
| 生产 Python 代码行 | 上述文件非空且非纯 `#` 注释行（含 docstring、多行语句） | 1,713 | COCOMO 估算的明确 SLOC 近似口径 |
| 测试 Python | `tests/` | 9 文件，840 物理行（709非空非纯注释） | 自动化验收规模 |
| 迁移 Python | `desk/migrations/` | 2 文件，110 物理行 | 生成代码单列 |
| HTML/CSS/JS | 26/1/1 文件 | 482/648/249 物理行 | UI 单列，不计入 Python SLOC 模型 |
| 合计 Python 物理行 | 生产+测试+迁移 | 2,933 行、34 文件 | 含测试与生成迁移 |
| 测试通过率 | 通过/执行 | 55/55=100% | 2026-12-25，18.78s |
| 语句/分支/综合覆盖 | `desk` | 98.04% / 94.09% / 97.34% | 语句851/868，分支175/186，终端综合显示97% |
| 策略/服务综合覆盖 | `policy.py` / `services.py` | 100% / 98% | 核心策略测试充分，其他未覆盖路径见测试设计 |
| 并发安全 | 5 连接竞争1席 | 1 success / 4 full | 不超额 |
| Git 可见提交 | `git rev-list --count HEAD` | 8 | 最早 12-24 23:10:39，最新 12-25 15:26:09（UTC+8），间隔16h15m30s不等于工时 |

可复现文件清点方法。以下脚本在项目根目录执行，只计 Git 跟踪的 Python 文件，避免虚拟环境及本机数据干扰。

```python
from pathlib import Path
from subprocess import check_output

paths = check_output(["git", "ls-files", "*.py"], text=True).splitlines()
groups = {"product": [], "test": [], "migration": []}
for name in paths:
    if name.startswith("tools/"):
        continue
    group = (
        "test"
        if name.startswith("tests/")
        else ("migration" if "/migrations/" in name else "product")
    )
    lines = Path(name).read_text(encoding="utf-8").splitlines()
    nonblank = sum(bool(line.strip()) and not line.lstrip().startswith("#") for line in lines)
    groups[group].append((len(lines), nonblank))
for group, values in groups.items():
    print(group, len(values), sum(p for p, _ in values), sum(n for _, n in values))
```

覆盖实测可用 `python -m pytest -q --cov --cov-report=term-missing` 及 `python -m coverage json` 复核。`pyproject.toml` 的 `coverage.run` 启用 branch 并以 `desk` 为 source。

## 11.3 两个真实函数的圈复杂度 V(G)

使用 McCabe 圈复杂度，单个连通 CFG 中 `V(G)=E−N+2`，在此采用判定节点数+1 的等价计数。短路布尔表达式若单独画控制流须分别计数；下选两个各不含复合短路决策的函数以便复核。

### 函数一 `LicensePolicy.status`（desk/policy.py）

代码有三处顺序 if。

```text
paused? → PAUSED
now < valid_from? → PENDING
now >= valid_until? → EXPIRED
otherwise → OPEN
```

CFG（见 [test-design.md](test-design.md)）共有9节点、11边，`V(G)=11−9+2=4`。基础路径共4条，与暂停、未开始、过期和正常状态直接对应，由 `test_half_open_license`（参数化）及 `test_immediate_staff_pause_revokes_content` 支撑。

### 函数二 `LicensePolicy.availability`（desk/policy.py）

代码包含 `if self.status(now) != Status.OPEN: return 0`，其他分支返回 `max(0, self.capacity - used - reserved)`。`max` 为调用，函数 CFG 仅计自身一个显式判定。

```mermaid
flowchart TD
    S([start]) --> D{status != OPEN?}
    D -->|yes| X[return 0]
    D -->|no| Y[return max of 0 and cap-used-reserved]
    X --> E([exit])
    Y --> E
```

N=5，E=5，`V(G)=5−5+2=2`。基础路径为非正常许可返回0；正常许可计算剩余。黑盒还需验证正常许可的余量满额、预留占用和有空位情形。对应 `test_session_expires_exactly_at_license_end`、`test_repeated_request_and_repeated_return`、`test_reservation_is_fifo_private_and_cannot_be_taken`。

两函数均为较小复杂度且规则集中，适合单独验证。后续配置或候补扩展如增加分支，应重新计数并以业务复杂度与路径测试判断是否需要拆分，不能以低复杂度替代正确性或安全性。

## 11.4 性能度量与参考环境

2026-12-25，在 Intel Core i7-12700H、Windows build 26300、Python 3.11.9、Django 5.2.20 的独立克隆中，在临时数据目录迁移、初始化12项示例资源并生成988项合成资源。使用 SQLite + Waitress 实际 HTTP 服务器，客户端 `urllib` 禁用代理，每个端点先预热5次、再串行测量40次，以 `perf_counter` 包含完整响应读取；响应码及内容均校验。

| 用例 | P50 | P95 | 最大 | 目标与判断 |
| --- | ---: | ---: | ---: | --- |
| 搜索 `/?q=Benchmark-09&kind=book&free=1` | 78.9 ms | 91.1 ms | 95.1 ms | ≤500 ms，通过 |
| 余量 GET `/api/resources/5/availability/` | 31.0 ms | 33.5 ms | 35.6 ms | ≤200 ms，通过 |

P95 取升序第38个样本（`ceil(0.95*40)`）。1,000 项为教学规模下比默认12项更大的性能参考。有限测试未验证高负载、10,000项目录、公网、用户渲染。测试过程及后续门槛详见 [test-design.md](test-design.md)。复测时可在专用空数据目录完成迁移及 `seed_demo` 后，用 `Resource.objects.bulk_create` 添加标题 `Benchmark-0000` 至 `Benchmark-0987`、publisher 为 `Synthetic`、kind=book、capacity=5、duration=60、时间包含当前的合成资源；启动 `python run.py --port <空闲端口>`，用上述请求与协议记录全部时间。

## 11.5 COCOMO 81 Intermediate 工作量估算

老师的 [COCOMO Estimation Task](https://github.com/fswarisdar/BJUT_TFSE/blob/main/COCOMOEstimationTask.pdf) 使用 COCOMO 81 Intermediate Model，需要规模、开发模式、成本驱动因子、EAF、人月和进度。这里先采用实际仓库的生产 Python 代码近似规模 1,713 SLOC（1.713 KSLOC），再列出课堂作业要求范围内的 12,000 SLOC 情景作为敏感性比较。

### 11.5.1 模式与输入

选择 Organic（有机型），依据项目规模小、三人课程环境、单主机、常用语言及框架，核心需求可明确验证，没有嵌入式硬实时或复杂外部监管接口。并发许可的可靠性重要，但系统的整体开发模式仍是有机型。

采用 COCOMO 81 Intermediate 的有机型参数。

```text
EAF = ∏ cost_driver_i
Effort (PM) = 3.2 × KSLOC^1.05 × EAF
Schedule (months) = 2.5 × PM^0.38
Average staffing = PM / Schedule
```

### 11.5.2 成本驱动项（15 个）

评级采用教材 COCOMO 81 Intermediate 常用乘数表。对无法从仓库确认的人员能力、经验和约束设 Nominal，避免假定团队经历。评级是对教育产品的估算假设，并非实测工时回归。

| 分类 | Driver | 评级 | 乘数 | 项目依据 |
| --- | --- | --- | ---: | --- |
| 产品 | RELY（要求可靠性） | High | 1.15 | 容量与预留不能超额、过期必须拒绝 |
| 产品 | DATA（数据库规模） | Low | 0.94 | 本地演示12资源，参考基准1,000合成条目 |
| 产品 | CPLX（产品复杂度） | Nominal | 1.00 | 典型 CRUD 与事务规则，复杂度集中 |
| 计算机 | TIME（执行时间约束） | Nominal | 1.00 | 交互式参考延迟目标，无硬实时 |
| 计算机 | STOR（主存限制） | Nominal | 1.00 | 常规 PC 与轻量 Web |
| 计算机 | VIRT（虚拟机/平台变化） | Nominal | 1.00 | Python/Django 固定依赖，多 OS 支持 |
| 计算机 | TURN（周转时间） | Nominal | 1.00 | 本机测试环境，实际历史周转未知 |
| 人员 | ACAP（分析人员能力） | Nominal | 1.00 | 团队历史能力无可核实评级 |
| 人员 | AEXP（应用经验） | Nominal | 1.00 | 经验未知 |
| 人员 | PCAP（程序员能力） | Nominal | 1.00 | 经验未知 |
| 人员 | VEXP（平台经验） | Nominal | 1.00 | 经验未知 |
| 人员 | LEXP（语言经验） | Nominal | 1.00 | 经验未知 |
| 项目 | MODP（现代开发实践） | High | 0.91 | 模块化设计、独立策略、自动化测试及代码检查 |
| 项目 | TOOL（软件工具） | High | 0.91 | Django、pytest、Git、Ruff 和 AI 辅助；系估算评级 |
| 项目 | SCED（进度约束） | Nominal | 1.00 | 课程里程碑存在，实际历史压缩率未知 |

`EAF = 1.15 × 0.94 × 0.91 × 0.91 = 0.8951761`。

### 11.5.3 计算结果与敏感性

| 情景 | KSLOC | EAF | Effort（人月） | Schedule（月） | 平均人员数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 基线生产 Python 规模估算 | 1.713 | 0.8951761 | 5.04 | 4.62 | 1.09 |
| 假设所有驱动 Nominal | 1.713 | 1.00 | 5.63 | 4.82 | 1.17 |
| 课堂练习假定12,000 SLOC（整体 LMS 情景） | 12 | 0.8951761 | 38.92 | 10.05 | 3.87 |

可直接复算实际规模估算。

```python
k = 1713 / 1000
eaf = 1.15 * 0.94 * 0.91 * 0.91
pm = 3.2 * k**1.05 * eaf
months = 2.5 * pm**0.38
print(round(eaf, 6), round(pm, 2), round(months, 2), round(pm / months, 2))
```

1.713 KSLOC 是此仓库生产 Python 的非空非纯注释行近似，未计入 HTML/CSS/JS、第三方框架、生成迁移和测试。因此模型结果用于课程估算与相对比较。现代开源库、自动化工具以及 AI 辅助会改变开发效率，COCOMO 81 的传统经验常数未对本三人课程团队校准。与实际比较时应收集成员任务工时再换算人月；可见的16小时15分30秒提交跨度不是实际总人时或进度。统一以假定每人月可用工时记录换算基准，并说明学生兼职课程时间，禁止把估算或12KSLOC情景当为实际工作量。

## 11.6 DevOps 三项核心度量（S Ch. 10.3）

定义本课程项目的部署为通过质量门禁的 tagged demo 交付，lead time 为 PR 创建到 main 质量门禁实际通过的时间，失败率监测发布使用中的变更故障。CI 失败率作为独立过程指标，避免分母混淆。

| 指标 | 计算及采样 | 截至基线的观测 | 后续目标（团队确认） |
| --- | --- | --- | --- |
| DM-01 Deployment Frequency（部署频率） | 指定观察区间内符合定义的 tagged demo 发布次数；单位次/周 | 可见开发日12-24–25、无 v 标签和 Release，0 次可核验发布；此前未以标签发布 | 冻结后至少1次 v1.0 绿色交付 |
| DM-02 Lead Time for Changes | 各 PR 从打开到 main 的绿色检查时间，统计中位数/最大值 | 未发现 PR 与 Actions run，样本0，N/A；8次直接提交不可作为 PR lead time | 小型变更中位数 ≤24h，公开实际样本数 |
| DM-03 Change Failure Rate | 需要修复/回滚的发布数除以有实际验收的发布数 | 已记录发布0，0/0 不可定义；N/A | 每次发布后零重大回滚，记录分子与分母 |
| 辅助 CI Failure Rate | 失败 workflow runs / 全部已完成 workflow runs | GitHub Actions 无运行记录，N/A；本地一轮 pytest、Ruff、Django 均通过 | PR 的 required checks 全绿才合并；统计失败轮次 |

采数方法：通过 `git tag --list`、GitHub Releases、PR 时间和 workflow 运行结果记录；每周报告观察窗口、样本数、缺失数据、失败原因。若使用课程模板的简化代理 `failed CI / total CI`，在文档中命名为 CI 失败率或教学代理，并保留与发布故障指标的区别。实施方式详见 [devops.md](devops.md)。

## 11.7 度量驱动的决策

1. 核心功能质量门槛已经过本地验证，当前工作优先补齐课程过程证据、权限和故障处理缺陷、CI 与人工验收。
2. 数据规模扩大后首先复测库存聚合及全量目录浏览；以当前 1,000 条目录度量作为比较基线。
3. COCOMO 结果有助于定量讨论产品规模和工具影响，但计划需和真实任务工时、风险及兼职学习负荷一起管理。

**参考** Pressman Ch. 23、26；Sommerville Ch. 10.3；Boehm, B. W., *Software Engineering Economics*, Prentice-Hall, 1981；McCabe, T. J., *A Complexity Measure*, IEEE TSE, 1976；[课程 COCOMO 任务](https://github.com/fswarisdar/BJUT_TFSE/blob/main/COCOMOEstimationTask.pdf)、[W10 课件](https://github.com/fswarisdar/BJUT_TFSE/blob/main/Lectures%20(Slides)/TFSE_Fall2026_Week10.pdf)。
