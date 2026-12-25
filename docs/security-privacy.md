# 7. 安全与隐私（Security & Privacy）

> **W12 更新 · c4c77b5**　管理读者时校验版本与目标状态，锁冲突响应不暴露 SQL 或身份信息。演示均使用虚构身份。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W7，Sommerville Ch. 7 · FR-01/04/09/10/11/14 · NFR-S1/S2

## 7.1 安全目标与信任边界

产品的安全目标覆盖机密性（受授权正文、用户会话、个人历史）、完整性（许可证配置、并发容量、候补顺序）与可用性（允许有效用户使用、有故障时恢复一致状态）。客户端 HTML/JS、表单、URL 参数和 Cookie 均位于不受信的边界，业务决策由 Django 和数据库事务完成。`staff_only`/`reader_only` 是 HTTP 权限守卫，`_require_reader`/`_require_staff` 再检查数据库实际身份；具体 Seat 和 Wait 操作使用所有者过滤。

```mermaid
flowchart LR
    ext[不受信任的浏览器和输入] -->|HTTP / session / CSRF| gate[认证、权限、表单、路由校验]
    gate --> app[许可策略与应用事务]
    app -->|ORM 参数化、约束| db[(本机 SQLite)]
    app --> resp[模板 / API / CSV 输出]
    resp -->|转义、聚合、禁止缓存| ext
```

部署信任边界为本机回环地址，样例身份只用于受控环境。攻击分析仍考虑恶意请求、不可信输入和多人共享电脑。项目不将本地操作系统用户直接访问 `.var` 视为 Web 权限可控制的范围。

## 7.2 Authentication 与 Authorisation

认证回答登录者是谁。普通注册使用 `User.objects.create_user` 产生 Django 密码哈希，登录以 `authenticate` 验证凭据，账号校验包括小写规范化、唯一、密码长度及 Django common/numeric validators。会话维护使用 Django `login/logout`；`is_active=False` 的账号不应继续得到授权。

授权回答已认证主体可以执行哪些操作。普通读者只允许访问自己的 Seat、Wait、Notice、收藏和历史。馆员具备资源和读者管理、报表权限，但普通应用流程不赋予其读者席位操作权。`live_seat` 同时校验当前有效的普通读者及所有权、时间和许可状态。界面隐藏按钮仅用于易用性，服务器角色与对象检查负责安全。

### 7.2.1 角色权限矩阵

| 功能/对象 | 游客 | 有效普通读者 | 馆员 | 停用读者 |
| --- | :---: | :---: | :---: | :---: |
| 目录、公开详情、余量 API | ✓ | ✓ | ✓ | 公开信息 |
| 普通账号注册及密码登录 | ✓ | ✓ | ✓ | 登录拒绝 |
| 申请、释放、候补、取消 | 登录后 | ✓ 本人 | 403 | 拒绝 |
| 受保护正文/席位校验 | 需身份／403 | ✓ 仅本人有效 Seat | 403 | 拒绝 |
| 收藏、个人记录、通知 | 登录后 | ✓ 本人 | 403 | 拒绝 |
| 登记资源及读者、许可编辑/暂停 | 登录后 | 403 | ✓ | 拒绝 |
| 启用或停用普通读者 | 登录后 | 403 | ✓，不能停用 staff/superuser | 拒绝 |
| 馆员报表和 CSV | 登录后 | 403 | ✓ | 拒绝 |
| 读取其他读者正文或释放他人 Seat | 拒绝 | 403/404 | 403（读者入口） | 拒绝 |

游览公开页面不要求私密身份。未认证访问 `@login_required` 页面通常 302 到登录，直接校验 Seat API 未认证 403；非法对象 ID 返回 404。权限矩阵以 [routes](../desk/urls.py)、[views](../desk/views.py)、[staff](../desk/staff.py) 和 [services](../desk/services.py) 为准。

## 7.3 威胁识别、现有控制和残余风险

采用面向场景的 STRIDE 思路，对欺骗、篡改、抵赖、泄露、拒绝服务和权限提升建立威胁表。

| ID | 威胁和影响 | 当前实现的防护 | 验证证据 / 残余风险 |
| --- | --- | --- | --- |
| T-01（S） | 冒用账号、弱密码、暴力登录 | Django 密码哈希和验证器；登录失败按 REMOTE_ADDR 本机缓存节流，累计达到 12 次触发 60 秒限流 | `test_registration_rejects_bad_data`、`test_throttle_does_not_check_password_while_limited`；多线程缓存读写非原子、共享 IP 与重启限制需评估 |
| T-02（E） | 读者伪造表单或直接访问馆员 URL 越权 | 普通注册 `create_user` 不采纳客户端 staff 字段；`staff_only` 和 `_require_staff` 复查 | `test_reader_cannot_change_privileged_state`、`test_reader_registration_preserves_staff_permissions` |
| T-03（I） | 猜测其他读者 Seat/Wait ID，读取正文或取消/释放他人记录 | `live_seat` 按 user/status/time 查询；释放/取消按 user 过滤，查询个人通知 | `test_seat_expiry_invalidates_reading_and_refuses_stale_post`、`test_wait_cancel_and_expired_offer` |
| T-04（T） | 并发请求、重放申请，突破席位上限或抢占他人预留 | IMMEDIATE 原子事务、许可检查、条件唯一约束、预留计数、重复申请返回现行 Seat | 5 连接争抢、FIFO、重启及重复申请测试通过 |
| T-05（T） | 跨站请求伪造，以用户身份释放/暂停等 | Django CSRF、POST 方法装饰器、SameSite=Lax | `test_requires_csrf_for_changes`、`test_signup_password_login_and_safe_return` |
| T-06（I/T） | SQL 注入、存储型 XSS、恶意导出公式 | ORM 参数化、表单长度/类型检查、模板自动转义、CSP；`safe_cell` 处理公式前缀 | 非法标识/资源输入、CSV 测试；专门 XSS 扫描仍需人工验收 |
| T-07（I） | API/报表泄露姓名、学号、密码、阅读正文 | 9 字段公开聚合 DTO；CSV 资源级汇总；馆员读者表掩码账号；查询目录不加载正文 | `test_no_seat_no_text_and_anonymous_api_is_aggregate_only`、`test_reports_count_grants_not_visits_and_safe_csv`；馆员显示昵称可能仍属个人信息 |
| T-08（S/I） | 演示密码绕过、会话缓存与密钥泄露 | 回环限制和 `DEMO` 开关、`DemoSessionGuard`、无密码演示账号要求、签名密钥不进 git、动态响应 no-store | `test_demo_accounts_are_opt_in_and_local_only`；默认本机 demo 有意可切换馆员，不能用于真实身份系统 |
| T-09（D） | SQLite 长锁、请求过载导致服务不可用 | busy timeout 8 秒、WAL、事务、Waitress 工作线程；后台 OperationalError 后重试 | 5 并发和真实服务测试已通过；长锁 HTTP 500 风险见 QA-02 |
| T-10（R/T） | 馆员变更缺少完整记录、重复停用表单反向启用读者 | 许可证配置使用 revision 乐观冲突校验、Seat/Wait 保留结束原因 | 版本冲突测试；读者启停缺少目标状态校验和馆员审计，见 QA-01/QA-04 |
| T-11（I） | 到期后通过旧 URL、缓存或复制正文继续使用 | 服务端 `live_seat` 重新核验、no-store；阅读端倒计时与定期复核 | 旧 URL 403 已验证；已传输内容仍可能被复制/截图/保存，因此属于授权服务而非 DRM |

## 7.4 凭据、会话与响应保护

`licensedesk/settings.py` 设置 `DEBUG=False`、`ALLOWED_HOSTS` 为本机、`SESSION_COOKIE_HTTPONLY=True`、`SESSION_COOKIE_SAMESITE='Lax'`、会话有效期 12 小时，CSRF Cookie 同域/同站属性；HTTPS 安全 Cookie 由 `LICENSEDESK_HTTPS` 控制。默认演示为 `http://127.0.0.1`，未配置公网 TLS。密钥从 `LICENSEDESK_SECRET` 或本地 `.var/secret.key` 加载，`.gitignore` 排除数据目录、数据库、密钥。目录创建权限及 chmod 是本地限制尝试，Windows 文件 ACL 和共享备份仍应由操作者控制。

`PrivateResponses` 使用 `add_never_cache_headers`，CSP 限制 `default-src 'self'`、禁止 object、嵌套 frame、跨域表单；本地样式允许 `'unsafe-inline'`，图像可使用 `data:`。权限策略关闭浏览器麦克风、相机和地理定位；这些措施降低浏览器攻击面，但不能控制系统管理员访问本地数据库。

## 7.5 隐私影响与数据最小化

| 数据类别 | 目的 | 可见范围 / 存储 | 最小化处理 |
| --- | --- | --- | --- |
| 账号、显示名称、密码哈希 | 登录与角色管理 | 用户本人及有权限的馆员页面，Django User | 不要求完整学号、邮箱或电话；馆员账号显示掩码，密码不公开 |
| Seat/Wait 与访问时间戳 | 并发、候补、个人历史与可靠性 | 本人记录、数据库；馆员查看聚合用量 | API 和 CSV 不返回用户标识；历史保留用于演示和故障恢复 |
| Notice | 通知到期、收回、预留、顺延 | 当前登录读者 | 站内通知，仅相关人可见；无真实手机号、邮箱网关 |
| 资源正文与许可元数据 | 模拟合规访问、公开目录展示 | 元数据公开，正文只在有效席位阅读端或馆员维护端 | 全部样例为教学内容；真实版权内容录入需获得授权 |
| 会话及密钥 | 用户会话和请求完整性 | 本机数据库和签名密钥文件 | Git 忽略敏感文件；备份时停止服务并保护整个数据目录 |
| 统计导出 | 使用率统计与决策 | 馆员 | 聚合到资源及日期，避免学生级记录对外导出 |

### 7.5.1 拟定的教学数据管理规则

本项目的正式演示使用虚构账号及样例资料，严禁共享真实学号和个人借阅记录。课堂结束后由团队确认备份、清理和保留期限，若无课程留档需要，建议验收后 30 天内清理仅用于演示的数据库及导出（待团队确认并执行，程序当前未自动执行保留期限）。若课程必须提供完整学号，应私下提交，公开 README 使用掩码。数据访问、更正及删除请求由团队在合法授权下处理；现有 PROTECT 外键和历史设计意味着删除关联记录需先评估数据一致性。

## 7.6 验收检查与发布门槛

- 运行 `test_registration_rejects_bad_data`、`test_reader_cannot_change_privileged_state`、`test_requires_csrf_for_changes`、`test_no_seat_no_text_and_anonymous_api_is_aggregate_only` 等安全回归。
- 人工检查普通/馆员/匿名会话、停用旧会话及已到期阅读页；记录请求、结果和版本。
- 审核 Git tracked files 和配置，避免上传 `.var`、密钥、真实账号与导出；核验 README 本机限制。
- 评审 QA-01/02/04，确保账号状态操作可靠、残余风险在答辩报告中披露。

项目安全边界与生产部署假设应保持一致。公共部署、真实账户、真实版权内容引入前必须重新评估 TLS、密钥管理、访问审计、数据保留、正式身份和法律授权。

**依据** Sommerville, 2019, Ch. 7；[课程 G5 隐私要求](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/ProjectIdeas_Groups.md)、[设置](../licensedesk/settings.py)、[中间件](../desk/middleware.py)、[测试](../tests/test_web.py)。
