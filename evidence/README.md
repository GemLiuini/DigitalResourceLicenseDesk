# G5 验收记录

2026-12-25，Windows / Python 3.11.3 / Django 5.2.20，运行代码 [39047c2](https://github.com/GemLiuini/DigitalResourceLicenseDesk/commit/39047c2)。隔离虚拟环境使用 requirements-dev.txt 中的版本和临时 SQLite 数据库。报告中的“候选版本”均指该应用代码。文档提交不改变被测应用。

## 代码与模型

- [pytest 原始输出](tests.txt) 中 62 项用例全部通过，耗时 12.97 秒。desk 语句覆盖 886/903，分支覆盖 187/198，合计 1,073/1,101，四舍五入为 97.46%。前端 JS 不在该分母中。pip check、Django check、迁移一致性、Ruff 和格式检查均通过。
- [检查器](../tools/model_check.py) 在 Python 3.11 下运行，得到 68 个可达状态和 470 条动作边，无断言失败。运行时请保留 Python 断言。模型边界见 [formal.md](../docs/formal.md)。
- [QA-01 与 QA-02 回归测试](../tests/test_recovery.py) 涵盖同一状态重复提交、旧表单、两个并发管理请求、非法参数、SQLite 持锁与恢复、无关异常继续抛出。
- [CI 定义](../.github/workflows/ci.yml) 对发往 main 的 PR 和 main 推送运行。远程结果以 [Actions](https://github.com/GemLiuini/DigitalResourceLicenseDesk/actions) 的对应提交为准。

## 跨平台回归

[PR #1](https://github.com/GemLiuini/DigitalResourceLicenseDesk/pull/1) 的[首轮检查](https://github.com/GemLiuini/DigitalResourceLicenseDesk/actions/runs/51778024969)在 Ubuntu 通过，在 Windows 上 8 个测试因日期格式字符串中的中文字符无法按运行器区域编码处理而失败。39047c2 仅对日期的各数值部分使用格式化指令，将中文标记留给 Python 处理，并在预留测试中核对站内通知和数据库截止时间。修复后的[Windows 与 Ubuntu 检查](https://github.com/GemLiuini/DigitalResourceLicenseDesk/actions/runs/51778342332)均通过。以此为观测截止点，前两轮 CI 中有一轮失败。该比率不代表生产部署故障率。

## 浏览器验收

Chrome 158，1400 × 845，三个隔离浏览器上下文，共用一个仅监听本机的服务与临时库。使用虚构账号。检查步骤和原始计数对应 [browser.json](browser.json)。这是自动化验收，现场三人彩排另行记录。

1. 林晓和周宁均从[资源大厅](../report/figures/catalog.png)打开“天文学导论”，均先看到一席。
2. 林晓进入[阅读页](../report/figures/reading.png)。周宁用先前加载的页面提交，收到[已满提示](../report/figures/blocked.png)，再[加入候补](../report/figures/waiting.png)。
3. 林晓释放后复访原阅读地址，得到 403。周宁收到[站内通知](../report/figures/offer.png)，看到[限时预留](../report/figures/reserved.png)。此时在用、预留、排队、可申请分别为 0、1、0、0。
4. 周宁领取，馆员查看[使用报表](../report/figures/report.png)。周宁释放后可申请数恢复为 1。[过期资源](../report/figures/expired.png)的申请按钮不可用。

## 性能数据的版本范围

[40 对计时样本](benchmark-90dc5fc.csv)对应修复前 90dc5fc，使用 12 个演示资源和 988 个合成资源。两个端点各预热 5 次、再串行请求 40 次，计时包括响应读取，不含浏览器渲染。各列从小到大第 38 个样本为 p95，搜索 46.7447 ms、余量 17.2746 ms。组员另一机器的原始记录见 [度量 §11.4](../docs/metrics-estimate.md)。两组数据不能用来判断修复前后的加速效果。

## 评审边界

以上为 Codex 辅助执行的可复核检查。评审者应核对迁移、读者状态控制及异常处理，按实际意见在 PR 中签认。未观测到的工时、周报提交日期和会议不作为实绩。
