# Claude Code Verification — Research Notes

> 研究主题：Claude Code 团队的 Verification 工程实践  
> 参考文章：https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/  
> 目标：提炼可用于 SEK（Shared Engineering Knowledge）的工程实践与架构设计方向。

---

# 1. Testing & Verification Types

## 1.1 E2E Test（端到端测试）

运行完整系统，模拟真实用户操作，验证功能是否真正可用。

重点：
- 不只是检查代码，而是运行实际变更。
- 模拟真实用户行为。
- 验证完整业务路径。
- 使用真实运行环境。

常见环境：
- Web：Chrome / Browser
- iOS：iOS Simulator
- Android：Android Emulator
- Backend：Local Server / API Harness

## 1.2 Property Test（属性测试）

定义系统必须始终成立的性质，通过大量生成输入寻找反例。

常见性质：
- Round-trip：编码后解码应该还原原始数据。
- Invariant：余额不能为负数。
- Idempotency：重复执行不能产生额外副作用。
- Equivalence：优化后的实现应该与基准实现等价。

## 1.3 Differential Test（差分测试）

使用旧系统作为 Oracle，比较新旧实现的行为。

流程：
1. 生成相同输入。
2. 分别调用旧系统和新系统。
3. 比较两边结果。
4. 分析差异。
5. 修复非预期差异。

适用场景：
- 语言迁移。
- 系统重构。
- 算法优化。
- 新旧实现兼容性验证。

## 1.4 Other Tests

- Unit Test：单元测试。
- Integration Test：集成测试。

---

# 2. Verification Workflow

## 2.1 Verify Skill

建立专门的 Verification Skill，统一管理项目验证流程。

负责：
- 启动应用。
- 准备运行环境。
- 执行测试。
- 检查真实行为。
- 收集验证结果。

## 2.2 Verification Organization

四种组织方式：

| 模式 | 说明 |
|---|---|
| Standalone | 独立调用验证 Skill |
| Embedded | 验证步骤嵌入原有 Skill |
| Chained | 多个 Skill 链式执行 |
| On every PR | 每个 PR 自动触发验证 |

## 2.3 Real Environment Verification

在真实运行环境中验证，而不是只依赖静态代码检查。

例如：
- 浏览器实际操作。
- Simulator 实际运行。
- API 实际请求。
- Desktop 实际交互。

## 2.4 Repair Loop

验证失败后，Agent 自动尝试修复。

```text
Implement
   |
   v
Verify
   |
   v
Failure?
   |
   +---- Yes ----> Analyze
   |                 |
   |                 v
   |               Repair
   |                 |
   |                 v
   |              Re-verify
   |
   +---- No ------> PASS
```

## 2.5 Retry Limit

限制自动修复次数，避免无限循环。

建议初始配置：

```yaml
repair:
  max_attempts: 3
  on_exhausted: escalate_to_human
```

超过限制后交给人工处理。

---

# 3. Reliability Checklist

## 3.1 核心思想

维护一份可靠性检查清单。

每条检查包含：

1. Trigger：什么变更会触发检查？
2. Check：具体需要检查什么？
3. History：检查来自哪个历史事故或 PR？

## 3.2 Change-triggered Verification

根据代码变更匹配相关检查，而不是每次运行全部检查。

```text
Agent Modification
       |
       v
    Git Diff
       |
       v
 Analyze Changed Files
       |
       v
 Match Reliability Checklist
       |
       v
 Execute Relevant Checks
```

## 3.3 示例

```yaml
id: database-migration-backward-compatibility

trigger:
  files:
    - "migrations/**"
    - "internal/models/**"

  changes:
    - schema_change
    - column_rename
    - column_removal

check:
  - old_application_can_read_new_schema
  - rollback_safety
  - existing_data_compatibility

severity: high

source:
  type: incident
  reference: PR-123
```

## 3.4 Code Owner-defined Checks

由负责代码的 Owner 定义对应模块的验证标准。

| Owner | 验证内容 |
|---|---|
| Backend Owner | API 兼容性、事务一致性 |
| Database Owner | Migration、回滚安全 |
| Frontend Owner | 页面行为、用户交互 |
| Security Owner | 权限、敏感数据泄露 |

---

# 4. Verification Security

## 4.1 Trusted Verification Rules

验证规则必须有可信来源。

## 4.2 核心原则

**Changes can't modify their own checks.**

被验证的代码变更不能随意修改自己的验证标准。

例如：
- Code Review 读取可信基础分支上的 REVIEW.md。
- 不直接信任 PR 自己修改后的 REVIEW.md。
- 验证规则与被验证代码建立信任边界。
- 验证标准的修改需要独立审查。

## 4.3 Trust Boundary

```text
Untrusted
  - Agent modified code
  - Agent modified tests
  - Agent modified configuration

Trusted
  - Protected verification rules
  - Protected CI configuration
  - Approved quality gates
```

---

# 5. Verification Gate

## 5.1 三种模式

| 模式 | 行为 |
|---|---|
| Off | 关闭验证门禁 |
| Observe | 记录违规，但不阻止 |
| Enforce | 真正阻止不符合要求的操作 |

## 5.2 Rule Lifecycle

```text
Draft
  |
  v
Observe
  |
  v
Review False Positives
  |
  v
Enforce
  |
  v
Periodically Reevaluate
```

## 5.3 Commit Gate

在提交阶段执行验证。

避免不符合要求的代码进入共享分支。

## 5.4 CI Gate

在 CI 阶段执行团队统一验证。

## 5.5 Cheap Checks First

优先执行成本低的检查。

建议顺序：

1. Format / Lint
2. Type Check
3. Unit Test
4. Integration Test
5. E2E Test
6. Property / Differential Test

具体顺序根据项目特点调整。

---

# 6. Reviewer Reliability

## 6.1 Reviewer Evaluation

验证 Reviewer 本身是否可靠。

不能仅仅认为 Reviewer 输出了报告，就代表它正确。

## 6.2 Historical Bug Replay

利用历史 Bug 和 Incident 重新评估 Reviewer。

```text
Historical Bug / Incident
          |
          v
   Reconstruct Context
          |
          v
    Run Bug Finder
          |
          v
 Compare Against Known Bugs
          |
          v
    Evaluate Reviewer
```

## 6.3 Evaluation Dataset

维护两类数据：

| 数据集 | 用途 |
|---|---|
| Tuning Set | 用于优化 Reviewer |
| Fixed Test Set | 独立评估 Reviewer |

避免 Reviewer 只记住训练样本。

## 6.4 Evaluation Metrics

- True Positive：正确发现问题。
- False Positive：误报。
- False Negative：漏报。
- Precision：准确率。
- Recall：召回率。

---

# 7. Engineering Knowledge Evolution

## 7.1 Turn Misses Into Rules

把 Agent 或 Reviewer 漏掉的问题转化为新的工程规则。

## 7.2 从人工 Review 和 PR Revert 中提取规则

基本流程：

1. 找到反复出现的问题模式。
2. 寻找至少两个 PR 中重复出现的案例。
3. 确认是否可以通过 Diff 识别。
4. 使用多个 Agent 反驳候选规则。
5. 人工审核。
6. 通过 PR 加入 REVIEW.md。

## 7.3 从历史事故中验证规则

1. 找到与已知事故相关的 PR。
2. 重建当时的代码环境。
3. 运行 Bug Finder。
4. 检查是否能发现已知问题。
5. 评估规则是否有效。

## 7.4 Knowledge Evolution Loop

```text
Production Bug / Review Miss
            |
            v
       Root Cause Analysis
            |
            v
       Candidate Rule
            |
            v
       Rule Validation
            |
            v
       Human Approval
            |
            v
       Shared Knowledge
            |
            v
       Future Verification
```

## 7.5 Rule Maintenance

规则不是越多越好。

需要：
- 定期检查规则有效性。
- 删除过时规则。
- 合并重复规则。
- 监控误报。
- 保留历史来源和证据。

---

# 8. SEK Architecture Decisions

以下是基于 Anthropic 实践提出的 SEK 设计问题，不是 Anthropic 原文结论。

## 8.1 Verification Planning

- 谁决定执行哪些验证？
- Agent-driven 还是 Rule-driven？
- 是否采用两者结合？
- 如何根据 Ticket 和 Git Diff 生成 Verification Plan？

## 8.2 Verification Execution

- 谁负责执行验证？
- 是否需要独立 Reviewer Agent？
- 如何选择 E2E、Property、Differential 等测试？
- 如何收集 Evidence？

## 8.3 Repair Loop

- 验证失败如何反馈给执行 Agent？
- 最大修复次数是多少？
- 什么情况必须人工介入？
- 如何防止 Agent 通过修改测试来制造 PASS？

## 8.4 Verification Security

- 如何保护可信验证规则？
- 如何避免 Agent 修改自己的验证标准？
- 如何区分可信证据和 Agent 自述？

## 8.5 Completion Gate

- 什么情况下允许 Ticket 完成？
- 哪些检查必须通过？
- 是否允许部分通过？
- 如何处理无法自动验证的要求？

## 8.6 Knowledge Evolution

- 如何从历史 Bug 提取规则？
- 如何评估新规则的有效性？
- 如何评估 Verification Skill 本身？
- 如何淘汰无效规则？

---

# 9. Proposed SEK Verification Architecture

```text
              Task Definition
                    |
                    v
             Execution Workflow
                    |
                    v
             Change Understanding
                    |
                    v
            Verification Planning
                    |
                    v
           Verification Execution
                    |
                    v
            Evidence Collection
                    |
                    v
              Evaluation
                    |
             +------+------+
             |             |
             v             v
            PASS          FAIL
             |             |
             v             v
       Complete Ticket   Repair Loop
                           |
                           v
                       Re-verify
                           |
                           v
                     Human Escalation
```

另外，持续建设：

```text
Historical Failures
       |
       v
Rule Extraction
       |
       v
Rule Validation
       |
       v
Shared Engineering Knowledge
       |
       v
Future Verification
```

---

# 10. Key Principles

1. Verification is an engineering system, not just a final testing step.
2. Prefer running the actual change over merely inspecting code.
3. Use E2E, Property and Differential Testing where appropriate.
4. Verification failures should feed a bounded repair loop.
5. Code Owners should define their own verification standards.
6. Changes must not freely modify their own verification criteria.
7. Run cheap checks before expensive checks.
8. Start new rules in Observe mode before enforcing them.
9. Evaluate the reliability of Reviewers and Verification Skills.
10. Turn recurring failures into reusable Engineering Knowledge.
11. Keep verification rules maintainable and traceable.
12. Completion must be supported by evidence, not merely Agent claims.

---

**核心结论：**

SEK 不应该只是管理 Agent 使用什么 Rules，而应该逐步建立一套完整的工程质量控制体系：

- Rules 定义正确标准。
- Skills 定义执行流程。
- Verification 证明结果是否正确。
- Evidence 提供可追溯依据。
- Knowledge Evolution 让系统从失败中持续进化。
