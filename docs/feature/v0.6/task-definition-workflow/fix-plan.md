# Task Definition Workflow 修复方案

## 目标

让 workflow 文档、状态校验脚本与当前约定一致：计划产物一次写完、一次检查、一次批准；报告单独批准；收尾检查能验证批准记录完整覆盖对应产物。

本方案只修流程定义与状态校验，不改变两阶段、两次批准的产品设计，也不启动实现阶段。

## 问题与修复

### 1. Ticket 逐张运行计划检查

**现状**

`skills/task-definition/references/to-ticket.md` 要求每写一张 Ticket 都执行 `check_plan.py --ticket`，而总流程要求所有计划产物完成后统一检查。

**根源**

逐张写作的旧检查节奏遗留在 Ticket 参考文档中，与当前整批计划门槛并存。脚本的逐票模式也让旧路径继续可用。

**修复**

- 删除 Ticket 流程中的 `--ticket` 检查，仅保留整组 Ticket 完成后的统一 `check_plan.py`。
- 删除 `check_plan.py` 的 `--ticket` 参数及仅服务于逐票模式的代码和说明。
- 在 `to-plan.md` 明确：完整计划只运行一次 `check_plan.py`，并由该结果作为计划批准前的脚本门槛。

**为什么这样修**

票据的覆盖、依赖和循环检查依赖完整集合；逐张检查会在集合尚未完成时重复运行，造成中间失败和额外步骤。保留集合级检查即可验证最终完整计划。

### 2. Spec 阶段提前运行完整计划检查

**现状**

`skills/task-definition/references/to-spec.md` 要求每个 Spec 写完后运行 `check_plan.py`，但脚本会验证 Spec 验收标准是否由 Ticket 覆盖。

**根源**

Spec 参考仍按逐阶段门槛编写；其检查内容却已经包含依赖后续 Ticket 集合的校验，导致执行时机与脚本职责不匹配。

**修复**

- 从 `to-spec.md` 删除脚本调用及“脚本通过”Gate 条目。
- 保留 Spec 阶段的内容 Gate：行为完整、验收标准可观察、与 Brief 和 Code Plan 一致。
- 将唯一一次 `check_plan.py` 调用放在 Brief、Code Plan、所有 Specs 和 Tickets 均完成之后。

**为什么这样修**

脚本负责跨产物的集合校验，应在集合完整后运行。Spec 自身质量仍由该阶段 Gate 把关，不需要用不完整输入运行集合检查。

### 3. 收尾脚本的调用顺序与状态要求矛盾

**现状**

`to-check.md` 要求先运行 `check_state.py`，再设置 `status: done`；`check_state.py` 则要求运行时状态已经是 `done`。

**根源**

文档把脚本当作“设置完成状态之前的预检”，而脚本实现把它定义成“完成状态的最终验证”。两者的先后契约相反。

**修复**

- 在报告获批且无未解决 blocking finding 后，将状态更新为候选 `done`。
- 随即运行 `check_state.py`；若失败，按错误修复状态或批准记录，并重新运行脚本。
- 仅在脚本通过后向用户报告工作区完成；验证失败时不得宣告完成，并应恢复为 `in-progress`（或保持未完成状态）。
- 同步更新 `SKILL.md`、`to-check.md` 与脚本帮助说明，使执行顺序一致。

**为什么这样修**

脚本当前检查的正是最终状态，调整文档的调用顺序是最小改动，避免另造一套预检模式。先写候选状态不等于已完成；完成声明仍以脚本通过为准。

### 4. 收尾校验未确认批准覆盖阶段全部产物

**现状**

`metadata/workflow.yaml` 的阶段摘要列出 `artifacts`，批准记录另列出带哈希的产物。`check_state.py` 校验批准记录中已有的哈希，但没有核对两份产物清单是否一致。

**根源**

校验器目前逐条验证“已记录的哈希”，没有验证批准记录是否完整覆盖阶段声明的范围，也没有强制批准条目归属该阶段。因此遗漏的产物或错配的批准记录可能未被发现。

**修复**

对每个已批准阶段：

- 解析阶段引用的批准条目，要求其 `stage` 与阶段名一致且状态为 `approved`。
- 将阶段 `artifacts` 与批准条目中的 `artifact` 路径集合逐项比较，要求完全相同；报告重复、缺失和多余路径。
- 要求每个批准产物都有格式有效的 SHA-256，并核对磁盘文件的实际哈希。
- 保留现有规则：计划和 Review 不得共用同一个批准 ID；任何引用缺失、失效或哈希不符都阻止完成。

**为什么这样修**

哈希只能证明被记录的文件版本未变，不能证明批准记录覆盖了全部应批准文件。完整性、阶段归属和哈希一起校验，才能落实一次批准覆盖整份计划、一次批准覆盖报告。

## 修改范围

- `skills/task-definition/SKILL.md`
- `skills/task-definition/references/to-plan.md`
- `skills/task-definition/references/to-spec.md`
- `skills/task-definition/references/to-ticket.md`
- `skills/task-definition/references/to-check.md`
- `skills/task-definition/references/approval-record.md`
- `skills/task-definition/references/change-proposal.md`
- `skills/task-definition/scripts/check_plan.py`
- `skills/task-definition/scripts/check_state.py`
- `CHANGELOG.md`
- `examples/task-definition/login/` (migrate the canonical example to the current two-stage schema and recompute hashes)
- 若仓库内存在依赖 `--ticket` 或旧收尾顺序的示例/文档，一并同步。

## 补充契约

### 批准记录与收尾顺序

`approval-record.md` 是批准状态的规范说明，必须与 `to-check.md`、`SKILL.md` 一起更新：示例中的 Plan 批准记录要列出 Plan 阶段声明的全部产物，而不只是 Brief 和 Code Plan；Completion 步骤改为先写候选 `status: done`、运行 `check_state.py`，通过后才报告完成。脚本 docstring 和失败提示同步说明“失败时不要宣告 done；修复后重新检查”，不能继续提示“不要先写 done”。

### Change Proposal 的复检范围

删掉 `--ticket` 后，Change Proposal 不能再暗示存在逐 Ticket 的脚本检查。每次获批的 Proposal 完成修改后，都运行一次全量 `check_plan.py`。一致性审查可按变更范围重新执行相关审查角度，但必须在文档中与脚本复检清楚区分；一致性检查不得声称只跑脚本检查了被改文件。

### `check_state.py` 对状态数据的契约

- 只校验被 `status: approved` 阶段引用、且自身 `status: approved` 的批准条目。历史 `invalidated` 条目不参加活动产物覆盖比较；允许它省略 `artifacts`，与批准记录规范一致。
- 阶段使用 `approval_ids` 时，把所有被引用批准条目的产物路径取并集，再与阶段产物清单比较；单个 `approval_id` 按一个条目处理。
- 比较前将相对路径规范化为 POSIX 风格的 workspace 相对路径；拒绝绝对路径、包含 `..` 的路径及归一化后逃出 workspace 的路径。
- 已批准阶段的阶段产物与活动批准条目产物必须集合相等；重复路径、缺失路径、多余路径、错阶段引用、缺失或格式错误的 SHA-256 均失败。
- 不强制阶段集合必须恰好等于 `{plan, review}`。当前 workflow 只定义这两阶段，但状态校验器不以此破坏旧格式样例；canonical login 示例本次迁移到两阶段，历史 benchmark 记录仍保持历史描述。
- `metadata/workflow.yaml` 若有语法错误、未知字段、重复字段、缺失必需字段或不符合受支持 schema，必须明确失败；禁止把无法识别的内容静默忽略后继续通过。尤其覆盖未加引号的冒号导致解析失败的输入。

## 验收标准

1. 计划流程只要求完整产物写完后运行一次 `check_plan.py`，文档和脚本不再提供逐票运行路径。
2. Spec 和 Ticket 参考文档都不提前运行完整计划检查。
3. Review 文档、Skill 总览与 `check_state.py` 对候选 `done` 的调用顺序一致。
4. `check_state.py` 对阶段产物漏记、多记、重复、批准阶段错配、缺失哈希、无效哈希及哈希不符均返回失败；清单完整且哈希正确时通过。
5. 两阶段、两次批准、哈希追溯、Change Proposal 与阻塞项复验规则保持不变。
6. `approval-record.md` 的示例里，Plan 阶段声明的每个产物均在 A001 的哈希清单中；Report 阶段产物均在 Review 批准条目中。
7. `approval_ids` 多条批准的产物并集能正确匹配阶段清单；遗漏任一批准产物或出现多余产物都失败。
8. 绝对路径、含 `..` 的路径、逃出 workspace 的路径、重复路径、无效 YAML、未知键、重复键和缺失必需字段都明确失败；合法历史 `invalidated` 条目缺少 `artifacts` 时不影响有效活动阶段通过。
9. `check_state.py` 的 docstring、失败提示、`approval-record.md`、`to-check.md` 和 `SKILL.md` 一致描述“候选 done → 校验 → 校验通过后宣告完成”。
10. `CHANGELOG.md` 删除/改写旧 `--ticket` 能力声明及过时的 strict-mode entry-sharing 声明，并为本次行为变化新增 Unreleased 条目。
11. `examples/task-definition/login/` 迁移为 Plan/Review 两阶段；批准产物清单与新规则一致，哈希全部重算且可校验。

## 实施顺序

1. 更新 Plan、Spec、Ticket 三份参考文档，统一检查节奏。
2. 移除 `check_plan.py --ticket` 路径，并搜索清理所有旧调用。
3. 加强 `check_state.py` 对批准归属和产物清单完整性的验证。
4. 修正收尾顺序及相关说明。
5. 更新 `approval-record.md` 的完整批准示例及收尾流程。
6. 更新 `change-proposal.md`：获批修改后运行全量 `check_plan.py`；一致性审查范围与脚本检查分开陈述。
7. 更新 `CHANGELOG.md`：移除 `--ticket` 的逐票检查描述，修正 strict-mode/阶段批准描述，并在 Unreleased/Changed 记录移除此能力、收尾顺序、严格状态校验及批准覆盖校验。
8. 将 canonical login 示例迁移到两阶段状态结构并重算哈希；不改写 benchmark 对旧批次的历史记述。
9. 为 `check_state.py` 增加严格 schema/语法解析和上述路径、批准并集、活动/历史条目规则；错误必须返回非零并给出具体原因。
10. 按仓库约定运行被修改脚本的验证，并检查所有样例状态文件与文档调用保持一致。

## 风险与边界

- 现有状态文件若阶段摘要的 `artifacts` 列表不全或与批准条目不一致，新校验会失败；应修正状态记录，不能通过放宽校验掩盖缺项。
- `check_state.py` 使用自定义 YAML 读取器，只支持 workflow 当前约定的 YAML 子集。实现必须严格拒绝子集以外或结构错误的输入，并提供可诊断错误；未知键不能静默忽略。
- `examples/task-definition/login/` 当前仍记录五阶段状态。本方案选择迁移这个 canonical 样例并重算哈希；benchmark 报告中的历史批次不迁移。校验器不强制阶段名集合，避免把历史工作区读取/诊断与当前 workflow 的有效性混为一谈。
- 本方案不改变 reviewer 数量策略、独立性模式或报告批准语义。
