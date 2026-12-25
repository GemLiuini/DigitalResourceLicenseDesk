# 10. 形式化方法与故障管理（Formal Methods）

> **W12 更新 · 39047c2**　可在根目录执行 python tools/model_check.py，复跑得到 68 个状态、470 条转换和 0 次违反。QA-02 前台锁超时已补充 503 回归测试。 详见[验收记录](../evidence/README.md)。

**项目** TFSE Fall 2026 · G5 Digital Resource LicenseDesk
**基线** `d32fd51`
**课程对应** W9，Pressman Ch. 21、Sommerville Ch. 8.3
**需求映射** FR-04/05/06/07/08/09/10/12；NFR-R1/R2

## 10.1 安全属性定义

G5 的核心安全属性为**不允许超出许可容量的并发授予；无有效许可证不得取得席位；有候补预留时必须保护等待者的权利。** 形式化说明采用带守卫的状态转换系统（guarded transition system），同时用有限状态穷举验证缩小规模的抽象模型。该方法对应 Pressman Ch. 21 的精确定义、合法/非法状态和推理，而非仅凭界面显示判断余量安全。

令 `U` 为有效普通读者集合、`Rsrc` 为资源集合。对于任意资源 r，在业务事务同步到期后取得的一致快照，定义如下。

- `C(r)` 为许可容量且 `1 ≤ C(r) ≤ 999`。
- `A(r)` 为开放 Seat 的用户集合（`ended_at is NULL`）。在授权准入的同步快照中这些记录满足有效时间。
- `H(r)` 为已预留未结束的 Wait 用户集合（`ended_at is NULL` 且 `hold_until` 有值）。
- `Q(r)` 为尚未预留、未结束的候补序列，按 `(joined_at, id)` 升序。
- `S(r,t)` 为许可证状态，`open` 当且仅当 `¬paused ∧ valid_from ≤ t < valid_until`。
- `F(r,t) = max(0,C(r)-|A(r)|-|H(r)|)` 当 `S(r,t)=open`，否则为 0。

### 不变量与时间/权限性质

以下谓词为每个资源在合法业务事务完成时应保持的安全不变量。

```text
I1 Capacity   ∀r: 0 ≤ |A(r)| + |H(r)| ≤ C(r)
I2 Exclusive  ∀r: A(r) ∩ H(r) = ∅ ∧ (A(r) ∪ H(r)) ∩ set(Q(r)) = ∅
I3 Unique     ∀r,u: count_live_seat(r,u) ≤ 1 ∧ count_open_wait(r,u) ≤ 1
I4 Grant      grant(u,r,t) ⇒ u ∈ U ∧ S(r,t)=open
                 ∧ t < expires_at ≤ min(valid_until,t+duration)
I5 Hold       grant(u,r,t) ∧ u ∉ H(r) ⇒ |A(r)|+|H(r)| < C(r)  [授予前且非幂等返回]
I6 FIFO       promoted ⊆ prefix(Q_before, available_before)
I7 Read       read(u,seat,t) ⇒ user(seat)=u ∧ u∈U ∧ ended_at=NULL
                 ∧ started_at≤t<expires_at ∧ S(resource,t)=open
```

I4 指新授予事件，重复申请现行 Seat 不创建新授予。I5 中的集合和计数取授予事务内前状态。I6 的预留操作在同步、释放、取消、调整许可容量或停用读者等触发时执行，根据待预留序列前缀选人。已预留的不同读者允许各自领取，领取顺序无须相同。I7 表示服务端授权判断点的访问安全性，已传输给客户端的正文无法撤回。

## 10.2 时间抽象与状态转换契约

每次业务服务在事务中 `_sync(now)` 后，以统一的时间进行判定。`Seat.expires_at = min(now + duration, valid_until)`；新预留 `hold_until = min(now + 5 min, valid_until)`。原始 SQLite 行在后台周期之间可能仍是 `ended_at=NULL`，但新的申请/阅读均先复核时间；因此不能把尚未同步的原始行数量当作当下可授予资格。假设服务端时钟正常推进，外部程序不绕过业务服务直接篡改数据库。

| 动作 | 前置条件（守卫） | 状态更新及后置条件 |
| --- | --- | --- |
| Acquire（直接） | `u∈U ∧ S=open ∧ u∉A ∧ card(A)+card(H)<C` | `A'=A∪{u}`；若 u 有开放队列则结束它；I1 仍满足 |
| Reacquire | `u∈A ∧ S=open` | 返回既有 Seat，集合不变 |
| Claim Reservation | `u∈H ∧ S=open ∧ card(A)<C`，预留未过期 | `H'=H−{u}`、`A'=A∪{u}`，总占用不变，原子提交 |
| Join | `u∈U ∧ S=open ∧ u∉A ∧ F=0` | 新候补追加到 Q 尾；已开放候补保持原记录 |
| Promote | `S=open ∧ F>0` | `k=min(F,len(Q))`，将 Q 前 k 个移至 H，发出 offer；新占用 ≤ C |
| Release / Seat Expire | 本人释放，或 `expires_at≤t` | 从 A 移除并记录终态，调用 Promote |
| Cancel / Hold Lapse | 本人取消、或预留到期 | 从 H/Q 移除并关闭记录，调用 Promote |
| Pause | 有效馆员且版本一致 | `S'=paused,A'=H'=Q'=∅`，收回、关闭并通知 |
| License Expire | `t≥valid_until`（同步事件） | 有效 Seat 均到期，开放候补关闭，禁止新授予 |
| Capacity Edit | 馆员、版本有效、`1≤C'≤999 ∧ C'≥card(A)+card(H)`，其他字段有效 | 更新 C，允许候补按新空位 Promote；若存在开放记录，禁止使许可当前失效 |
| Deactivate Reader | 馆员且目标为普通读者 | 目标用户移出 U 并关闭自己的 A/H/Q 记录；相关资源重新 Promote |

SQL 条件唯一约束 `one_live_seat` / `one_open_wait` 支持 I3；`seat_limit`、`date_order`、`seat_timeline` 支持领域前提。I1 跨记录，须由原子服务和策略验证，不能只用单行数据库约束实现。

## 10.3 安全性归纳论证

初始空库中 `A=H=Q=∅`，合法许可证 C≥1，因此 I1/I2/I3 成立。对于满足不变量的合法前状态，进行逐项推理。

1. 普通 Acquire 的守卫要求 `|A|+|H|<C`，插入一个在用 Seat 后总数增加 1，仍不超过 C。重复请求不增加占用，Claim 由 H 移到 A，总数恒定。
2. Release、取消和到期只删除开放集合元素，因此不会增加占用。Promote 的上限 k 由同一快照剩余容量计算，新增 k 个预留仍满足 I1。
3. Join 只添加尚无开放记录的读者，利用同用户-资源的条件唯一约束防止重复。Claim 先结束 Wait 再插入 Seat，并在同一事务提交，保持互斥与唯一。
4. Pause/License Expire/Deactivate 删除相应开放授权；Capacity Edit 在提交前要求新上限不低于占用总数，其他配置条件保证已有授权时间合法。
5. `BEGIN IMMEDIATE` 将业务写事务串行化，各次事务按前后提交态重新读取，失败时原子回滚。因此并发申请等价于合法事务的某一串行顺序，不会使两个请求分别使用相同旧余量。

由基态和上述归纳步骤，I1 对合法业务事务序列成立。I4、I5 分别由 `require_open` 和 `grant_until` 守卫验证，I6 由 `_promote` 的顺序及切片，I7 由 `live_seat` 的所有者、角色、时间、资源条件查询维护。该论证描述应用设计及其受控操作前提；代码缺陷、时钟跳变或绕过服务的外部数据库操作仍须用测试和实际运维约束处理。

## 10.4 非法及合法轨迹（Rejected Trace）

### 轨迹 A：最后一个席位不能被双重授予

| 步骤 | 状态 `(C,A,H,Q)` | 操作 | 结果 |
| --- | --- | --- | --- |
| A0 | `(1,∅,∅,[])` | 初始许可有效 | 满足 I1 |
| A1 | `(1,{a},∅,[])` | a Acquire | 成功 |
| A2 | 假设变为 `(1,{a,b},∅,[])` | b Acquire | 非法候选状态，总占用2>1 |
| A3 | `(1,{a},∅,[])` | b 实际请求 | `used=1>=capacity=1`，`Refusal(full)`，事务不授予 b |

对应已通过的 `test_only_one_winner_across_independent_connections`，5 读者争抢只生成1开放 Seat。

### 轨迹 B：预留不能被第三者占用

| 步骤 | A | H | Q | 说明 |
| --- | --- | --- | --- | --- |
| B0 | {a} | ∅ | [b,c] | 容量1，FIFO 排队 |
| B1 | ∅ | {b} | [c] | a 释放，b 获预留与通知 |
| B2 | ∅ | {b} | [c] | d 申请，`used+reserved=1`，无本人预留，拒绝 |
| B3 | {b} | ∅ | [c] | b Claim，消费预留并生成 Seat |
| B4 | ∅ | {c} | [] | b 到期，c 获得预留 |

对应 `test_reservation_is_fifo_private_and_cannot_be_taken` 与 `test_wait_cancel_and_expired_offer`。

### 轨迹 C：许可截止阻断与读取边界

令许可终点为 t=60s、single duration=120s。t=59s 取得许可时 Seat 终点=min(179,60)=60s，t=60s 触发 expired，旧阅读链接返回403，新的 Acquire 因 `require_open` 拒绝。对应 `test_session_expires_exactly_at_license_end` 和 `test_seat_expiry_invalidates_reading_and_refuses_stale_post`。

## 10.5 可运行的有限状态模型检查

下面给出独立 Python 状态搜索器，可复制为 `model_check.py` 并直接 `python model_check.py` 运行，无需 Django。模型使用 3 个抽象读者、1 或 2 个并发许可容量、离散许可状态，原子化申请、候补、释放/到期、取消/预留失效、容量修改及暂停/恢复/续期。模型把读取授权和时间边界抽象成事件，具体时间戳由真实测试另行验证。

```python
from collections import deque

USERS = (0, 1, 2)


# (status, capacity, active, reserved, FIFO waiting)
def promote(s):
    status, cap, active, reserved, queue = s
    n = min(len(queue), cap - len(active) - len(reserved)) if status == "open" else 0
    return status, cap, active, reserved.union(queue[:n]), queue[n:]


def successors(s):
    status, cap, active, reserved, queue = s
    for u in USERS:
        if status == "open" and u not in active:
            if u in reserved or len(active) + len(reserved) < cap:
                yield (
                    "acquire",
                    (status, cap, active | {u}, reserved - {u}, tuple(x for x in queue if x != u)),
                )
            elif u not in reserved and u not in queue:
                yield "wait", (status, cap, active, reserved, queue + (u,))
        if u in active:
            yield "release/expire", promote((status, cap, active - {u}, reserved, queue))
        if u in reserved or u in queue:
            yield (
                "cancel/lapse",
                promote((status, cap, active, reserved - {u}, tuple(x for x in queue if x != u))),
            )
    for c in (1, 2):
        if c >= len(active) + len(reserved):
            yield "capacity", promote((status, c, active, reserved, queue))
    if status == "open":
        yield "pause", ("paused", cap, frozenset(), frozenset(), ())
        yield "license-expire", ("expired", cap, frozenset(), frozenset(), ())
    if status == "paused":
        yield "resume", ("open", cap, active, reserved, queue)
    if status in ("pending", "expired"):
        yield "activate/update", ("open", cap, active, reserved, queue)


def safe(s):
    status, cap, a, r, q = s
    return (
        len(a) + len(r) <= cap
        and not a & r
        and not (a | r) & set(q)
        and len(set(q)) == len(q)
        and (status == "open" or not (a or r or q))
        and (not q or len(a) + len(r) == cap)
    )


initial = ("pending", 1, frozenset(), frozenset(), ())
seen = {initial}
pending = deque([initial])
edges = 0
while pending:
    state = pending.popleft()
    assert safe(state), state
    for action, next_state in successors(state):
        assert safe(next_state), (state, action, next_state)
        edges += 1
        if next_state not in seen:
            seen.add(next_state)
            pending.append(next_state)
print("states", len(seen), "transitions", edges, "violations 0")
```

本模型于 2026-12-25 使用 Python 3.11 实际运行，输出如下。

```text
states 68 transitions 470 violations 0
```

470 为遍历的带动作边（含自环及不同动作可到同一状态）；68 为从初始状态可达的去重状态。该有限模型检查覆盖容量、开放集合互斥、队列唯一、非 open 规范化空态及有待预留人时满占用。它不证明任意规模系统所有实现细节；模型省略会话、实际截止时刻、账号停用和通知内容，并把到期、释放和部分超时动作合并。代码级并发、时间边界、所有权、回滚测试与之互补。

## 10.6 运行期故障管理（Sommerville Ch. 8.3）

| 故障 | 策略 | 实现与验证 |
| --- | --- | --- |
| 非法输入、满额、许可到期 | Reject，明确反馈并阻止授权 | 表单、策略、Refusal、角色守卫；边界及满额测试 |
| SQLite 插入失败 | Safe fail，整个业务事务回滚 | `test_roll_back_on_storage_error` 模拟插入异常，原预留保留 |
| 服务意外终止 | Recover，SQLite 持久化及启动同步 | 真实服务重启测试；保存同一数据目录和签名密钥后继续会话 |
| 后台锁冲突 | Retry，下一轮复核 | `run.tick` 捕获 OperationalError 通用警告并重试；前台超时友好处理列入 QA-02 |
| 网络/阅读校验异常 | Fail closed，停止展示当前阅读正文 UI | 客户端定期复核失败时 `lock(true)`；新请求服务端校验；浏览器人工验收待记录 |
| 通知写入错误 | 保持同库内部事务原子性 | 站内 Notice 与状态变更同事务；若未来接入外部服务，需要可靠事件记录和重试机制 |

**依据** Pressman, 7th ed., Ch. 21；Sommerville, 2019, Ch. 8.3；[课程对齐表](https://github.com/fswarisdar/BJUT_TFSE/blob/main/ProjectTemplate/LectureProjectAlignment.md)、[策略](../desk/policy.py)、[事务服务](../desk/services.py)、[并发和回滚测试](../tests/test_seat_policy.py)。
