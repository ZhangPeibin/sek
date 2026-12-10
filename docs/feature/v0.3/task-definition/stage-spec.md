# Task Definition Workflow - Stage Boundary Specification

**Received:** 2026-12-10
**Document:** SEK Workflow, Stage Boundary Specification v1.0 (Proposed)
**Note:** Stored as supplied, without edits. The requirement is in `requirement-source.md`, the design in `design-spec.md`, the analysis in `discussion.md`.

---

# SEK Workflow — Stage Boundary Specification

**Version:** 1.0
**Status:** Proposed
**Date:** 2026-12-10

---

## 1. Purpose

本文定义 SEK Task Definition Workflow 中各个 Stage 的职责边界、目标和交付契约。

核心原则：

**每个 Stage 都是一个具有明确目标、标准化输入、标准化输出和交接条件的工作单元。**

Stage 不只是执行步骤的集合，而是 Workflow 中不同工作阶段之间的交接契约（Handoff Contract）。

通过明确 Stage 边界，实现：

1. Quality Control：控制每个阶段的交付质量。
2. Responsibility Isolation：每个阶段只负责明确的工作目标。
3. Standardized Handoff：阶段之间通过标准化产物交接。
4. Human Control：用户可以在关键节点审核和批准。
5. Replaceability：阶段内部的执行方式可以改变，而不影响其他阶段。
6. Recoverability：某个阶段失败或需要重新执行时，不必重做整个 Workflow。

---

## 2. Core Design Principles

### 2.1 Stage Defines the Contract

Stage 定义：

- Goal：当前阶段需要解决什么问题。
- Input Contract：当前阶段接受什么输入。
- Output Contract：当前阶段必须交付什么。
- Constraints：执行过程中必须遵守什么约束。
- Quality Criteria：如何判断产物质量。
- Handoff Criteria：满足什么条件才能交给下一个阶段。

Stage 不负责规定所有内部执行细节。

### 2.2 Skill Defines the Execution

Skill 定义 Agent 如何完成具体工作。

例如：

```text
Stage: Requirement Discovery
    |
    ├── Skill: requirement-extraction
    ├── Skill: ambiguity-detection
    ├── Skill: requirement-clarification
    └── Skill: requirement-validation
```

一个 Stage 可以使用多个 Skills。

一个 Skill 也可以被多个 Stage 复用。

Skill 负责具体任务的执行方法，不负责决定 Workflow 是否可以进入下一个阶段。

### 2.3 Workflow Defines the Orchestration

Workflow 定义：

- Stage 的执行顺序。
- Stage 之间的依赖关系。
- 阶段流转条件。
- Strict / Adaptive 执行策略。
- Human Approval Gate。
- 失败、恢复和重新执行策略。

### 2.4 Artifact Defines the Handoff

Stage 之间通过标准化 Artifact 交接。

下一个 Stage 只依赖上一个 Stage 承诺交付的内容，不依赖其内部如何执行。

例如：

```text
Stage 1: Requirement Discovery
            |
            | Output: Requirement Brief
            v
Stage 2: Feature Specification
            |
            | Output: Feature Spec
            v
Stage 3: Ticket Decomposition
            |
            | Output: Development Tickets
            v
Development Ready
```

只要 Artifact Contract 保持兼容，Stage 内部的 Skills、执行顺序甚至 Coding Agent 都可以替换。

---

## 3. Stage Contract Structure

每个 Stage 必须具有以下标准定义。

| Field | Description |
|---|---|
| ID | Stage 唯一标识 |
| Name | Stage 名称 |
| Goal | 阶段需要实现的目标 |
| Input Contract | 阶段接收的标准化输入 |
| Execution Scope | 当前阶段负责的工作范围 |
| Constraints | 执行约束和职责边界 |
| Skills | 可以使用的 Skills |
| Output Contract | 必须交付的标准化产物 |
| Quality Criteria | 产物质量检查标准 |
| Handoff Criteria | 允许交接的条件 |
| Human Gate | 是否需要用户批准 |

其中：

- Goal 定义为什么存在这个 Stage。
- Input Contract 定义它依赖什么。
- Execution Scope 定义它负责什么。
- Output Contract 定义它承诺交付什么。
- Quality Criteria 定义如何检查质量。
- Handoff Criteria 定义是否允许进入下一阶段。

---

## 4. Stage Definitions

Task Definition Workflow 的核心分为三个主要阶段。

```text
User Requirement
       |
       v
+----------------------------+
| Stage 1                    |
| Requirement Discovery      |
|                            |
| What & Why                 |
+----------------------------+
       |
       | Requirement Brief
       v
+----------------------------+
| Stage 2                    |
| Feature Specification     |
|                            |
| What Exactly               |
+----------------------------+
       |
       | Feature Specs
       v
+----------------------------+
| Stage 3                    |
| Ticket Decomposition      |
|                            |
| How to Implement           |
+----------------------------+
       |
       | Development Tickets
       v
 Development Ready
```

---

## 5. Stage 1 — Requirement Discovery

### 5.1 Goal

**What & Why**

理解用户真正想解决的问题，明确业务目标、需求意图、已知事实和业务约束。

将模糊的自然语言需求转化为结构化、可确认的 Requirement Brief。

### 5.2 Input Contract

支持：

- 用户自然语言描述。
- PRD。
- Markdown 文档。
- 已有业务需求文档。
- 相关项目背景资料。

### 5.3 Execution Scope

Stage 1 负责：

1. 理解用户的业务目标。
2. 识别需要解决的问题。
3. 提取 Functional Requirements。
4. 识别 Business Constraints。
5. 识别 Actors。
6. 识别 Desired Outcomes。
7. 记录已经明确的业务决定。
8. 发现需求歧义和冲突。
9. 向用户提出必要的澄清问题。
10. 记录尚未解决的问题。

### 5.4 Responsibility Boundary

Stage 1 负责确定：

- 用户想解决什么问题。
- 为什么需要这个功能。
- 谁会使用这个功能。
- 预期达到什么结果。
- 哪些业务规则已经明确。
- 哪些业务决策尚未确定。

Stage 1 不负责设计完整的系统行为。

不负责：

- 详细状态机设计。
- 完整异常处理策略。
- API 设计。
- 数据库设计。
- 并发处理方案。
- 具体技术实现方案。

这些内容由后续 Stage 负责。

### 5.5 Output Contract

**Artifact: Requirement Brief**

建议包含：

```yaml
requirement:
  id: REQ-001
  title: Claim Campaign Reward

  problem: >
    Users cannot safely claim campaign rewards.

  business_goal: >
    Allow eligible users to claim rewards safely and accurately.

  actors:
    - user
    - admin

  desired_outcomes:
    - Eligible users can claim rewards.
    - A user cannot claim the same reward repeatedly.

  known_requirements:
    - Users must satisfy eligibility conditions.

  business_constraints:
    - Each user can claim a reward only once.

  confirmed_decisions:
    - Duplicate claims are not allowed.

  assumptions: []

  open_questions:
    - Can administrators revoke issued rewards?

  acceptance_expectations:
    - Eligible users can successfully claim rewards.
    - Duplicate requests must not cause duplicate issuance.
```

说明：

- `known_requirements`：用户明确提出的需求。
- `business_constraints`：已经明确的业务约束。
- `confirmed_decisions`：已经得到用户确认的业务决定。
- `assumptions`：尚待确认的推导或假设。
- `open_questions`：尚未解决的问题。

### 5.6 Quality Criteria

检查：

- 是否覆盖用户原始需求。
- 是否准确理解业务目标。
- 是否识别重要业务约束。
- 是否区分事实和假设。
- 是否识别关键歧义。
- 是否存在未经用户确认的业务决定。

### 5.7 Handoff Criteria

允许进入 Stage 2 的条件：

1. 核心业务目标明确。
2. 关键需求已经提取。
3. 重要业务约束已经记录。
4. 关键歧义已经解决，或被明确标记。
5. Requirement Brief 结构完整。
6. 满足当前 Workflow Mode 的审核要求。

未解决的问题不一定阻止交接，但必须明确标记，并由 Stage 2 判断是否影响 Spec 的可靠性。

### 5.8 Human Gate

Strict：

- Requirement Brief 必须由用户审核和批准。

Adaptive：

- Agent 可以在明确需求后继续。
- 关键业务决策不明确时必须询问用户。
- 重要需求假设不能被当成已确认事实。

---

## 6. Stage 2 — Feature Specification

### 6.1 Goal

**What Exactly**

将 Requirement Brief 转化为完整、明确、可验证的 Feature Specification。

明确系统在不同业务场景下应该表现出什么行为。

### 6.2 Input Contract

主要输入：

- Requirement Brief。
- 已批准的 Code Plan（如适用）。
- 项目上下文。
- 相关 Engineering Rules。
- 已有架构和业务文档。

### 6.3 Execution Scope

Stage 2 负责：

1. 分析 Requirement Brief。
2. 将需求划分为合理的 Features。
3. 明确每个 Feature 的 Scope。
4. 定义 Functional Behavior。
5. 定义 Business Rules。
6. 定义 State Transitions（适用时）。
7. 定义 Error Handling。
8. 分析 Edge Cases。
9. 定义 Acceptance Criteria。
10. 识别需求缺失和业务规则冲突。
11. 向用户提出必要的业务问题。

### 6.4 Responsibility Boundary

Stage 2 负责定义：

- 系统应该如何表现。
- 用户执行操作后会发生什么。
- 不同状态下允许什么行为。
- 什么情况下操作成功或失败。
- 边界条件如何处理。
- 如何判断功能符合预期。

Stage 2 可以推导必要的行为边界，但不能擅自决定未经确认的业务规则。

例如：

Requirement Brief 中提到：

```text
A user cannot claim the same reward repeatedly.
```

Spec 阶段需要进一步定义：

- 什么情况下算作重复领取？
- 两个并发请求如何判定？
- 已经领取后再次请求返回什么结果？
- 领取失败是否允许重新尝试？

其中，技术实现可以在后续阶段确定，但业务行为需要在 Spec 中明确。

如果涉及未确认的业务决策，必须提出问题，而不是自行选择。

Stage 2 不负责：

- 具体数据库实现。
- 具体 API 技术设计。
- 代码修改。
- Ticket 的具体拆分。
- TDD 的执行过程。

### 6.5 Output Contract

**Artifact: Feature Spec**

基本结构：

```markdown
# Feature: Campaign Reward Claim

## 1. Goal

## 2. Scope

## 3. Out of Scope

## 4. User Stories

## 5. Functional Requirements

## 6. Business Rules

## 7. State Transitions

## 8. Error Handling

## 9. Edge Cases

## 10. Acceptance Criteria

## 11. Dependencies

## 12. Technical Constraints

## 13. Open Questions
```

核心关系：

**One Feature = One Spec**

每个 Feature 必须有一个主要 Spec。

### 6.6 Quality Criteria

检查：

- Spec 是否覆盖 Requirement Brief。
- 是否存在未经确认的业务规则。
- 功能行为是否明确。
- 状态和状态转换是否完整（适用时）。
- 异常行为是否有定义。
- Edge Cases 是否得到处理。
- Acceptance Criteria 是否可验证。
- Scope 和 Out of Scope 是否明确。
- 是否存在互相矛盾的行为定义。

### 6.7 Handoff Criteria

允许进入 Stage 3 的条件：

1. Feature 边界明确。
2. 业务行为定义完整。
3. 重要业务规则已经确认。
4. Acceptance Criteria 可验证。
5. 关键冲突已经解决。
6. Spec 与 Requirement Brief 保持一致。
7. 满足当前 Workflow Mode 的审核要求。

### 6.8 Human Gate

Strict：

- 每个 Feature Spec 完成后由用户审核。
- 用户批准后才能进入 Ticket Decomposition。

Adaptive：

- Agent 可以连续生成多个 Feature Specs。
- 涉及业务行为或业务规则的关键决策必须由用户确认。
- 最终 Spec 必须满足统一质量标准。

---

## 7. Stage 3 — Ticket Decomposition

### 7.1 Goal

**How to Implement**

将已经批准的 Feature Spec 拆分为可独立执行、可测试和可交付的开发任务。

### 7.2 Input Contract

主要输入：

- Approved Feature Specs。
- Code Plan。
- Project Context。
- Existing Codebase。
- Engineering Rules。
- Technical Constraints。

### 7.3 Execution Scope

Stage 3 负责：

1. 分析 Feature Spec。
2. 识别实现所需的开发工作。
3. 拆分合理的 Tickets。
4. 定义 Ticket 的执行范围。
5. 定义 Ticket 之间的依赖。
6. 确定建议执行顺序。
7. 提出技术实现指导。
8. 制定测试策略。
9. 根据任务性质提出 TDD 执行建议。

### 7.4 Responsibility Boundary

Stage 3 负责定义：

- 需要修改哪些模块。
- 需要完成哪些开发工作。
- Tickets 如何拆分。
- 哪些任务存在依赖。
- 如何验证实现结果。
- 适合采用什么测试策略。

Stage 3 可以提出技术方案，但不能通过 Ticket 擅自改变已批准的业务行为。

如果发现 Spec 不可实现或存在重要遗漏，必须提出变更请求，返回 Stage 2 处理。

### 7.5 Output Contract

**Artifact: Development Tickets**

建议结构：

```markdown
# T001 - Implement Reward Eligibility Check

## Parent Feature

F001 - Campaign Reward Claim

## Objective

Implement eligibility validation.

## Context

Relevant requirements and business rules.

## Scope

What this ticket should implement.

## Out of Scope

What this ticket must not implement.

## Requirements

Relevant Spec requirements.

## Dependencies

Other tickets required before execution.

## Implementation Guidance

Suggested technical approach.

## Testing Strategy

Suggested test cases and TDD approach.

## Acceptance Criteria

Conditions that must be satisfied.

## Completion Criteria

Conditions for considering this ticket complete.
```

核心关系：

**One Feature Spec = N Development Tickets**

### 7.6 Quality Criteria

检查：

- Spec 中的重要要求是否被覆盖。
- 是否存在遗漏的开发工作。
- Ticket Scope 是否明确。
- Ticket 是否超出 Spec 范围。
- 依赖关系是否完整。
- 是否存在循环依赖。
- Acceptance Criteria 是否与 Spec 一致。
- 测试策略是否能够验证相关行为。
- Ticket 是否足够独立，能够交给 Coding Agent 执行。

### 7.7 Handoff Criteria

允许进入 Development Ready 的条件：

1. 所有 Feature 都有对应 Tickets。
2. 重要 Spec Requirements 都有对应实现任务或明确处理方式。
3. Ticket 之间的依赖关系明确。
4. 不存在循环依赖。
5. Ticket 验收标准与 Spec 一致。
6. 没有未经批准的业务需求变化。
7. 最终一致性检查通过。
8. 满足用户最终审批要求。

### 7.8 Human Gate

Strict：

- Ticket Decomposition 完成后进行审核。
- 最终一致性检查后需要用户批准。

Adaptive：

- Agent 可以连续拆分 Tickets。
- 发现影响范围、依赖或业务行为的重大问题时必须请求确认。
- 最终 Development Ready 仍需要满足统一的批准要求。

---

## 8. Cross-Stage Decision Authority

所有 Stage 必须遵守统一的决策权原则。

Agent 不拥有替用户决定业务需求的权限。

将信息分成三类：

| Type | Description | Agent Behavior |
|---|---|---|
| Confirmed Facts | 已经由用户或权威文档确认的事实 | 可以直接使用 |
| Derived Information | 根据已有信息推导的结论 | 可以提出，必须标记推导依据 |
| Unconfirmed Decisions | 尚未确认的业务决策 | 必须询问用户，不得自行确定 |

### 8.1 No Silent Business Decisions

Agent 不得：

- 将假设写成已确认需求。
- 将技术偏好当成业务规则。
- 擅自改变已批准的业务行为。
- 为了让流程继续而隐藏未解决的问题。
- 在 Ticket 中引入未经批准的新业务需求。

### 8.2 Change Proposal

如果后续 Stage 发现前置产物存在问题：

1. 说明发现的问题。
2. 说明问题产生的原因。
3. 说明影响的 Requirement、Feature、Spec 或 Tickets。
4. 提出修改建议。
5. 等待用户确认必要的业务变更。
6. 更新受影响的 Artifact。
7. 重新执行相关质量检查。

不要求所有 Stage 无条件从头执行，只重新处理受影响的内容。

---

## 9. Workflow, Stage, Skill, Rules and Artifact

五个核心概念的职责必须明确区分。

| Concept | Responsibility |
|---|---|
| Workflow | 定义整体流程、阶段顺序和流转策略 |
| Stage | 定义阶段目标、边界和交接契约 |
| Skill | 定义具体工作如何执行 |
| Rules | 定义执行过程中必须遵守的规范 |
| Artifact | 定义阶段之间标准化交付的内容 |

整体关系：

```text
                    Workflow
                        |
          +-------------+-------------+
          |             |             |
        Stage 1       Stage 2       Stage 3
          |             |             |
        Skills        Skills        Skills
          |             |             |
        Rules         Rules         Rules
          |             |             |
      Artifact 1    Artifact 2    Artifact 3
          |             |             |
          +-------------+-------------+
                        |
                 Development Ready
```

---

## 10. Strict and Adaptive Compatibility

Stage Contract 是两种 Workflow Mode 共享的基础。

两种模式不应该拥有两套不同的 Stage 定义。

区别仅在于执行策略。

| Capability | Strict | Adaptive |
|---|---|---|
| Stage Definition | Shared | Shared |
| Input Contract | Required | Required |
| Output Contract | Required | Required |
| Quality Criteria | Required | Required |
| Stage Order | Predefined | Conditionally adjustable |
| Skill Execution | Constrained | Flexible within constraints |
| Stage Skipping | Not allowed by default | Allowed with explicit conditions |
| Human Approval | Stage-by-stage | Key decisions and final approval |
| Artifact Consistency | Required | Required |

无论使用哪种模式，都不能降低最终产物的质量和交接要求。

---

## 11. Final Design Principles

SEK Workflow 必须遵守以下原则：

1. Stage is a Contract, not just a Task：阶段是交接契约，不只是任务列表。
2. Workflow Controls Transitions：Workflow 控制阶段流转。
3. Skills Define Execution：Skill 负责具体执行方法。
4. Artifacts Enable Handoff：阶段通过标准化产物交接。
5. Quality Before Handoff：产物满足质量条件后才能交接。
6. Business Decisions Belong to Users：业务决策权属于用户。
7. Internal Execution Is Replaceable：Stage 内部执行方式可以替换。
8. Strict and Adaptive Share Contracts：两种模式共享同一套 Stage Contract。
9. Changes Must Be Traceable：已批准产物的变化必须可追溯。
10. Failed Stages Must Be Recoverable：阶段失败或变更后应能局部恢复。

---

## 12. Next Step

下一步定义 Workflow Orchestration Specification。

重点明确：

1. Workflow 如何组织和调用 Stage。
2. Stage 之间如何传递 Artifact。
3. 如何判断 Stage 是否可以开始。
4. 如何判断 Stage 是否完成。
5. 如何执行 Human Approval Gate。
6. Stage 失败后如何恢复。
7. Artifact 发生变化后如何识别受影响的下游 Stage。
8. Strict 和 Adaptive 如何控制相同 Stage Contract 的执行。

**最终目标：构建一套由明确交接契约驱动、可验证、可恢复、可替换的 Engineering Workflow。**
