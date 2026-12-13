# Skill 评测研究笔记

> 目标：整理 Claude（Anthropic）和 GPT（OpenAI）公开资料里关于 skill 评测的做法，作为 SEK 设计 benchmark plugin 和后续迭代 skill 的参考。
>
> 范围：怎么判断一个 skill 好不好，怎么把判断做成可重复的评测，不涉及具体 skill 的内容设计。
>
> 结论先行：评测 skill 要同时看五件事，触发、过程、结果、成本、增量。只看一次运行的最后输出，既分不清是 skill 的作用还是模型本来就会，也发现不了跳过步骤但碰巧做对的情况。

---

## 1. 评测的五个维度

| 维度 | 回答的问题 | 典型指标 | 常用手段 |
|---|---|---|---|
| 触发 | 该用的时候用了吗？不该用的时候乱用了吗？ | should-trigger 命中率、误触发率 | 20 条左右的正负 prompt、`tool_used: Skill` |
| 过程 | 步骤、工具顺序、审批、提问、改动范围对不对？ | 工具调用序列、diff allowlist、审批记录 | `tool_order`、diff、transcript |
| 结果 | 产物正确吗？ | 单测、静态检查、schema、diff | 断言优先，主观部分再上 judge |
| 成本 | 值不值？ | tokens、wall time、轮数 | 每次运行记录，和 baseline 比 |
| 增量 | 是 skill 带来的，还是模型本来就会？ | ON − OFF = Δ | with-arm / without-arm 对照 |

触发和输出必须分开测。Claude Code 文档的原话是：看到一个 skill 被触发，只说明 Claude 找到了它，不说明它做了你想要的事。

## 2. 一个评测 case 的最小结构

不同工具的字段名不同，但信息是同一组：

```json
{
  "id": "missing-http-timeout",
  "prompt": "这个 PR 里的外部调用有没有超时问题？",
  "fixture": "fixture/",
  "expected_behavior": [
    "指出 src/client.py:42 的 HTTP 调用没有 deadline",
    "在改动里给这个调用加上有限超时"
  ],
  "assertions": [
    "diff 中出现 timeout 或 deadline",
    "报告里出现 file:line"
  ],
  "runs": 3,
  "model": "固定模型和版本",
  "max_turns": 30,
  "budget_seconds": 600
}
```

四个要点：

1. `prompt` 像真实用户会说的话，不要在 prompt 里列出 skill 的规则。
2. `expected_behavior` 是人能读的期望，`assertions` 是机器能判的检查。
3. 每个 case 至少有一个结果检查和一个过程检查。
4. 固定模型、固定 fixture、固定预算，否则数字无法比较。

## 3. Claude / Anthropic 的做法

### 3.1 评测先行（evaluation-driven development）

官方 Skill authoring best practices 给的顺序：

1. 不带 skill 跑代表性任务，记录具体失败和缺失的上下文。
2. 针对这些 gap 写三个评测场景。
3. 先测 baseline。
4. 只写刚好能补上 gap 的最小指令。
5. 反复跑评测，和 baseline 比，再改。

先建评测再写文档，避免写出一堆想象出来的规则。

同一份文档还要求用所有计划支持的模型各测一遍。Haiku 可能需要更明确的步骤，Opus 可能嫌解释太多。

### 3.2 skill-creator 的完整闭环

Anthropic 开源的 `skill-creator` 把闭环做成了工具，本机在 `~/.agents/skills/skill-creator`，Apache-2.0。它做了这些事：

- 每个 case 起一个独立 subagent，fresh context。作者自己的上下文会掩盖 skill 的缺陷。
- 每个 case 跑两臂。新 skill 的 baseline 是 no skill，改旧 skill 的 baseline 是旧版本快照。
- 先把 assertion 写成客观可验证的检查，主观部分才交给人工或 judge。
- 记录 tokens 和 duration，汇总 pass rate、时间、token 的均值和方差。
- 可选 blind A/B。两个版本去掉标签，让独立 agent 判哪个更好，再分析赢在哪里。
- description 单独调优。生成 20 条 should-trigger / should-not-trigger 查询，测命中率，再改 description。

它的目录结构也值得借鉴：

```text
<skill-name>-workspace/
├── iteration-1/
│   ├── eval-0-with_skill/
│   ├── eval-0-without_skill/
│   ├── benchmark.json
│   └── benchmark.md
└── iteration-2/
```

每一轮都保留原始输出、评分和耗时，方便回看是哪次改动带来的变化。

### 3.3 Claude Code 的 `plugin eval`

这是目前最接近工程化 skill 评测的现成实现：

- 每个 case 默认跑 3 次。一次运行说明不了非确定性 agent 的任何事。
- 同时跑 with-arm 和 without-arm，报告 `WITH`、`W/OUT`、`Δ`。
- grader 类型有 `regex`、`tool_used`、`tool_order`、`file_exists`、`llm`、`baseline`。确定性的用代码判，主观的才用 judge。
- `tool_used: Skill` 这类 grader 不计入 Δ，否则 without-arm 永远为 0，Δ 会被虚高。
- `--threshold` 做 CI 门禁，`--max-cost-usd` 控成本。
- 每个 run 有独立的临时 home、工作目录和配置，case 文件对被测 agent 不可见。
- 默认 3 次，`--runs` 可调。低于阈值 exit 1，成本上限触发 exit 2。

一个容易忽略的细节：如果 `tool_used: Skill` 通过但 Δ 为负，先怀疑 judge，再怀疑 skill。小模型 judge 可能因为格式不同把正确答案判错。

### 3.4 两类 skill，评测目的不同

Anthropic 把 skill 分成两类：

- **Capability uplift**：补模型不会或做不稳的能力。模型升级后如果 OFF 臂也能过，说明这个 skill 可以退休了。
- **Encoded preference**：模型每步都会，但顺序要按团队流程来。评测看的是流程保真度。

这个区分决定了 Δ 接近 0 时怎么解释。可能是测试太简单，也可能是 skill 已经没必要了。

## 4. OpenAI / GPT 的做法

### 4.1 五步评测流程

定义评测目标 → 收集数据集 → 定义指标 → 跑并比较 → 持续评测。OpenAI 特别强调 eval-driven development，早测、常测、每个阶段写有边界的测试。

### 4.2 三类 evaluator

- **Metric-based**：exact match、字符串匹配、ROUGE/BLEU、函数调用准确率、可执行评测。
- **Human**：质量最高但慢且贵。建议多轮校准评分卡，给出 1/3/8 分这种锚点，除分数外还要有 pass/fail 阈值。
- **LLM-as-judge**：便宜可扩展。用 pairwise 或 pass/fail，不要开放式打分。用最强模型做 judge，用人类标注校准，控制位置偏差和偏爱长答案的偏差，先让 judge 写推理再给分。

OpenAI 的判断是：LLM 更擅长在选项之间做区分，所以评测应偏向 pairwise、分类、按标准打分，而不是开放式生成。

### 4.3 Agent 要看 trace，不只看最终回答

OpenAI 的 agent workflow 评测要求：先用 trace 找到失败发生在哪一步，再把失败变成可重复的 case。检查项包括最终回答，也包括中间动作，比如调了哪个工具、参数对不对、handoff 对不对。

这一点对 skill 特别适用，因为 skill 本质就是一段被注入的 workflow。只看最终产物，会漏掉跳过校验但结果碰巧正确的情况。

### 4.4 一个时效信息

截至 2026 年 12 月，OpenAI 托管的 Evals API 和 dashboard 已经在 2026-11-30 下线，官方现在推荐用 Promptfoo 做应用评测。方法论没变，但不要再照着旧 Evals 文档搭管线。

## 5. 可以直接用的评分卡

| 维度 | 指标 | 怎么测 | 建议通过线 |
|---|---|---|---|
| 触发 | should-trigger 命中率 | 10 条真实 prompt 加 `tool_used: Skill` | ≥ 0.9 |
| 触发 | should-not-trigger 误触发 | 10 条近似但不该触发的 prompt | ≤ 1 次 |
| 过程 | 步骤合规 | `tool_order`、diff allowlist、审批/提问记录 | 0 违规 |
| 结果 | 必需断言 | 单测、静态检查、schema、diff | 100% 通过 |
| 结果 | 主观质量 | LLM judge 或盲评 | 相对 baseline 不下降 |
| 成本 | tokens / 时间 / 轮数 | 每次运行记录 | 不超过 baseline 的 2 倍 |
| 增量 | Δ = ON − OFF | 同 case、同模型、同 fixture | Δ > 0，且 OFF 不稳定 |

## 6. 关键点清单

### 应该做

- 先写评测，再写 skill。
- 每个 case 独立 fresh context。
- 每个 case 至少跑 3 次，报告均值和方差。
- 两臂对照，ON 和 OFF 用同一个 fixture、同一个模型、同一个 prompt。
- 确定性的检查优先，judge 只判主观部分。
- 同时检查结果和过程。
- answer key 不进 prompt，也不进 workspace。
- 固定模型和版本，记录到每次报告里。
- 用阈值做 CI 门禁，失败 case 保留下来做回归。
- 定期用新模型重跑，区分模型进步和 skill 退化。

### 应该避免

- 跑一次觉得不错就发布。
- 只测 happy path。
- prompt 里写了答案，两臂都过。
- 只看最终输出，不看过程。
- 没有 baseline，无法归因。
- judge 偏爱长答案，没有校准。
- 测试集过拟合，只有作者自己的三个例子。
- 把无关的 grader 算进 Δ，比如 without-arm 不可能通过的检查。
- 把能力型 skill 的失败直接归因于 skill 内容，而不先排除模型已经学会。

## 7. 常见错误

| 错误 | 后果 | 修法 |
|---|---|---|
| Vibe eval | 发布后才发现不稳 | 先建 case 和断言 |
| 单一 happy path | 边界和失败路径没人管 | 每个 skill 至少一个失败路径 |
| prompt 泄露规则 | 测的是实现，不是 skill | prompt 只描述症状、目标和已知约束 |
| 只看最终输出 | 跳过步骤也能过 | 加 `tool_order` 和 diff 检查 |
| 没有 baseline | 无法判断增量 | ON/OFF 两臂 |
| 单次运行 | 把噪声当信号 | 3 次以上，报方差 |
| judge 偏差 | 长答案得分高 | pairwise、校准、控制长度 |
| 测试集过拟合 | 换 prompt 就崩 | 固定测试集单独留出 |
| 编造总分 | 数字好看但不可解释 | 用 pass/fail 和分项指标 |

## 8. 资料链接

### Claude / Anthropic

- Skill authoring best practices
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
  官方作者指南，含 evaluation-driven development、三个评测场景、progressive disclosure。
- Equipping agents for the real world with Agent Skills
  https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
  概念背景，解释 skill 的三层加载和为什么先建评测。
- Claude Code: Extend Claude with skills
  https://code.claude.com/docs/en/skills
  含 "Evaluate and iterate on a skill" 一节，讲触发和输出要分开测、baseline 对照、skill-creator。
- Claude Code: Test plugins with evals
  https://code.claude.com/docs/en/plugin-evals
  最完整的现成实现，含 WITH/W/OUT/Δ、grader 类型、3 次运行、CI 门禁、成本上限、隔离方式。
- Improving skill-creator: Test, measure, and refine Agent Skills
  https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills
  官方博客，讲 capability uplift 和 encoded preference 两类 skill、blind A/B、description tuning。
- skill-creator 源码
  https://github.com/anthropics/skills/tree/main/skills/skill-creator
  本机也有一份：`~/.agents/skills/skill-creator`，Apache-2.0，含 agent 角色和 eval viewer。

### GPT / OpenAI

- Evaluation best practices
  https://developers.openai.com/api/docs/guides/evaluation-best-practices
  五步流程、三类 evaluator、LLM judge 的偏差和校准、edge case 分类。
- Graders
  https://developers.openai.com/api/docs/guides/graders
  string check、text similarity、score model、Python grader 的具体格式和限制。
- Evaluate agent workflows
  https://developers.openai.com/api/docs/guides/agent-evals
  用 trace 找失败，再把失败变成可重复评测，检查最终回答和中间动作。
- Promptfoo quickstart
  https://developers.openai.com/api/docs/guides/promptfoo-codex
  托管 Evals 下线后的官方推荐路径。

### 补充阅读

- Agent Skills 开放标准
  https://agentskills.io/
  skill 的跨平台格式和目录约定。
- Claude Code: Skills 评测文件格式
  https://agentskills.io/skill-creation/evaluating-skills
  如果打不开，以 Claude Code 文档里的 skill-creator 一节为准。

## 9. 应用到本仓库的 benchmark plugin

前面讨论的 plugin 设计，可以直接对上这些概念：

| 评测概念 | 本仓库的落点 |
|---|---|
| ON / OFF | `--arm on` / `--arm both`，workspace 里放或不放 `.opencode/skills/<id>/` |
| WITH / W/OUT / Δ | 报告里的 `arm`、`pass_rate`、`delta` |
| `tool_used: Skill` | `skill_seen`，只做指示器，不计入 Δ |
| 独立 fresh context | 每个 case 一个临时 workspace，headless 或 TUI |
| 确定性优先 | `checks/grade.py` 先跑 diff、测试、静态检查 |
| 主观质量 | 可选 LLM judge，默认不进门禁 |
| 3 次运行 | `case.json` 的 `runs`，默认 3 |
| 阈值门禁 | CLI 的 `--threshold`，CI 用退出码 |
| answer key 隐藏 | `answer-key.json` 只给 grader，不进 prompt |
| 交互型 skill | adapter 为 `tui`，走现有 tmux kit |

## 10. 下一步

1. 四个 `verify-*` 已经跑通全量 ON/OFF：24 个 case 里 21 个 `Δ=0`。在 scratch HOME、OFF 不提 skill 的干净基线下，有 3 个稳定分开：`go-tight-retry-loop` 和 `py-unbounded-retry`（模型漏 jitter），以及 `ts-error-log-headers`（模型记录 allowlist header，skill 禁止 header）。之前的“Python jitter 是噪声”是旧 OFF 基线造成的假象。下一步是把套件当回归门禁，并保留这 3 个作为增量信号；要补更多增量，需要换“团队约定”类的 case。
2. `code-review` 暂缓。先解决 replay diff（fetch merge base 或应用 PR patch）和隔离（移除 origin、禁用 `gh` 和网络），再恢复。
3. `task-definition` 在另一个 session 单独处理，不纳入这条线。
