# G5 Digital Resource License Desk · 12-minute talk and Q&A

英文为现场讲稿，中文为操作和讲解提示。建议三名成员各负责四分钟。保留页面切换、演示和交接时间，按实际语速排练。幻灯片第 9 页的表格可以在断网时替代在线 API 的展示。

## 上台前

先用 README 的方式安装环境。预先停掉同一端口的旧实例。下面的命令为新一轮演示使用独立空目录，保留原数据库。三个浏览器会话必须连接同一个服务。可使用 Chrome 普通窗口、Chrome 隐身窗口和 Edge 窗口，分别登录林晓、周宁和馆员。普通标签页之间会共享账号。

```powershell
$env:LICENSEDESK_DATA = Join-Path $env:TEMP ("G5-demo-" + [guid]::NewGuid())
.\.venv\Scripts\python.exe run.py --open
```

- A 和 B 预先搜索“天文学导论”，均停在有一席的页面。示例会话只有一分钟，开始演示前不要申请。
- 另开 [余量 API](http://127.0.0.1:8735/api/resources/5/availability/) 和馆员报表。新库中编号 5 对应此资源。旧库按报告中实际 API 链接操作。
- 备份材料见 [浏览器验收步骤和截图](../evidence/README.md)。如果网络不可用，已安装好依赖的本机服务仍可运行。不要现场从网络安装。

## A · Product and requirements · 0–4 min

### 1 · Digital Resource License Desk · 0:00–0:40

Good morning. We are Group Five. Imagine a student returning the last seat for an online course. The catalog refreshes, and it still says zero available. Is that a bug? In the next few minutes we will show a case where zero is exactly right. That small question shaped our requirements, our database design and the way we tested the product.

中文提示：先问“归还后为什么仍显示零席”，暂不揭晓。封面行星图来自系统中《天文学导论》的封面。

### 2 · Two readers see one available seat · 0:40–2:00

Our example is a campus library that has purchased one concurrent seat for Introduction to Astronomy. Lin and Zhou open the same catalog page. At that moment both screens are correct. Both students can see one seat. But only one of them may read the material at a time.

Lin needs immediate access. Zhou wants a fair chance if Lin gets there first. The librarian has to honor the license agreement without revealing another student's identity. Those are the three perspectives we used to define the product.

Readers can search, acquire a timed seat, return it and join a queue. The librarian sets capacity and validity dates and checks aggregate usage. We keep the demonstration local and use fictional accounts. This makes it possible to repeat the same conflict safely.

中文提示：指向截图第二排中间的课程。说明一个席位是同时访问的许可数。人物用于模拟场景，未声称进行过真实访谈。

### 3 · The server checks every request · 2:00–3:05

We turned the conflict into two user stories. In US-04 a reader asks for a seat. Requirements FR-04 and FR-06 say the server can grant it only if the license is valid and enough capacity remains. Lin succeeds. Zhou still has the old page and presses the same button. A second grant would break the agreement, so the service refuses it.

US-06 describes what happens next. Zhou may join the waitlist. When a seat opens, the service sends a private offer to the first person waiting. During that window, a newcomer cannot take the seat. We can trace each of these decisions to an automated test.

中文提示：指明右侧两个需求编号与上方的拒绝提示。强调排队是用户主动选择。

### 4 · A reservation counts against capacity · 3:05–4:00

We can express the entire capacity rule in one line. Active seats plus reserved seats must never exceed capacity. A reader who is waiting has no seat yet. A reader with an offer already has a commitment from the library.

When Lin returns the only seat, the number of active readers drops to zero, but the number of offers goes up to one. That explains the zero in our opening question. When Zhou claims the offer, one reservation turns into one active session. The sum stays the same. Our next speaker will explain how we keep this rule true when requests arrive together.

中文提示：读出不变量，区分普通排队与已预留，然后交给工程负责人。

## B · Design, security and verification · 4–8 min

### 5 · One transaction decides who gets the seat · 4:00–5:10

Our application is a modular monolith. Django handles accounts, forms and requests. A separate policy object answers questions about capacity and deadlines. The service layer coordinates writes.

The key decision is when we count existing seats. SQLite starts an immediate transaction before the service checks the current commitments. When requests overlap, one writer goes first. The other must wait and check the updated state. It cannot rely on a number that its browser saw earlier.

The same transaction protects the handoff. If the database fails to create a new seat during a claim, the service rolls back the change to the offer. Zhou can still try again. Using one store makes this easier to reason about, at the cost of limited write concurrency.

中文提示：说明 IMMEDIATE 为什么必须在计数前获得写事务。领取失败时旧预留应保留。

### 6 · The public API keeps reader identities private · 5:10–6:00

Our creative feature is a public endpoint for remaining seats. It exposes nine fields about a resource, including the reservation count. Another catalog could tell a student whether to apply without seeing who is reading.

The librarian has a separate report with recent usage and CSV export. The server checks staff permissions on those routes. A student's reading link requires a different check. The seat must belong to that user, still be active and fall within the license interval. A copied link alone cannot authorize a read.

中文提示：区分身份认证和对象授权，演示数据为示例馆藏。API 不返回学号或正文。

### 7 · Five requests for one seat · 6:00–7:05

We tested two kinds of concurrency. In the first test, five independent database connections requested one seat together. Exactly one succeeded and four received a full response. We checked the stored grant count as well as the return values.

In a second test, three HTTP sessions competed for the same resource. We restarted the service and checked the queue and the active grant again. We also verified that the original reading link returned 403 after release.

All sixty-two tests passed locally. The combined statement and branch coverage of the desk package was 97.46 percent. That number excludes browser JavaScript. We therefore ran the user journey separately in Chrome.

中文提示：5 个数据库连接、3 个 HTTP 会话、3 个浏览器会话分别属于不同的验证，不能当作 11 人并发。

### 8 · Finite model · 7:05–8:00

We also checked a small model with three readers and capacities of one or two. The model lets us inspect possible orders of events, including expiry, cancellation and a change in capacity. It explored sixty-eight states and four hundred and seventy transitions. Every visited state satisfied the invariant.

That result has a clear limit. The model abstracts away browser cookies and real clocks. We use implementation tests to check the exact license deadline and session ownership. The demonstration now combines both ideas, the capacity rule and a real reader session.

中文提示：只说明有限范围内验证通过。可在备用终端执行 python tools/model_check.py。

## C · Live demonstration and responsibility · 8–12 min

### 9 · Who can claim the released seat? · 8:00–10:00

| 时间 | 操作 | English cue |
|---|---|---|
| 8:00–8:15 | 两个窗口显示同一资源，刷新 API | Both readers see one available seat. This is the starting state. |
| 8:15–8:30 | 林晓先申请，周宁马上点击旧页面。若已刷新，直接展示“已满”和候补按钮 | Lin now holds the seat. Zhou cannot obtain a second grant. |
| 8:30–8:45 | 周宁加入候补，刷新 API | One reader is active and one is waiting. We have no reservations yet. |
| 8:45–9:05 | 林晓立即释放，刷新 API。超时自动释放也可继续 | Notice the change. Active is zero, reserved is one, and remaining is still zero. |
| 9:05–9:30 | 周宁从通知或“我的候补”领取 | Only Zhou can claim this offer. The reservation becomes an active seat. |
| 9:30–9:45 | 周宁释放，刷新 API | Nobody else is waiting, so one seat becomes available again. |
| 9:45–10:00 | 搜索“星空观测档案”，展示过期按钮 | Capacity alone cannot authorize access. This license has expired. |

中文提示：首次申请到释放不要超过一分钟。现场若错过提示，使用[拒绝截图](../report/figures/blocked.png)和[预留截图](../report/figures/reserved.png)说明已验证行为。

### 10 · Recovery · 10:00–10:55

The review found two cases where ordinary actions could go wrong. The first was a repeated click. Our old staff form flipped the account state each time. Sending the same request twice could re-enable a reader. Now the form states the intended status and includes a revision number. A duplicate does nothing, and a stale form cannot override a later change.

The second case was a long database lock. We reproduced a server error, then added a controlled response. A temporary conflict now returns 503 with a retry hint. The regression test checks that the failed request creates no partial seat and that access succeeds once the lock clears.

中文提示：不把所有异常都当作锁错误。503 表示稍后再试，与禁止阅读的 403 不同。

### 11 · Review and responsibility · 10:55–11:40

Our workflow checks Windows and Ubuntu, including migrations, formatting, coverage and the finite model. An early run caught a Windows error in a Chinese date string. Both systems passed after the fix. The release decision belongs to the team. A reviewer needs to inspect the changes and check the actual run before tagging the accepted version.

We used OpenAI Codex to help write and test code, prepare evidence and draft the report. The COCOMO figure estimates effort. We report measured results separately. The main deployment limitation is still the single local writer.

中文提示：展示真实 PR 和最新 CI 状态。不要把尚未完成的人工签认、发布或现场排练说成已完成。

### 12 · Closing · 11:40–12:00

So who gets the last seat? If someone is already waiting, the first reader in line gets a protected chance to claim it. That is why a correct catalog can show zero even when nobody is reading. Thank you. We welcome your questions.

## Q&A · 12–15 min

1. **Why does the service need a server-side check?** Two browsers can display the same earlier snapshot. A transaction checks current commitments before writing. 页面快照无法决定最终分配。
2. **Why SQLite?** One host can keep offers, grants and notices in one transaction. Heavy concurrent writes would require load testing and a different storage strategy. 本机便于部署，写入能力有限。
3. **What happens at exactly the expiry time?** The license interval includes its start and excludes its end. A new read at the endpoint fails even if the background sweep has not run. 服务端按请求时间校验。
4. **Can a reader skip the queue?** The release and promotion occur in one transaction. Newcomers cannot consume another reader’s offer. 预留与在用均占容量。
5. **Does 97.46% coverage prove correctness?** No. It measures execution of statements and branches in the selected package. We also check expected outcomes and rejected transitions. 覆盖率不能证明所有行为正确。
6. **Where did the estimates come from?** We used 1.762 KSLOC, four non-nominal drivers and the intermediate organic COCOMO model. The estimate is 5.19 person-months. EVA uses an explicitly hypothetical checkpoint. 两类估算均不能替代真实工时。
7. **What would change for campus use?** We would integrate institutional authentication, audit staff changes and test sustained load with a production database. 还需制定数据保留策略并关闭演示账户。
