# Digital Resource LicenseDesk · 数字资源授权台

北京工业大学《软件工程理论基础》2026 秋季学期 **G5** 小组项目。学生可以搜索电子图书、期刊、数据库和在线课程，申请限时访问席位。馆员负责登记资源、配置许可证、管理读者、查看用量和导出报表。

**Windows 快速启动**　安装 Python 3.11 或更高版本，拉取完整仓库，在本地项目目录双击 [start.bat](start.bat)。首次启动要联网安装依赖。浏览器会打开[资源大厅](http://127.0.0.1:8735/)，点「登录 / 注册」即可选择演示身份。

## 课程材料

- [英文报告 PDF](report/main.pdf) · [LaTeX 源码](report/main.tex) · [逐页讲稿与问答](presentation/talk.md)
- [工程文档](docs/) · [需求与测试追踪](docs/srs.md) · [WR01–WR12](weekly-reports/) · [最终验收准备](weekly-reports/WR12.md)
- [验收证据与演示截图](evidence/README.md) · [CI](.github/workflows/ci.yml) · [有限模型](tools/model_check.py)

应用代码 39047c2 的 62 项本地用例均通过，[Windows 与 Ubuntu 检查](https://github.com/GemLiuini/DigitalResourceLicenseDesk/actions/runs/51778342332)均通过。首次启动更新版会自动执行 0002_reader_revision 迁移。馆员启停读者时重复提交同一目标不会反转状态。若出现 503，请稍后刷新，确认当前状态再重试。独立形式化检查可执行 `python tools/model_check.py`。

## Windows 10 / 11 上运行

### 1. 取得代码

这是公开仓库，无需登录 GitHub 或接受邀请即可克隆和下载。安装 [Git for Windows](https://git-scm.com/install/windows) 和 [Python for Windows](https://www.python.org/downloads/windows/)，建议选择 64 位 Python 3.12、3.13 或 3.14 的常规安装包。安装后重新打开 PowerShell。

在准备存放项目的目录中执行以下命令。已经克隆仓库的同学可以跳到下一节更新和启动。

~~~powershell
git clone https://github.com/GemLiuini/DigitalResourceLicenseDesk.git
cd DigitalResourceLicenseDesk
.\start.bat
~~~

如果只想运行项目，安装 Python 后即可[下载最新版源码 ZIP](https://github.com/GemLiuini/DigitalResourceLicenseDesk/archive/refs/heads/main.zip)，完整解压后双击根目录的 **start.bat**。下载 ZIP 的方式无需 Git，后续更新代码需要重新下载。

### 2. 启动与停止

- 启动脚本会检查 Python，在项目内创建独立的 `.venv` 环境，安装运行依赖，初始化 SQLite 数据库，并在空库中载入 12 项示例资源。环境已就绪时可以离线启动。
- 保持命令窗口打开。如果没有自动弹出浏览器，访问 [http://127.0.0.1:8735/](http://127.0.0.1:8735/)。只有看到启动地址后才能访问。
- 在运行窗口按 **Ctrl+C** 停止。下次双击同一个脚本即可。无需手动激活虚拟环境、修改 PowerShell 执行策略或安装 Node.js、MySQL、Docker。
- 用 Git 更新时先停掉服务。在项目目录运行下面两条命令，本地数据会保留。

~~~powershell
git pull --ff-only
.\start.bat
~~~

### 3. 同组如何一起演示

每台电脑各自运行一份服务，数据库也各自独立。Git 同步代码，账号、席位和候补记录都留在运行服务的电脑上。**演示多人争抢同一席位时，请在同一台电脑打开一个普通浏览器窗口和一个隐私窗口，访问同一个服务地址。** 同一浏览器的普通标签页会共享登录账号。

## 三分钟走通核心流程

打开[登录页](http://127.0.0.1:8735/login/)，点击下方的演示身份即可进入。演示账号无需密码。点击右上角头像可以切换账号。也可以注册自己的普通读者账号。

| 身份 | 可以操作的内容 |
| --- | --- |
| 林晓、陈宇、周宁（学生） | 搜索、收藏、申请席位、在线阅读、释放席位、加入或取消候补、查看通知和访问记录 |
| 许老师（馆员） | 新增和编辑资源、调整并发上限和授权时间、暂停或恢复授权、登记和停用读者、查看报表、导出 CSV |

1. 用林晓登录普通窗口，搜索 **天文学导论**，申请唯一的席位。阅读页开始 **1 分钟**倒计时。
2. 在隐私窗口用周宁登录，搜索同一资源。此时余量为 0，系统不再发放席位。点「加入候补」，在「我的席位 → 我的候补」查看排位。
3. 林晓点「释放席位」并确认，或等倒计时结束。到期后正文自动关闭，旧阅读链接也无法继续访问。
4. 周宁打开站内通知或「我的候补」，在预留期内领取席位。页面会定期刷新，现场演示时也可以手动刷新。领取后可立即阅读。
5. 搜索 **星空观测档案**，确认过期许可证即使有空位也无法使用。切换到许老师，打开「使用报表」查看席位变化和近 7 天的成功申请次数。

演示资源可以重复使用。若「天文学导论」已有在用或预留席位，先让占用者释放、候补者取消，或等对应计时结束。也可以由馆员新建一个并发席位为 1、单次时长为 1 分钟的资源。

## 授权规则与余量接口

- 同一读者重复申请同一项资源只保留一份有效授权。一次访问最晚在许可证截止时结束。
- 有空位时按候补顺序通知。每次最多预留 **5 分钟**，逾时顺延。新申请者不能占用他人已预留的席位。
- 馆员暂停授权后会收回相关席位并结束候补。调整并发上限时不能低于在用和已预留席位的总数。
- 网页按北京时间显示。后台每 5 秒检查到期记录，申请、查询和阅读时也会重新核验授权。关闭服务期间经过的时间照常计入。

G5 的扩展功能是只读余量 API。将资源编号代入 `GET /api/resources/<id>/availability/`，或在「使用报表 → 资源使用明细」点击对应的 **API** 链接。初始库可直接查看[天文学导论的实时余量](http://127.0.0.1:8735/api/resources/5/availability/)。

| 字段 | 含义 |
| --- | --- |
| `id`、`status` | 资源编号和授权状态。授权状态可能为 `open`、`pending`、`expired`、`paused` |
| `capacity`、`active` | 许可上限和正在使用的席位数 |
| `reserved`、`waiting` | 已为候补者预留的席位数和仍在排队的人数 |
| `remaining` | 当前可以直接申请的席位数。授权有效时为上限减去使用中和预留，其他状态均为 0 |
| `valid_from`、`valid_until` | 授权开始和截止时刻，采用带时区偏移的 ISO 8601 格式 |

接口只提供汇总和许可信息，不包含读者名单、学号、登录凭据或资源正文。

## 手动启动和开发测试

### Windows PowerShell

若双击入口不能运行，可以在项目根目录直接运行 `py -3 start.py --open`。若只有 `python` 命令，改用 `python start.py --open`。也可以逐步执行以下命令，便于定位错误。

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --open
~~~

运行自动化测试和代码检查时，在项目根目录执行以下命令。

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe -m pytest -q --cov --cov-report=term-missing
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
~~~

### macOS / Linux

macOS 可双击 [启动 LicenseDesk.command](启动%20LicenseDesk.command)。也可以在项目目录使用终端。下面示例假设 `python3` 指向 Python 3.11 或更新版本，且包含 `venv` 和 `pip`。

~~~bash
python3 start.py --open
~~~

检查代码时，先在另一个终端进入项目目录。

~~~bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python manage.py check
.venv/bin/python -m pytest -q --cov --cov-report=term-missing
.venv/bin/ruff check .
.venv/bin/ruff format --check .
~~~

测试使用独立数据库。[并发策略测试](tests/test_seat_policy.py)让五个数据库连接争抢一个席位。[服务验收测试](tests/test_server.py)会启动临时本机服务，用三个登录会话同时申请，重启进程后再验证候补、预留和领取。

## 数据与运行范围

- 技术栈为 Python、Django、SQLite、Waitress、WhiteNoise 和原生 HTML / CSS / JavaScript。静态资源随仓库提供，图标许可见 [Lucide 授权文件](static/ui/lucide-license.txt)。
- 项目只监听本机 `127.0.0.1`。默认开启本地演示登录，数据和正文均为示例。请勿把演示模式暴露到公网，或在其中录入真实学号、敏感资料和未经授权的资源。
- `.var/desk.sqlite3` 保存本机数据，`.var/secret.key` 保存本机密钥。`.var/` 和 `.venv/` 已被 Git 忽略。备份时先停止服务，再复制整个 `.var/` 到安全位置。
- 在已有运行环境中执行 `run.py --no-demo` 会关闭演示登录并跳过示例数据初始化，已有数据仍会保留。若需要独立的空库，可在启动前将环境变量 `LICENSEDESK_DATA` 指向另一个空目录。空库可用同一环境和目录下的 `python manage.py createsuperuser` 创建馆员，请使用小写账号。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 可以克隆，但 `git push` 提示 403 | 公开仓库允许任何人读取。直接推送到本仓库需要使用已获写入权限的账号，也可以先 Fork，再提交 Pull Request。 |
| 找不到 Python，或版本过低 | 在新开的 PowerShell 执行 `py -3 --version` 或 `python --version`。安装完整版 Python 3.11 或更新版本后重试。可参考 [Django 的 Windows 安装指南](https://docs.djangoproject.com/en/5.2/howto/windows/)。 |
| 电脑上有多个 Python 版本 | 首次启动前可以执行 `py -3.12 -m venv .venv` 指定已安装的 3.12，再运行 `.\start.bat`。 |
| 首次安装依赖失败 | 检查网络和命令窗口中的原始错误。可在项目目录执行手动安装步骤，再运行 `.\start.bat`。 |
| 提示端口被占用 | 先检查是否已有 LicenseDesk 在运行。需要换端口时执行 `.\start.bat --port 8810`，打开 [本机 8810 端口](http://127.0.0.1:8810/)。 |
| 更换 Python 版本、移动目录后无法运行 | 停止服务，将项目里的 `.venv` 文件夹改名为 `.venv-old`，再双击启动。请保留 `.var`。参见 [Python 虚拟环境说明](https://docs.python.org/3/library/venv.html)。 |
| 切换账号后旧表单提交失败 | 刷新原页面后重新操作。若要同时登录两位读者，使用普通窗口和隐私窗口。 |

## G5 团队与分工

本页对所有人可见。请在公开版本中隐藏完整学号，课程要求的完整信息可在私下提交的材料中填写。

| 成员 | 姓名 | 学号 | GitHub | 负责模块 |
| --- | --- | --- | --- | --- |
| 1 | 待确认 | 待确认 | 待确认 | 待确认 |
| 2 | 待确认 | 待确认 | 待确认 | 待确认 |
| 3 | 待确认 | 待确认 | 待确认 | 待确认 |

授权策略负责人、借还与候补流程负责人、文档负责人均待小组确认。相关代码可从 [授权策略](desk/policy.py)、[席位与候补服务](desk/services.py)、[读者端](desk/views.py)、[馆员端](desk/staff.py) 和 [自动化测试](tests/) 进入。

**AI 使用声明**　项目开发使用了 OpenAI Codex 辅助梳理需求、编写和修改代码、制作示例内容与界面、设计和执行测试、起草本 README、整理回顾性工程文档、辅助复测与撰写报告和答辩材料。成员信息、职责分配及人工评审结论由小组据实确认。
