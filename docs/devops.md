# 13. DevOps、配置管理与发布（DevOps）

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk  
**基线** `d32fd51` · 2026-12-25  
**课程对应** W11，Sommerville Ch.10（尤其 Ch.10.3）  
**关联** [过程](process.md)、[度量](metrics-estimate.md)、[RMMM](rmmm-ethics.md)

## 13.1 DevOps 目标和当前配置

本项目将开发、构建、测试、配置、发布与本机演示串联，实现从源码到课堂可运行版本的可复现交付。目标为每次变更可追踪、质量门禁自动化、关键授权与安全问题及时反馈、交付版本明确。以 GitHub 为配置管理平台，`main` 为公开产品基线。

| 配置项 | 基线现状 |
| --- | --- |
| Git 仓库 | [DigitalResourceLicenseDesk](https://github.com/GemLiuini/DigitalResourceLicenseDesk)，`main`，基线 `d32fd51`，8 次可见提交 |
| 版本及依赖 | Python≥3.11，`requirements.txt`、`requirements-dev.txt` 固定版本；`pyproject.toml` 配置 pytest、Ruff 与 coverage |
| 独立工作环境 | 项目 `.venv`，Windows `start.bat` / macOS command / `start.py` |
| 持久化配置 | `.var/desk.sqlite3`、`.var/secret.key`；`LICENSEDESK_DATA` 独立数据目录；SQLite WAL |
| 本地验证 | 55 tests passed，97% coverage，Ruff lint/format 全绿，Django/迁移检查通过 |
| 自动化流水线 | 基线未发现 `.github/workflows/` 及 GitHub Actions runs，待实际配置 |
| 团队治理 | 可见 PR 记录为0，尚未确认 main 分支保护和人工 review；README 的成员分工待确认 |
| 发布 | 基线无 `v1.0` Git tag 和 GitHub Release，课程验收前须创建真实通过门禁的标签 |

下述分支、CI、发布和度量为拟实施的 DevOps policy。它声明可执行规则和配置示例，实际执行后应记录运行链接、评审人、标签 SHA 及时间。不会将未启用的自动化或分支保护呈现为已经执行。

## 13.2 分支与变更策略

三人课程项目采用短生命周期 feature/fix/docs 分支与稳定 main 的策略。

| 分支 | 用途 | 示例 |
| --- | --- | --- |
| `main` | 可运行、待发布产品基线 | `main` |
| `feature/<topic>` | 需求或增强 | `feature/availability-api` |
| `fix/<issue>` | 缺陷修复与回归 | `fix/reader-status` |
| `docs/<topic>` | 文档、周报和最终报告 | `docs/engineering-pack` |
| `release/<version>`（若需要） | 封版验证和报告整合 | `release/v1.0` |

建议流程：从最新 main 开分支，引用 FR/NFR 或 QA 问题，实施小批次变更，运行本地检查，推送并建立 PR。至少一名未编写该变更的成员进行技术评审，CI 通过、冲突解决、必需变更完成后合并。在仓库设置中将 `main` 配置为需 PR、至少一项 approving review、required status checks，并禁止随意 force push。若当前仓库权限设置无法启用这些保护，以团队实际 PR 记录和 CI 检查证明执行情况。

```mermaid
flowchart LR
    A[FR / QA / 风险条目] --> B[短生命周期分支]
    B --> C[实现 + 测试 + 文档]
    C --> D[Pull Request]
    D --> E{CI 通过?}
    E -->|no| C
    E -->|yes| F{人工评审通过?}
    F -->|no| C
    F -->|yes| G[合并 main]
    G --> H[验收与版本冻结]
    H --> I[v1.0 标签与演示]
    I --> J[记录指标与反馈]
```

PR 至少写清需求/缺陷编号、变更内容、预期与实际测试、风险和数据变更。涉及容量、预留、身份认证等核心逻辑，需要同时审查条件、数据约束、事务及回归测试。AI 参与的代码需明确使用范围；普通 PR 允许小步修复、不得带入实际密钥、个人数据或不相关的大规模生成文件。

## 13.3 本地质量门禁

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest -q --cov --cov-report=term-missing
```

macOS/Linux 使用 `.venv/bin/python` 和 `.venv/bin/ruff`。基线实际通过 pytest（55）、Ruff 和 Django 检查。代码覆盖范围、统计口径及限制见 [test-design.md](test-design.md)。

## 13.4 GitHub Actions CI 设计

建议在 `.github/workflows/ci.yml` 使用 Windows 与 Ubuntu 的 Python 3.11 矩阵，Windows 验证桌面启动脚本；Linux 运行平台通用逻辑，平台特定启动测试按已有 `skipif` 规则报告跳过。运行记录可作为质量门禁和 W11 指标数据源。下列 YAML 是与真实仓库命令匹配的可执行配置建议，尚未从本文自动部署至 GitHub。

```yaml
name: LicenseDesk CI
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  checks:
    name: checks (${{ matrix.os }})
    strategy:
      fail-fast: false
      matrix:
        os: [windows-latest, ubuntu-latest]
    runs-on: ${{ matrix.os }}
    timeout-minutes: 15
    env:
      PYTHONUTF8: '1'
      LICENSEDESK_DATA: ${{ runner.temp }}/licensedesk-ci
      LICENSEDESK_HTTPS: '0'
      LICENSEDESK_DEMO: '0'
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          cache: pip
          cache-dependency-path: requirements*.txt
      - name: Install pinned dependencies
        run: python -m pip install -r requirements-dev.txt
      - name: Dependency consistency
        run: python -m pip check
      - name: Django checks
        run: |
          python manage.py check
          python manage.py makemigrations --check --dry-run
      - name: Lint and format
        run: |
          ruff check .
          ruff format --check .
      - name: Pytest and coverage
        run: python -m pytest -q --cov --cov-report=term-missing --cov-report=xml --cov-fail-under=90
      - name: Store coverage report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: coverage-${{ matrix.os }}
          path: coverage.xml
          if-no-files-found: ignore
```

上述用 `LICENSEDESK_DATA` 指向 runner 临时目录，避免污染仓库；真实 HTTP 服务器测试自身再使用 `tmp_path` 数据库。现有 pytest 配置会控制桌面启动器测试的平台跳过。CI 日志与覆盖文件可保留作为交付证据。首次实际运行需确认 runner 依赖和平台差异、矩阵检查名称，修复失败后将两项 checks 设置为 required。

## 13.5 配置、密钥、数据和部署

| 配置 | 管理方式 |
| --- | --- |
| 可版本化制品 | 源码、迁移、requirements、pyproject、静态资源、测试、工程文档、周报、LaTeX 源文件 |
| 本机数据和凭据 | `.var/`、`.venv/`、SQLite、secret.key、临时覆盖和 `.env` 等由 `.gitignore` 排除；测试用虚构数据与隔离目录 |
| 数据库版本变更 | Django migrations，CI 检查 `makemigrations --check --dry-run`；升级前停服务并备份 `.var`，启动自动 migrate |
| 本地运行 | Waitress 仅监听 `127.0.0.1`，默认端口8735，`--port` 可指定；`--no-demo` 关闭快速演示登录并跳过空库样例初始化 |
| 恢复/回退 | 修复版本后重新运行检查；必要时停服务并在安全位置选择相容的数据/密钥备份重启旧版本；不得直接覆盖正在运行的 SQLite 文件 |

演示前确保 `.var` 为允许使用的样例库或专用的空数据目录（启动时 seed），同一个实例上用普通和隐私窗口切换多读者身份。首次需联网安装固定依赖，现场提前安装依赖并确认端口、浏览器和备份演示设备。

## 13.6 Feature Freeze 与 v1.0 发布

课程 W11 要求 freeze，W12 要求 `v1.0` 标签。冻结采用事件触发：13 工程文档与周报证据整理、必需功能和安全问题复核、人工演示就绪并由小组确定时间，随后只接受缺陷修复、文档事实订正和发布修复。由于实际冻结未在基线记录，冻结时间和批准人需要在最终周报据实记录。

发布清单如下。

- [ ] 确认 FR/Must 实现、阻断测试、95 分位参考结果与最终代码一致。
- [ ] 处理 FTR Major 项并由人工复核，剩余风险记录及责任人明确。
- [ ] 配置 CI、Windows/Linux 质量门禁全绿（平台跳过有说明），PR review 通过。
- [ ] README 补齐成员、真实责任、运行/测试、AI 声明；13 份工程文档和 WR01–WR12 完成。
- [ ] 编译 `report/` 中最终 LaTeX 报告为 PDF，核对引用、图表和实测数据。
- [ ] 完成实际浏览器验收及 12+3 分钟现场彩排，准备备用演示数据和设备。
- [ ] main 稳定提交经组内确认后创建带注释的 `v1.0` 标签，远程核对 tag 与 commit，链接可运行源码和报告。

封版后实际执行（需上述门槛已满足，操作人具有仓库授权）。

```bash
git switch main
git pull --ff-only
git status --short
git rev-parse HEAD
git tag -a v1.0 -m "G5 TFSE final project release"
git push origin v1.0
git ls-remote --tags origin
```

标签指向最终真实验收的代码及文档。GitHub Release 可进一步提供最终报告或演示说明，但课程的明确版本要求为 `v1.0` tag。发布后需要保存最终 SHA、实际日期、CI 链接、审核者及报告版本对应关系。

## 13.7 运维、监控与故障回退

`run.py` 显示启动地址，后台每5秒计划检查过期记录，日志输出 SQLite 可用性警告。通过馆员报告与 API 查看 active/reserved/waiting/remaining，异常时核对策略、时间与当前库数据。若服务中断，就绪后重新启动同一数据目录，应用会执行 migration 与 sweep，恢复原会话和授权状态并收回已过期记录。真实服务重启测试证明参考场景，备份/恢复演练仍需实际数据目录测试记录。

如果释放后客户端暂时看到旧余量，可刷新页面，并通过 API/服务器时间核验；若发生持续异常，先暂停受影响许可以阻断额外授予，保存不含个人隐私的诊断记录，提交缺陷、修复、回归后再启用。安全边界为本机演示，公网或真实身份配置需另行认证及安全验收。

## 13.8 DevOps 度量与 Retrospective

每周报告实际部署频率、变更 Lead Time、Change Failure Rate，并跟踪 CI 失败率。度量定义、基线观测（当前无 tag/PR/CI 数据）和可测目标见 [metrics-estimate.md](metrics-estimate.md)。Git 提交数量与成功测试作为过程辅助数据，实际缺失的 PR/部署指标保留 N/A。迭代 Retrospective 应讨论反复失败测试、依赖安装时间、评审返工、权限和交付文档问题，并选取下一轮的一项改进动作。通过持续交付证据保持课程产品可演示、可复核。

**依据** Sommerville, *Engineering Software Products*, 2019, Ch.10；[课程 ProjectSpec](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectSpec.md)、[README](../README.md)、[配置](../pyproject.toml)、[启动器](../run.py)。
