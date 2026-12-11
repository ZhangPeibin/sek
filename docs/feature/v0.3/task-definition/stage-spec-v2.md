# SEK Workflow — Stage Boundary Specification

**Version:** 2.0
**Status:** Proposed
**Date:** 2026-12-10
**Supersedes:** `stage-spec.md` (v1.0)
**Decisions:** `discussion.md`

v1.0 定义了三个 Stage，同时把 Code Plan 当作 Stage 2 的输入，却没有 Stage 产出它。v2.0 按已经确认的五阶段模型重写，并把已经定下的决策写进契约。

---

## 1. 模型

```text
Requirement
    │  requirement-brief.md
    ▼
Code Planning
    │  code-plan.md（Feature DAG + Global Constraints）
    ▼
Spec Definition
    │  specs/F001.md, specs/F002.md ...
    ▼
Ticket Breakdown
    │  tickets/T001.md ...
    ▼
Consistency Check
    │  reports/consistency-report.md
    ▼
Development Ready
```

- 前四段纵向构建：每一段消费上一段的产物，产出下一段需要的内容。
- 第五段横向验证：读取全部产物，检查链条是否闭环，不再向下拆解。
- 因此 Consistency Check 是独立 Stage，不是 Ticket Breakdown 的收尾。

Feature DAG 在 Code Planning 产生，Ticket DAG 在 Ticket Breakdown 产生。Spec 是 Feature 的详细行为契约。

---

## 2. 工作区

一个需求一个工作区。

```text
.sek/planning/<requirement-slug>/
├── requirement-brief.md
├── code-plan.md
├── specs/
│   ├── F001-<slug>.md
│   └── F002-<slug>.md
├── tickets/
│   ├── T001-<slug>.md
│   └── T002-<slug>.md
├── reports/
│   └── consistency-report.md
└── metadata/
    └── workflow.yaml
```

- `<requirement-slug>` 由需求名生成，kebab-case，创建时声明。
- Feature 和 Ticket 编号在工作区内从 `F001`、`T001` 开始，不跨工作区。
- 第二个需求创建第二个目录，不覆盖第一个。

---

## 3. Stage 契约字段

每个 Stage 必须给出以下字段。

| Field | Description |
|---|---|
| ID | Stage 唯一标识 |
| Goal | 阶段需要解决什么问题 |
| Input Contract | 接受什么标准化输入 |
| Execution Scope | 负责什么工作 |
| Constraints | 职责边界和禁止事项 |
| Skills | 可以使用哪些 Skill |
| Output Contract | 必须交付什么产物 |
| Quality Criteria | 如何判断产物质量 |
| Handoff Criteria | 满足什么条件才能交给下一段 |
| Human Gate | 用户在哪一步批准 |

Stage 定义契约，Skill 定义执行方法，Workflow 定义流转，Artifact 定义交接内容。四者职责不重叠。

---

## 4. Stage 1 — Requirement

### 4.1 Goal

**What & Why**

理解用户真正想解决的问题，把模糊输入变成结构化、可确认的 Requirement Brief。

### 4.2 Input Contract

- 用户自然语言描述。
- PRD / Markdown / 已有需求文档。
- 相关项目背景。

### 4.3 Execution Scope

1. 理解业务目标。
2. 识别要解决的问题。
3. 提取 Functional Requirements。
4. 识别 Business Constraints。
5. 识别 Actors 和 Desired Outcomes。
6. 记录已经确认的业务决定。
7. 发现歧义和冲突。
8. 向用户提出必要的澄清问题。
9. 记录尚未解决的问题。

访谈规则沿用 `requirements-analysis`：一次只问一个决策，先给建议和理由，能从仓库读到的事实不要问用户。

### 4.4 Constraints

不负责设计系统行为，不负责状态机、API、数据库、并发方案。这些属于后续阶段。

不得把假设写成已确认需求。

### 4.5 Output Contract

**Artifact:** `requirement-brief.md`

```markdown
# Requirement REQ-001: <title>

## Problem

## Business Goal

## Actors

## Known Requirements

## Business Constraints

## Confirmed Decisions

## Assumptions

## Open Questions

## Acceptance Expectations
```

- `Confirmed Decisions`：用户明确确认过的决定。
- `Assumptions`：Agent 推导出来、尚未确认的内容，必须留在这里，不能混进 Known Requirements。
- `Acceptance Expectations`：业务层面的预期结果，供 Stage 3 展开成验收标准。

### 4.6 Quality Criteria

- 覆盖用户原始需求。
- 业务目标准确。
- 重要业务约束已记录。
- 事实和假设分开。
- 关键歧义已识别。
- 没有未经确认的业务决定被写成事实。

### 4.7 Handoff Criteria

1. 核心业务目标明确。
2. 关键需求已提取。
3. 重要业务约束已记录。
4. 关键歧义已解决，或被明确标为 Open Question。
5. Requirement Brief 结构完整。
6. 满足当前模式的审核要求。

未解决的问题可以交接，但必须留在 `Open Questions`，由 Stage 2 判断是否影响 Feature 划分。

### 4.8 Human Gate

- **Strict**：Requirement Brief 必须经用户批准。
- **Adaptive**：目标明确后可以继续；涉及业务行为的未确认决策必须问；最终仍需在 Stage 5 批准。

---

## 5. Stage 2 — Code Planning

### 5.1 Goal

**How to Split**

把需求拆成 Feature 级的任务图。相当于人做开发时的第一步：产品说完需求，开发画出要做哪几块、先后顺序。

### 5.2 Input Contract

- `requirement-brief.md`。
- 项目结构、技术栈、现有模块。
- `team/` 和 `tech/` 的 Engineering Rules。
- 已有架构文档和 ADR。

### 5.3 Execution Scope

1. 把需求拆成 Feature。
2. 为每个 Feature 写一句话边界。
3. 识别 Feature 之间的依赖，形成 DAG。
4. 确定建议实施顺序。
5. 记录跨 Feature 的全局约束（来自 Rules 和现有架构）。
6. 记录拆分过程中发现的未决问题。

### 5.4 Constraints

- 按业务能力拆分，不按文件、表、技术层或投递渠道机械拆分。
- 同一 actor、同一 outcome、不同投递渠道，是一个 Feature；凭证、规则、错误或安全处理不同，才是不同 Feature。
- 一个简单需求允许只有一个 Feature。
- 不写 Feature 内部行为，那是 Stage 3。
- 不拆 Ticket，那是 Stage 4。
- 不写代码，不做具体技术选型。

### 5.5 Output Contract

**Artifact:** `code-plan.md`

```markdown
# Code Plan: <requirement title>

## Goal

## Feature List

| ID | Feature | Boundary | Independent Value |
|---|---|---|---|
| F001 | 手机号登录 | 只用手机号 + 验证码登录 | 用户可完成手机号登录 |
| F002 | 邮箱登录 | 只用邮箱 + 密码登录 | 用户可完成邮箱登录 |

## Split Rationale

- **F001**：和 F002 分开，因为凭证、错误路径和安全规则不同。
- **F002**：和 F001 共用会话，但输入、错误和限流不同。

## Feature Dependencies

F001 ──> F003
F002 ──> F003

## Suggested Order

## Global Constraints

## Open Questions
```

- `Boundary` 一句话说明这个 Feature 管什么、不管什么，防止后面 Spec 重叠。
- `Split Rationale` 每个 Feature 一行，写清它和邻居差在 actor、outcome 还是行为契约。
- `Feature Dependencies` 必须是 DAG；有环时停在 Stage 2，不进入下一段。
- `Global Constraints` 只写跨 Feature 的工程约束，例如必须复用现有会话模块。具体实现留给 Spec 和 Ticket。

### 5.6 Quality Criteria

- 每条 Known Requirement 都落到至少一个 Feature。
- 没有找不到来源需求的 Feature。
- 每个 Feature 有一行拆分理由。
- Feature 边界互不重叠。
- 依赖关系完整且无环。
- 实施顺序与依赖一致。
- 全局约束都能指出来源（哪条 Rule 或哪个现有模块）。

### 5.7 Handoff Criteria

1. Feature 列表完整。
2. 每个 Feature 有一句话边界。
3. 依赖构成 DAG，没有环。
4. 实施顺序给出。
5. 全局约束已记录。
6. 与 Requirement Brief 无冲突。

### 5.8 Human Gate

- **Strict**：用户确认 Feature 划分和依赖图。
- **Adaptive**：单 Feature 需求可以把本阶段并入 Stage 1；出现第二个 Feature 时必须停下来让用户确认，或升级为 Strict。

---

## 6. Stage 3 — Spec Definition

### 6.1 Goal

**What Exactly**

为 Code Plan 中的每个 Feature 写一份 Spec，定义系统应该表现出什么行为。

**One Feature = One Spec。**

### 6.2 Input Contract

- `code-plan.md` 中的 Feature 列表和边界。
- `requirement-brief.md`。
- 项目上下文、相关 Rules、领域词汇、ADR。

### 6.3 Execution Scope

1. 写 Feature 的目标和范围。
2. 定义 Functional Behavior。
3. 定义 Business Rules。
4. 定义 State Transitions（适用时）。
5. 定义 Error Handling。
6. 分析 Edge Cases。
7. 定义可验证的 Acceptance Criteria。
8. 画出测试接缝，与用户确认后记录（沿用 `to-spec` 的 Testing Decisions）。
9. 标注与其他 Feature 的依赖。
10. 记录未决问题。

### 6.4 Constraints

- 行为不明确的业务决策必须问，不能自行选择。
- 不写具体文件路径和代码片段，很容易过期。例外：原型里已经确定的状态机、schema、类型定义，可以内联片段并注明来源。
- 不做数据库实现、API 技术设计、Ticket 拆分、TDD 执行。
- 不引入 Code Plan 之外的 Feature。

### 6.5 Output Contract

**Artifact:** `specs/F00N-<slug>.md`

```markdown
# Feature Spec F001: <name>

## Problem

## Goal

## Scope

## Out of Scope

## User Stories

## Functional Requirements

## Business Rules

## State Transitions

## Error Handling

## Edge Cases

## Acceptance Criteria

## Testing Decisions

## Dependencies

## Open Questions
```

- `Acceptance Criteria` 写可观察的结果，不写"新增了哪个组件"。
- 验收标准必须编号（AC-01、AC-02），供 Ticket 追溯和一致性检查引用。
- `Testing Decisions` 记录与用户确认过的测试接缝，供 Stage 4 和后续实现复用。
- `Dependencies` 指 Feature 级依赖，来自 Code Plan。

### 6.6 Quality Criteria

- 覆盖对应 Feature 的全部需求。
- 用户故事和验收标准可验证。
- 业务规则都已经确认。
- 状态转换完整（适用时）。
- 异常和边界有定义。
- Scope 和 Out of Scope 明确。
- 没有互相矛盾的行为。
- 没有文件路径和代码片段。
- 没有超出 Code Plan 的 Feature 范围。

### 6.7 Handoff Criteria

1. Feature 边界明确。
2. 行为定义完整。
3. 重要业务规则已确认。
4. Acceptance Criteria 可验证。
5. 关键冲突已解决，或被标为 Open Question。
6. 与 Requirement Brief 和 Code Plan 一致。
7. 满足当前模式的审核要求。

### 6.8 Human Gate

- **Strict**：每份 Spec 单独批准，改一份不重批其他份。
- **Adaptive**：可以连续写多份；涉及业务行为或业务规则的未确认决策必须问；最终仍需通过 Stage 5。

---

## 7. Stage 4 — Ticket Breakdown

### 7.1 Goal

**How to Build**

把每份已批准的 Spec 拆成可独立执行、可演示、可验证的开发任务。

### 7.2 Input Contract

- 已批准的 Specs。
- `code-plan.md`。
- 项目上下文和现有代码。
- Engineering Rules。
- 技术约束。

### 7.3 Execution Scope

1. 为每份 Spec 拆 Ticket。
2. 每个 Ticket 是一条纵向切片，穿过所有需要的层。
3. 定义 Blocked by 依赖。
4. 确定执行顺序。
5. 把每条 User Story 和 Acceptance Criterion 映射到 Ticket，未覆盖的当场标出。
6. 提出实现指导和测试策略。
7. 需要时先做 prefactor。

### 7.4 Constraints

- 不能通过 Ticket 改变已批准的业务行为。发现 Spec 不可实现或遗漏，提 Change Proposal 回 Stage 3。
- Ticket 是最小可独立验证的交付单位，不是最小代码单位；它可以跨文件、模块或层。
- 不写具体文件路径和代码片段，规则同 Stage 3。
- 依赖只写 Blocked by，不区分 Required / Optional。不挡人的关系不是依赖。
- 宽范围重构（一次机械改动波及全仓库）不硬塞成纵向切片，按 expand-contract 拆成一组 Ticket。

写票之前先过合并测试：

- 两张票不能各自独立验证，合并。
- 两张票总是一起改，合并。
- 一张只改这层、另一张只改另一层，它们是一个纵向切片。
- prefactor 票只有在它阻塞一条已命名的 AC、且合并会混入两个关注点时才单独存在；票里写出那条 AC。

还有三条：

- 测试跟行为票一起交付。单独的 testing 票只用于跨切面验证、契约矩阵或 legacy 覆盖，并写明它验证哪些 AC。
- 复用项目已有的可运行系统。只有新系统或新的可部署组件才建 walking skeleton；存量系统里的新 Feature 从 tracer bullet 开始。
- 一条 AC 跨多张票时，指定一张票或一项集成检查负责端到端验证它。没有验证归属的覆盖不算覆盖。

### 7.5 Output Contract

**Artifact:** `tickets/T00N-<slug>.md`

```markdown
# T001 — <title>

## Parent Feature

F001 - <name>

**Type:** feature | foundation | integration | refactor | migration | testing

## What to Build

端到端行为，从用户视角描述这张票做完之后能做什么。

## Why This Is a Separate Ticket

一句话：它交付了什么，邻居票吞不掉，否则会混入两个关注点或失去独立验证。

## Scope

## Out of Scope

## Requirements

引用的 Spec 条目和 Acceptance Criteria 编号。

## Blocked by

- T000 / 无，可立即开始

## Implementation Guidance

## Testing Strategy

## Acceptance Criteria

## Completion Criteria
```

#### 纵向切片的判断标准

- 穿过这条路径需要的所有层，不是只改一层。
- 做完可以单独演示或验证。
- 一个干净的上下文窗口能做完。
- prefactor 先做。

#### 合并测试

- 不能各自独立验证，合并。
- 总是一起改，合并。
- 各改一层，合成一个纵向切片。
- prefactor 只在阻塞已命名 AC 且合并会混入两个关注点时单独存在。

例：手机号登录。

- 按层拆（不采用）：T001 发码接口、T002 校验逻辑、T003 登录接口。每张单独都跑不起来。
- 纵向切片（采用）：T001 打通手机号 + 验证码登录整条路径，包含发码、校验、登录和测试。做完可以真的登录一次。

### 7.6 Quality Criteria

- 每条 User Story 和 Acceptance Criterion 都有 Ticket 覆盖，或有明确的不做说明。
- 每张票有票型，并有一行“为什么必须单独存在”。
- 没有违反合并测试的票：不能独立验证、总是一起改、各改一层。
- prefactor 票写明它阻塞哪条 AC。
- 单独的 testing、migration 或 foundation 票写明为什么不能和行为票一起交付。
- 每张票是纵向切片，可演示，规模可控。
- Blocked by 完整且正确。
- 没有循环依赖。
- Ticket 不超出父 Spec 范围。
- Ticket 的 Acceptance Criteria 与 Spec 一致。
- 测试策略能验证对应行为。

### 7.7 Handoff Criteria

1. 所有 Feature 都有 Ticket。
2. Spec 的重要要求都有对应 Ticket 或明确处理方式。
3. 依赖构成 DAG，没有环。
4. Acceptance Criteria 与 Spec 一致。
5. 没有未经批准的业务变更。
6. 一致性检查无阻断项。
7. 用户最终批准。

### 7.8 Human Gate

- **Strict**：拆完后用户确认粒度、Blocked by 和执行边界；Stage 5 后再次批准。
- **Adaptive**：可以连续拆；影响范围、依赖或业务行为的问题必须问；最终仍需批准。

---

## 8. Stage 5 — Consistency Check

### 8.1 Goal

**Does It Close**

横向验证整条设计链，确认没有遗漏、冲突、重复和越界。

### 8.2 Input Contract

`requirement-brief.md`、`code-plan.md`、全部 `specs/`、全部 `tickets/`。

### 8.3 Execution Scope

检查：

1. Requirement 是否被 Code Plan 完整覆盖。
2. Code Plan 是否引入未经确认的需求。
3. 每个 Feature 是否都有 Spec。
4. Spec 是否覆盖 Feature 的需求。
5. Ticket 是否完整实现 Spec。
6. Ticket 是否超出 Spec 范围。
7. 依赖关系是否完整。
8. 是否存在循环依赖。
9. 是否存在未解决的关键问题。
10. 验收标准是否前后一致。

**执行方式：对抗式评审。**

- 2-3 个独立 reviewer，各自只读产物，不读其他 reviewer 的结论。
- 每个 reviewer 一个攻击角度：覆盖（Requirement → Plan → Spec → Ticket）、矛盾（Spec 之间、AC 与 Ticket 之间）、越界（Ticket 超出 Spec、约束不可行）。
- 独立性来自干净的上下文，不来自并发。host 不支持子 Agent 时，顺序跑多遍，每遍重新读取产物。
- 一个 synthesizer 角色合并、去重、按规则定级，并写报告。
- 只有 Stage 5 可以起多个 reviewer。前四段仍然是一个 Agent。

完整的角色、独立性规则、两轮评审、finding 结构、报告格式和 host 降级方式，见 [`consistency-review-workflow.md`](consistency-review-workflow.md)。

### 8.4 Output Contract

**Artifact:** `reports/consistency-report.md`

```markdown
# Consistency Report

## Summary

## Findings

### C-01 [blocking] <title>

- Location:
- Evidence:
- Affected artifacts:
- Suggested fix:

### C-02 [advisory] <title>

...

## Coverage

| Requirement | Feature | Spec | Tickets |
|---|---|---|---|

## Result
```

每条 finding 必须带位置和证据，不给总分。

### 8.5 Severity

- **blocking**：结构问题。缺 Feature、缺 Spec、缺 Ticket、断链、循环依赖、Ticket 越界、Requirement 未被覆盖。
- **advisory**：判断问题。措辞不清、边界待定、非功能细节缺失。

级别由检查规则决定，不由 Agent 自行判断。

阻断项必须修完并重检，才能进入 Development Ready。advisory 项可以带着批准，但必须在报告里记为 known open，并写清由谁在什么时候处理。

### 8.6 Handoff Criteria

1. 没有 blocking finding。
2. 所有 advisory finding 都有用户决定记录。
3. 报告已由用户批准。

### 8.7 Human Gate

用户批准报告后才进入 Development Ready。

---

## 9. 批准记录

批准在对话中完成，用户不执行命令。

批准写入 `metadata/workflow.yaml`，由三部分组成：

- `approvals`：批准条目。每条有 `id`、`stage`、`status`、`artifacts`（路径 + sha256）、`approved_at`、`said`。
- `stages`：每个阶段的摘要，指向当前有效的条目。一个用 `approval_id`，多个用 `approval_ids`。
- `invalidated_by`：失效原因，写在 `status: invalidated` 的条目上。

```yaml
stages:
  requirement:
    status: approved
    artifacts: [requirement-brief.md]
    approval_id: A001
  spec-definition:
    status: approved
    artifacts: [specs/F001-phone-login.md, specs/F002-email-login.md]
    approval_ids: [A002, A003]

approvals:
  - id: A001
    stage: requirement
    status: approved
    artifacts:
      - artifact: requirement-brief.md
        sha256: 201b12...
    approved_at: 2026-12-10T09:05:00+08:00
    said: "需求没问题，可以继续。"
```

规则：

- 一次用户确认产生一条批准条目，即使它覆盖多个文件。
- Adaptive 的 Requirement + Code Plan 合并批准是一条条目，带两个 artifact。
- 文件之后被改动，摘要对不上，条目改为 `status: invalidated`，`invalidated_by` 写明原因，对应 Stage 回到待批准。
- 失效条目保留在历史里，不删除。
- 这保证"批准的是哪一版"和"批准后没被改"。
- 它不保证"批准确实是用户本人做的"。要更强保证，改用用户自己提交的 commit（B2）。

---

## 10. Strict 与 Adaptive

两种模式共享同一套 Stage 契约，差别只在执行和审核策略。

| Capability | Strict | Adaptive |
|---|---|---|
| Stage 定义 | 共享 | 共享 |
| Input / Output / Quality | 必须满足 | 必须满足 |
| Stage 顺序 | 固定 | 可调整 |
| 阶段合并 | 不允许 | 有明确条件时允许 |
| 人工审核 | 每阶段 | 关键决策 + 最终批准 |
| 产物一致性 | 必须 | 必须 |

Adaptive 的合并与跳过条件：

- 单 Feature 需求：Stage 2 可并入 Stage 1，Code Plan 退化成一行 Feature。
- Stage 1、Stage 3 的 Spec、Stage 5 的批准不可跳过。
- Stage 4 不可跳过，最少产出 1 张 Ticket。
- 拆分时发现第二个 Feature，停下来确认，或升级为 Strict。

两种模式都不能降低产物质量。

---

## 11. 变更与局部重跑

已批准的产物不得被静默修改。

发现以下情况时提出 Change Proposal：需求不全、业务规则冲突、方案不可行、出现新边界、验收标准不合理。

Change Proposal 说明：

1. 修改原因。
2. 修改内容。
3. 影响的 Requirement、Feature、Spec、Ticket。
4. 依赖关系是否变化。
5. 哪些批准因此失效。

用户确认后，只重跑受影响的 Stage，不要求全部从头执行。批准记录按摘要自动失效，可以准确判断哪些产物需要重新确认。

---

## 12. 决策权

| Type | Description | Agent Behavior |
|---|---|---|
| Confirmed Facts | 用户或权威文档已确认 | 直接使用 |
| Derived Information | 从已有信息推导 | 可以提出，必须标注依据 |
| Unconfirmed Decisions | 尚未确认的业务决策 | 必须问用户，不得自行决定 |

Agent 不得：

- 把假设写成已确认需求。
- 把技术偏好当成业务规则。
- 擅自改变已批准的行为。
- 为了推进流程隐藏未决问题。
- 在 Ticket 里引入未经批准的新业务需求。

---

## 13. Development Ready

满足全部条件才算：

1. 五个 Stage 都已完成。
2. 每份 Spec 都有批准记录，且摘要未失效。
3. 一致性报告没有 blocking finding。
4. advisory finding 都有记录和决定。
5. 用户批准一致性报告。

之后交给 Coding Workflow 执行。交接内容：`code-plan.md`、Specs、Tickets 和它们的 Blocked by 关系。全部是项目内的 Markdown 文件，不依赖任何外部系统。

更细的交接格式，等 v0.4 的 Coding Workflow 定义后再对齐。

---

## 14. 待定项

以下内容本次没有定，不阻塞 Stage 定义的评审：

- 每个 reviewer 内部如何执行检查：确定性检查、模型判断，还是两者结合。
- `metadata/workflow.yaml` 的具体 schema。已定的是每个产物一行状态加批准摘要，字段格式待定。
- 与 v0.4 Coding Workflow 的交接细节。
- 本仓库是否自己使用这套流程（dogfooding）。
