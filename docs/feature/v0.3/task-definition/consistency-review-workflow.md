# Consistency Review — Sub-workflow Definition

**Version:** 0.1
**Status:** Proposed, for review
**Date:** 2026-12-10
**Parent:** `stage-spec-v2.md` §8 (Stage 5 — Consistency Check)

本文定义 Stage 5 调用的 sub-workflow：用多个独立 reviewer 以对抗方式检查整条设计链。

它不是顶层 workflow。用户不单独启动它，也没有独立的状态文件。它由 Stage 5 调用，产物是一份报告。

---

## 1. 目标

在 Development Ready 之前，用多个互相独立的视角检查：

```text
Requirement → Code Plan → Specs → Tickets
```

检查是否存在遗漏、矛盾、越界、依赖错误和不可行约束，并把结果写成可审批的报告。

它不修改任何产物，不做业务决定，不写代码。发现问题只报告和分级，修复由对应 Stage 完成。

---

## 2. 输入

只读以下产物，不读对话历史，不读其他 reviewer 的结论：

- `requirement-brief.md`
- `code-plan.md`
- `specs/**`
- `tickets/**`

Reviewer 看不到作者当时的推理过程，也看不到 Stage 1-4 的对话。这是独立性的一部分：reviewer 只能根据产物本身判断，和第一次读到这些文档的人一样。

不提供：Stage 1-4 的对话记录、Agent 的中间推理、其他 reviewer 的 findings。

---

## 3. 角色

### R1 — Coverage Reviewer

攻击角度：**有没有断链。**

- 每条 Known Requirement 是否落到至少一个 Feature。
- 每个 Feature 是否有且只有一份 Spec。
- 每条 User Story 和 Acceptance Criterion 是否落到至少一张 Ticket，或有明确的“本次不做”。
- 每张 Ticket 是否都能找到父 Feature 和父 Spec。
- 是否存在没有来源的 Feature、Spec 或 Ticket（反向孤儿）。

### R2 — Contradiction Reviewer

攻击角度：**有没有互相打架。**

- 两份 Spec 对同一行为给出不同定义（例如锁定时间一份写 5 分钟、一份写 15 分钟）。
- Spec 的 Acceptance Criteria 与 Ticket 的 Acceptance Criteria 不一致。
- Spec 的业务规则与 Requirement Brief 的 Confirmed Decisions 冲突。
- Code Plan 的 Global Constraints 与 Spec 行为冲突。
- 同一个词在两个地方含义不同（例如“重复领取”的定义）。

### R3 — Scope and Feasibility Reviewer

攻击角度：**有没有越界或根本做不到。**

- Ticket 实现了 Spec 没要求的行为。
- Spec 超出了 Code Plan 给它的 Feature 边界。
- Blocked by 关系错误：缺 blocker、多 blocker、成环、某张票永远无法开始。
- 约束导致 Spec 不可行（依赖不存在的服务、与现有架构冲突）。
- 切片粒度失控：一张票跨多个 Feature，或一张票单独无法演示。

### S — Synthesizer

不参与第一轮审查，只做：

1. 合并重复 finding。
2. 按规则定级。
3. 给 blocking 候选分配 challenge。
4. 写报告。
5. 记录评审方式和独立性等级。

Synthesizer 不修改产物，也不替用户决定 advisory 项。

---

## 4. 独立性规则

1. R1、R2、R3 各自使用干净的上下文，只读第 2 节的输入。
2. 第一轮三人互相看不到对方的 findings。
3. 独立性来自干净上下文，不来自并发。三者可以并行，也可以顺序执行。
4. 每轮开始前记录执行方式：
   - `subagents`：host 支持子 Agent，并行或独立上下文。
   - `sequential`：顺序执行，每遍重新读取产物，不复用上下文。
   - `degraded`：host 只有一个上下文，无法隔离。此时必须标注“独立性已降级”，报告不能声称独立评审。
5. Reviewer 不得引用“我刚才看到”的内容。它只能引用产物里的原文和位置。

---

## 5. 执行流程

```text
Stage 5 start
    │
    ├─ 0. 清点输入（产物是否齐全）
    │
    ├─ 1. 独立审查
    │      R1 coverage  ─┐
    │      R2 contradiction ├─> findings (互不可见)
    │      R3 scope      ─┘
    │
    ├─ 2. 合并与去重（S）
    │
    ├─ 3. 对抗复核
    │      每个 blocking 候选由另一个 reviewer 复核：
    │      confirm / refute / dispute，必须带证据
    │
    ├─ 4. 定级与写报告（S）
    │
    └─ 5. 用户批准报告
```

### Step 0 — 清点输入

- 列出所有 Spec 和 Ticket，与 Code Plan 的 Feature 列表对照。
- 缺失的产物直接记为 blocking finding，不跳过。
- 输入全部缺失时终止评审，报告写“无法评审”，不能返回 PASS。

### Step 1 — 独立审查

- 每位 reviewer 输出 findings，字段见第 6 节。
- 输出必须包含覆盖矩阵（R1）或检查清单（R2、R3），即使没有发现问题，也要证明检查过。
- 不允许只返回“没发现问题”。

### Step 2 — 合并与去重

- 按“位置 + 主张”合并，不按措辞相似度。
- 同一问题被两人独立发现时，记录为一条，注明两个来源，可信度提高。
- 合并后给每条 finding 一个稳定编号 `C-xxx`。

### Step 3 — 对抗复核

- 只复核 blocking 候选，控制成本。
- 每条候选分配给一个没有提出它的 reviewer。
- 复核者只读产物原文和该条 finding，输出三种结论之一：
  - `confirm`：证据成立。
  - `refute`：证据不成立，说明为什么。
  - `dispute`：无法判定，需要用户或更多信息。
- `refute` 的 finding 从报告中移除，但保留在附录取消原因。
- `dispute` 降为 advisory，交用户决定。

### Step 4 — 定级与写报告

- 按第 7 节的规则定级，不按 reviewer 的语气。
- 写报告，格式见第 8 节。

### Step 5 — 用户批准

- 报告经 B1 方式批准：记录 `reports/consistency-report.md` 的 sha256、时间、用户原话。
- 批准后文件被改，批准失效。

---

## 6. Finding 结构

```yaml
- id: C-001
  angle: coverage            # coverage | contradiction | scope
  severity: blocking         # blocking | advisory
  title: "AC-03 没有对应 Ticket"
  location: "specs/F003-cart.md#acceptance-criteria (AC-03)"
  evidence: >
    AC-03 要求“库存不足时提示并阻止下单”，
    tickets/ 下 11 张票没有任何一张引用 AC-03。
  refs: [REQ-001, F003, AC-03]
  affected: ["tickets/"]
  suggested_fix: "增加一张处理库存不足的 Ticket，或在 Spec 中把 AC-03 标为 out of scope。"
  confidence: high           # high | medium | low
  challenge: confirmed       # pending | confirmed | refuted | disputed
  sources: [coverage]        # 独立发现该问题的 reviewer
```

要求：

- `location` 必须能定位到文件和章节（或 AC 编号）。
- `evidence` 引用原文，不写“感觉”“可能”。
- `suggested_fix` 是建议，不是自动修改。

---

## 7. 定级规则

| 情况 | 级别 |
|---|---|
| 缺 Feature、缺 Spec、缺 Ticket | blocking |
| Requirement 未被任何 Feature 覆盖 | blocking |
| AC 未被任何 Ticket 覆盖，且没有明确不做 | blocking |
| 两份 Spec 对同一行为定义冲突 | blocking |
| Blocked by 缺边、成环、无法开始 | blocking |
| Ticket 超出父 Spec 范围 | blocking |
| Spec 与 Global Constraints 冲突且无法同时满足 | blocking |
| 行为描述含糊、边界待定、非功能细节缺失 | advisory |
| 术语不一致但行为不冲突 | advisory |
| 切片偏大或偏小，但仍可执行 | advisory |

级别由规则决定。Reviewer 可以建议，最终由 Synthesizer 按表判定。

---

## 8. 报告

**Artifact:** `reports/consistency-report.md`

```markdown
# Consistency Report

## Run

- Requirement: REQ-001
- Artifacts: 1 brief, 1 plan, 4 specs, 11 tickets
- Reviewers: coverage, contradiction, scope
- Independence: subagents | sequential | degraded
- Challenge round: 3 findings

## Result

BLOCKED | PASS

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|
| REQ-001 | F001 phone-login | specs/F001 | T001, T002 |
| REQ-001 | F002 email-login | specs/F002 | T003 |

## Findings

### C-001 [blocking][confirmed] AC-03 has no ticket

- Angle: coverage
- Location: specs/F003-cart.md#acceptance-criteria (AC-03)
- Evidence: AC-03 要求“库存不足时提示并阻止下单”，tickets/ 下没有 Ticket 引用 AC-03。
- Affected: tickets/
- Suggested fix: 增加库存不足的 Ticket，或把 AC-03 标为 out of scope。
- Challenge: confirmed by contradiction reviewer.

## Advisory and Known Open

| ID | Finding | Decision | Owner |
|---|---|---|---|
| C-004 | “重复领取”在两份 Spec 中措辞不同 | 用户确认按 F001 的定义 | 用户 |

## Refuted

| ID | Original claim | Reason |
|---|---|---|
| C-007 | F002 缺少错误处理 | 已在 §8 定义，reviewer 漏读 |
```

---

## 9. 退出与失败

### 通过条件

1. 没有 `blocking` 且 `confirmed` 的 finding。
2. 所有 `advisory` 都有用户决定记录。
3. 报告已批准。

### 失败处理

- Reviewer 超时或没有返回：本次评审不完整，不得 PASS，报告注明哪个角度缺失。
- 输入缺产物：记为 blocking，继续检查其余部分。
- 全部输入缺失：报告写“无法评审”。
- Reviewer 只返回“没发现问题”且没有覆盖矩阵：视为未完成。
- Challenge 阶段无法完成：blocking 候选保持 `pending`，不得 PASS。

---

## 10. 成本与边界

- 第一轮：3 次完整阅读。
- 复核轮：只读被分配的 finding 和对应位置，不重读全部产物。
- 一轮 fix 后只重跑受影响的角度，不要求三个 reviewer 全部重来。
- 不做：自动修复、自动改 Spec、决定业务规则、写代码、提交 PR。

---

## 11. Host 适配

| Host 能力 | 执行方式 | 报告标注 |
|---|---|---|
| 支持独立子 Agent | 三个 reviewer 使用干净上下文 | `subagents` |
| 支持新会话/新任务 | 顺序执行，每遍重新读取产物 | `sequential` |
| 只有一个上下文 | 单个 Agent 依次扮演三个角色 | `degraded`，不得声称独立评审 |

`degraded` 模式下仍然可以发现问题，但报告必须写明独立性不足，用户据此判断可信度。

---

## 12. 待定

- 每个 reviewer 的检查是确定性脚本、模型判断，还是两者结合。
- 是否需要对 advisory 也做对抗复核（当前只复核 blocking，控制成本）。
- `degraded` 模式下是否干脆不允许 Development Ready，或只允许 advisory 结论。
- 报告是否需要单独的文件名区分多次评审（例如 `consistency-report-002.md`）。
