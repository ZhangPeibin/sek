# Task Definition Workflow - Workflow Design Specification

**Received:** 2026-12-10
**Document:** SEK Task Definition Workflow, Workflow Design Specification v0.1 (Draft)
**Note:** Stored as supplied, without edits. The requirement is in `requirement-source.md`; the analysis is in `discussion.md`.

---

# SEK Task Definition Workflow
## Workflow Design Specification

**Version:** 0.1
**Status:** Draft
**Date:** 2026-12-10

---

## 1. Overview

SEK Task Definition Workflow 是一套运行在现有 Coding Agent（Codex、Claude Code、OpenCode 等）内部的工作流编排机制。

它不是一个新的 AI Agent 产品，也不负责重新实现 Agent。

它通过 Workflow、Skills、Rules 和标准化文档，指导现有 Coding Agent 完成从需求理解到开发任务拆分的过程。

核心目标：

**将一个模糊需求转化为经过确认、可追溯、可执行的开发计划。**

核心产物：

```text
Requirement
    ↓
Code Plan
    ↓
Feature Specs
    ↓
Development Tickets
```

核心关系：

- 一个项目可以有多个 Feature。
- 一个 Feature 对应一个主要 Spec。
- 一个 Feature Spec 可以拆分为 N 个 Tickets。
- Tickets 之间可以存在依赖关系。
- 所有 Tickets 都必须能够追溯到对应的 Feature 和 Spec。

---

## 2. Product Positioning

### 2.1 What SEK Provides

SEK 提供：

1. Workflow：定义任务执行流程。
2. Skills：定义各个阶段具体如何执行。
3. Rules：提供团队和技术栈工程规范。
4. Artifact Schema：定义标准化产物格式。
5. Verification：检查不同阶段产物的完整性和一致性。

### 2.2 What SEK Does Not Provide

SEK 不负责：

- 自己实现一个 LLM Agent。
- 自己实现 Coding Agent 的底层能力。
- 替代 Codex、Claude Code 等工具。
- 直接决定未经用户确认的业务需求。
- 在没有用户授权的情况下修改已经批准的业务 Spec。

### 2.3 Execution Model

采用现有 Coding Agent 执行 Workflow。

一个 Agent 在不同 Stage 扮演不同的工作角色，而不是为每个角色创建独立 Agent。

例如：

| Stage | Agent Role |
|---|---|
| Requirement Understanding | Requirement Analyst |
| Code Planning | Solution Planner |
| Feature Specification | Spec Writer |
| Ticket Decomposition | Task Planner |
| Final Review | Plan Reviewer |

Role 是工作职责，不代表独立 Agent 实例。

---

## 3. Workflow Orchestration Modes

系统提供两种独立的 Workflow 编排模式。

用户启动 Workflow 后，主动选择执行模式。

两种模式共享相同的 Stage、Skills、Rules 和 Artifact Schema，但执行策略不同。

### 3.1 Strict Workflow

适用于：

- 复杂业务功能。
- 重要系统改造。
- 多人协作项目。
- 需要明确审查和追溯的开发任务。

特点：

- 按照预定义阶段执行。
- 不允许 Agent 随意跳过阶段。
- 每个阶段都有明确的输入和输出。
- 每个阶段都有 Exit Criteria。
- 阶段完成后需要用户审核。
- 当前阶段通过 Gate 后才能进入下一阶段。

流程：

```text
Requirement
    ↓
[Requirement Understanding]
    ↓
[Human Approval]
    ↓
[Code Planning]
    ↓
[Human Approval]
    ↓
[Feature Specification]
    ↓
[Human Approval]
    ↓
[Ticket Decomposition]
    ↓
[Human Approval]
    ↓
[Final Consistency Check]
    ↓
Development Ready
```

### 3.2 Adaptive Workflow

适用于：

- 日常开发需求。
- 小型功能。
- 简单 Bug Fix。
- 需求明确、范围较小的任务。

特点：

- 根据任务复杂度调整执行阶段。
- 允许合并不必要的阶段。
- 允许跳过有明确跳过条件的阶段。
- 可以连续执行多个阶段。
- 关键业务决策仍然需要用户确认。
- 最终产物仍然遵守统一的 Artifact Schema。

例如：

```text
简单需求
    ↓
Requirement Understanding
    ↓
Code Planning
    ↓
Ticket
    ↓
Development Ready
```

复杂需求仍然可以执行完整流程。

重要约束：

Adaptive 不代表 Agent 可以随意发挥。

阶段合并和跳过必须有明确条件，并且不能破坏产物完整性、需求可追溯性和关键审核要求。

---

## 4. User Experience

### 4.1 Entry Point

用户在项目目录中打开 Coding Agent。

启动 SEK Workflow：

```text
/sek-task-definition
```

### 4.2 Select Workflow Mode

Agent 首先展示两种模式：

```text
Choose Workflow Mode:

1. Strict Workflow
   Full process with stage-by-stage approval.

2. Adaptive Workflow
   Flexible process based on task complexity.
```

用户选择其中一种。

### 4.3 Input Requirement

支持两种输入方式：

**Option A: Natural Language**

用户直接描述需求。

Agent 通过对话理解需求，并针对关键歧义向用户提问。

**Option B: Existing PRD / Markdown**

用户提供已有文档。

Agent 读取文档，提取：

- Business Goals
- Functional Requirements
- Business Rules
- Constraints
- Acceptance Criteria
- Open Questions
- Ambiguities
- Potential Conflicts

已有文档中已经明确的信息不重复询问。

### 4.4 Workflow Execution

两种模式进入对应的执行策略。

Agent 按照 Stage 执行任务，并将每个阶段的结果保存到 Planning Workspace。

用户可以中断 Workflow，之后重新启动并继续之前的工作。

### 4.5 Final Result

最终形成：

```text
Planning Workspace
│
├── requirement.md
├── code-plan.md
│
└── features/
    ├── F001-user-auth/
    │   ├── spec.md
    │   └── tickets/
    │       ├── T001-create-user.md
    │       └── T002-user-login.md
    │
    └── F002-user-profile/
        ├── spec.md
        └── tickets/
            └── T003-update-profile.md
```

最终通过一致性检查后，进入：

```text
Development Ready
```

后续可以交给独立的 Coding Workflow 执行开发任务。

---

## 5. Core Workflow Stages

### Stage 1: Requirement Understanding

**Role:** Requirement Analyst

目标：理解用户真正想解决的问题。

工作内容：

- 阅读用户输入。
- 分析业务目标。
- 提取功能需求。
- 识别业务规则。
- 识别约束和边界。
- 识别歧义和冲突。
- 必要时向用户提问。

Output：

`requirement.md`

Exit Criteria：

- 核心目标明确。
- 重要需求已经提取。
- 关键歧义已经解决，或被明确记录。
- 没有未经确认的业务假设被当成事实。

### Stage 2: Code Planning

**Role:** Solution Planner

目标：形成整体开发方案。

工作内容：

- 阅读项目结构。
- 分析现有技术栈。
- 读取相关 SEK Engineering Rules。
- 分析现有架构和约束。
- 识别需要实现的 Features。
- 分析 Feature 之间的关系和依赖。
- 确定建议的实施顺序。

Output：

`code-plan.md`

Exit Criteria：

- 开发目标明确。
- Feature 划分合理。
- 技术方向明确。
- Feature 之间的依赖关系明确。
- 没有与已确认需求冲突的方案。

### Stage 3: Feature Specification

**Role:** Spec Writer

目标：将每个 Feature 定义为独立、可验证的功能规范。

基本原则：

**One Feature = One Spec**

每个 Feature 必须有自己的 Spec。

Spec 至少包含：

- Feature Goal
- Scope
- Out of Scope
- User Stories
- Functional Requirements
- Business Rules
- Data / API Requirements（适用时）
- Error Handling
- Acceptance Criteria
- Dependencies
- Technical Constraints
- Open Questions

Output：

```text
features/
    F001-xxx/
        spec.md
    F002-xxx/
        spec.md
```

Exit Criteria：

- Feature 的目标明确。
- 功能行为明确。
- 业务规则明确。
- 验收标准可验证。
- 不存在未经处理的关键冲突。

### Stage 4: Ticket Decomposition

**Role:** Task Planner

目标：将 Feature Spec 拆分成可以独立执行的开发任务。

基本原则：

**One Spec = N Tickets**

Ticket 不是简单的 TODO，而是一个具有明确范围和验收标准的开发工作单元。

Ticket 至少包含：

- Ticket ID
- Parent Feature
- Objective
- Context
- Scope
- Out of Scope
- Requirements
- Dependencies
- Implementation Guidance
- Acceptance Criteria
- Completion Criteria

TDD 可以作为 Ticket 的实施策略。

根据任务性质，Agent 可以提出：

```text
RED
    ↓
GREEN
    ↓
REFACTOR
```

但不强制所有 Ticket 都采用完全相同的 TDD 流程。

Output：

```text
features/
    F001-xxx/
        spec.md
        tickets/
            T001-xxx.md
            T002-xxx.md
```

Exit Criteria：

- Spec 中的重要需求都有对应 Ticket 或明确处理方式。
- Ticket 的工作范围清晰。
- Ticket 验收标准符合 Spec。
- Ticket 依赖关系完整。
- 不存在循环依赖。
- Ticket 可以被后续 Coding Agent 理解和执行。

### Stage 5: Consistency Check

**Role:** Plan Reviewer

目标：检查整个 Planning Workspace 是否一致。

检查关系：

```text
Requirement
     ↓
Code Plan
     ↓
Feature Specs
     ↓
Tickets
```

重点检查：

1. Requirement 是否被完整覆盖。
2. Code Plan 是否引入未经确认的业务需求。
3. Feature 是否覆盖 Code Plan 中的功能范围。
4. Spec 是否准确描述 Feature。
5. Ticket 是否覆盖重要 Spec 要求。
6. Ticket 是否超出 Spec 定义的范围。
7. 依赖关系是否完整。
8. 是否存在循环依赖。
9. 是否存在未解决的关键问题。
10. 验收标准是否前后一致。

Output：

- Consistency Report
- Issues
- Suggested Fixes

最终由用户审核并批准。

---

## 6. Human Approval and Gates

### Strict Mode

每个主要阶段完成后必须经过用户确认。

| Stage | Approval |
|---|---|
| Requirement Understanding | Required |
| Code Planning | Required |
| Feature Specification | Required |
| Ticket Decomposition | Required |
| Final Review | Required |

未通过 Gate，不允许进入下一阶段。

### Adaptive Mode

允许连续执行多个阶段。

但以下情况必须请求用户确认：

- 需求存在重要歧义。
- Agent 需要做影响业务行为的决定。
- 需要改变已经批准的需求。
- 发现重要技术约束导致原方案不可行。
- 需要改变 Feature 范围。
- 最终 Development Ready 审批。

---

## 7. Change Management

已经批准的 Spec 不允许被 Agent 静默修改。

如果后续发现：

- 新的业务需求。
- 原有需求遗漏。
- 技术方案不可行。
- Feature 边界需要调整。
- 验收标准需要修改。

Agent 必须提出 Change Proposal。

Change Proposal 至少说明：

1. 修改原因。
2. 修改内容。
3. 影响的 Feature。
4. 影响的 Spec。
5. 影响的 Tickets。
6. 依赖关系是否变化。
7. 是否需要重新审核。

用户确认后才能更新已批准的产物。

对于没有受到影响的 Feature 和 Tickets，不需要全部重新执行。

---

## 8. Planning Workspace

Planning Workspace 用于保存 Workflow 的执行状态和文档。

初步目录设计：

```text
.sek/
    planning/
        requirement.md
        code-plan.md

        features/
            F001-xxx/
                spec.md
                tickets/
                    T001-xxx.md
                    T002-xxx.md

            F002-xxx/
                spec.md
                tickets/
                    T003-xxx.md

        reports/
            consistency-report.md

        metadata/
            workflow.yaml
            dependencies.yaml
```

说明：

- `requirement.md`：原始需求和确认记录。
- `code-plan.md`：总体开发计划。
- `features/`：Feature Specs 和 Tickets。
- `reports/`：阶段检查和一致性报告。
- `metadata/`：Workflow 状态和依赖关系。

具体目录和元数据格式在后续技术设计阶段确定。

### Workflow Persistence

必须支持：

- 中断后恢复。
- 查看当前执行阶段。
- 查看已完成阶段。
- 查看待审核内容。
- 继续执行未完成阶段。
- 修改某个 Feature 后，只重新检查受影响的内容。

---

## 9. Integration with SEK Engineering Knowledge

Task Definition Workflow 应当使用 SEK 已有的 Engineering Knowledge。

主要包括：

```text
SEK
│
├── team/
│   ├── git.md
│   └── engineering.md
│
├── tech/
│   ├── go/
│   ├── rust/
│   └── flutter/
│
├── skills/
│   └── task-definition/
│
└── metrics/
```

Workflow 执行时：

1. 读取项目当前使用的 Engineering Rules。
2. 读取相关技术栈规则。
3. 根据项目上下文分析技术约束。
4. 在 Code Plan 和 Implementation Guidance 中使用这些信息。
5. 在一致性检查阶段验证方案是否违反工程规范。

重要边界：

**Engineering Rules 约束工程实现方式，不应该擅自改变用户定义的业务需求。**

如果业务需求与工程规则冲突，Agent 必须显式报告。

---

## 10. Architecture Concept

当前设计采用 Workflow Orchestration，而不是 Multi-Agent System。

概念结构：

```text
                  User
                   │
                   ▼
          Coding Agent (Codex)
                   │
                   ▼
          SEK Workflow Entry
                   │
                   ▼
          Workflow Mode Selector
             /           \
            /             \
           ▼               ▼
    Strict Workflow   Adaptive Workflow
           \               /
            \             /
             ▼           ▼
              Stage Engine
                   │
       ┌───────────┼───────────┐
       │           │           │
       ▼           ▼           ▼
    Skills       Rules     Artifact Schema
       │           │           │
       └───────────┼───────────┘
                   │
                   ▼
             Coding Agent
                   │
                   ▼
           Planning Workspace
                   │
                   ▼
           Consistency Check
                   │
                   ▼
          Human Approval
                   │
                   ▼
          Development Ready
```

这里的 Stage Engine 是 Workflow 的执行和编排逻辑，不意味着我们要开发一个新的 LLM Agent。

实际执行、理解、分析、文档生成等工作仍由现有 Coding Agent 完成。

---

## 11. MVP Scope

第一版优先实现 Task Definition Workflow。

### Must Have

- 支持 `/sek-task-definition` 启动。
- 支持 Strict / Adaptive 两种模式。
- 支持自然语言输入。
- 支持 Markdown / PRD 输入。
- 支持 Requirement 理解和澄清。
- 支持 Code Plan 生成。
- 支持 Feature Spec 生成。
- 支持 Ticket 拆分。
- 支持依赖分析。
- 支持一致性检查。
- 支持 Human Approval。
- 支持 Planning Workspace 持久化和恢复。

### Not in MVP

- 自己实现 Agent Runtime。
- 多个独立 Agent 实例之间的通信。
- 自动执行所有开发 Tickets。
- 自动提交代码和创建 PR。
- 完整的团队任务管理平台。
- 复杂的可视化 Workflow 编辑器。

---

## 12. Current Design Decisions

| Topic | Decision |
|---|---|
| Product Type | Workflow Orchestration |
| Agent Runtime | Existing Coding Agent |
| Agent Architecture | Single Agent, Multi-Role |
| Workflow Modes | Strict + Adaptive |
| Mode Selection | User selects at startup |
| Requirement Input | Natural Language + Markdown / PRD |
| Core Structure | Requirement → Code Plan → Feature Specs → Tickets |
| Feature / Spec | One Feature = One Spec |
| Spec / Tickets | One Spec = N Tickets |
| Strict Approval | Stage-by-stage approval |
| Adaptive Approval | Key decision approval |
| Persistence | Planning Workspace |
| Final State | Development Ready |

---

## 13. Next Design Step

下一阶段不急着讨论代码实现。

先进一步定义每个 Stage 的执行规范。

每个 Stage 需要明确：

1. Input：需要什么输入？
2. Context：需要读取哪些项目上下文和 Rules？
3. Role：Agent 扮演什么职责？
4. Skill：具体执行什么工作？
5. Output：生成什么产物？
6. Verification：如何检查产物质量？
7. Exit Criteria：什么条件下允许进入下一阶段？
8. Human Gate：是否需要用户批准？

最终形成一套可复用的 Stage Definition。

这套 Stage Definition 将成为 Strict 和 Adaptive 两种 Workflow 的共同基础。
