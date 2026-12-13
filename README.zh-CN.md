# Docware

Docware 为 AI Coding Agent 仓库增加可执行的项目契约与证据门禁。在本地 Git commit 和 CI 阶段，它能够拦截未申报源码漂移、未映射新增文件、普通启动路径中的破坏性 DDL，以及缺少恢复证据的破坏性迁移。

四个可组合 Skills 负责维护项目侧 Blueprint；可选 Git Hook 与 CI 检查将已确认契约转化为可验证的交付约束。

**代码是运行产物，描述才是软件定义。**
*Living Blueprint 承载软件的规范意图与工程契约，代码承载当前运行实现，测试与验收证据证明两者一致。*

[English](./README.md) | 简体中文

**极简导览**：[60 秒真实示例](#60-秒看懂一次真实迭代闭环) · [快速开始与实操教程](#快速开始与五分钟实操教程) · [常见报错速查](#常见门禁报错与一步排障速查) · [Living Blueprint](#living-blueprintskills-在目标项目中维护的知识结构) · [四个 Skills](#四个-skills-的使用协议任务路由三级变更与写入权限) · [可选工程护栏](#可选工程护栏由宿主环境执行)

Docware 是面向现有 AI Coding Agent 的**四个可组合 Skills 集合**。四个 Skills 指导宿主 Agent 审计代码库、把已确认的软件知识整理为目标项目内的 Living Blueprint、依据它规划变更，并实施与验证代码。Docware 不提供自己的 Agent、模型运行时、上下文管理器、任务调度器、数据库服务或 Dashboard；推理、工具调用、执行与编排均由宿主 Agent 及其原生工具承担。

当团队或个人使用 AI Coding Agent 开发软件时，真正定义产品的知识——业务规则、边界裁决、接口契约、缺陷修正依据与验收标准——极易散落在聊天窗口、过时 PRD、提交说明与个人记忆中。每一次新开 Agent 会话都像「失忆接盘」，随时可能破坏未成文的业务不变量。

Docware 将交付物与 Skills 在目标项目中维护的产物明确分开：四个 Skills 才是产品交付；Living Blueprint 是目标仓库内的文档结构；辅助脚本只服务安装、初始化、检查、打包和可选 Git/CI 护栏。

| 层次 | 在 Docware 中的角色 | 核心载体 |
| :--- | :--- | :--- |
| **1. 核心交付物** | 面向现有 Coding Agent 的四个可组合 Skills：审计、折叠、规划、执行。 | docware-audit · docware-fold · docware-plan · docware-exec |
| **2. 项目侧知识文档结构** | Skills 指导宿主 Agent 在目标仓库中维护的 Markdown 文档结构，不是 Docware 独立服务或运行时。 | **Living Blueprint**（四个活跃层 + 只读历史归档） |
| **3. 可选辅助工具** | 轻量安装、初始化、结构校验、打包工具，以及可选 Git/CI 护栏；不替代宿主 Agent 的原生能力。 | 安装器 · Python 脚本 · 可选 L1-L3 护栏 |

*注：`README.zh-CN.md` 与 `README.md` 作为同一份产品定义的双语镜像同步维护，保持参数、能力范围与边界承诺完全一致。*

## 60 秒看懂一次真实迭代闭环

假设你对 Coding Agent 说：*「把未支付订单的允许取消时间从 30 分钟缩短到 15 分钟，取消后立即释放预占库存。」*

没有 Docware 时，Agent 会自行猜测未说明的边界条件，直接去代码里改常量，旧需求文档仍写着 `30 分钟`，修改依据留在今天的聊天窗口里。下周新开一个会话，另一个 Agent 读到旧文档，又把代码「修」回了 `30 分钟`。

使用 Docware（默认 `solo` 单人直通模式）：

1. **先核对业务歧义，再原地折叠规范意图（`docware-fold`）**：先比对第一层既有规则，发现未明确的业务语义（*「15 分钟从下单起算还是支付失败起算？已进入支付回调中的订单能否取消？存量未结订单是否追溯适用？」*）先向你确认，**绝不自行脑补业务规则**。确认后将 `01-活态产品终态书/` **原地更新**为 `15 分钟`（零历史补丁废话），同时在 `02-认知演进与避坑账本/` 记录被替代的 `30 分钟` 旧规、变更日期与业务原因。
2. **锁定确定性契约（`docware-plan`）**：在 `03-确定性契约与验收标尺/` 锁定 `POST /orders/{id}/cancel` 超时返回 `409 ORDER_CANCEL_WINDOW_EXPIRED`、状态跃迁 `PENDING_PAYMENT -> CANCELLED` 及完整五列判据 `**AC-04**`，在 `04-实时构建状态快照/` 生成演进卡 `MIG-04` 并跑通 `check_blueprint_health.py`（`exit 0`）。
3. **受控实现与证据封存（`docware-exec` -> `docware-fold`）**：按契约修改代码与单测，跑通仓库测试（`exit 0`）与 `check_blueprint_health.py`（`exit 0`），将精确测试命令与退出码回写第四层封存 `**AC-04**`。
4. **下周新会话零聊天记录接管**：无论换用 Claude Code、Codex、Antigravity、Cursor 还是 Copilot，新会话从 `AGENTS.md -> Living Blueprint` 即可直接读到现行 `15 分钟` 规则、`30 分钟` 退役依据、精确的 `409` 错误契约以及验证 `AC-04` 的实测锚点。

## 快速开始与五分钟实操教程

**交付形态与环境要求**：Docware 是纯本地、零后台常驻进程、零第三方依赖的 **4 套 Markdown Agent Skills + Python 标准库辅助脚本**（无需 `pip install` 或 `npm install`）。
- **Python**：最低兼容 `3.9+`（仅依赖 Python 标准库）。
- **Git**：启用可选 `L2/L3` 合并树物理门禁时要求 `Git 2.38+`。

```bash
# 环境自检与获取仓库
python3 --version && git --version
git clone https://github.com/<你的用户名>/docware.git
cd docware
```

### 路径 A：5 秒免配置本地沙盒实测（无需启动 AI Agent）

首次接触项目时，可直接运行内置的 [InvoiceHub 可复现集成演示](./examples/invoice-hub/README.md)，在临时隔离 Git 沙盒中自动走完「5 轮代码与契约同步演进 + 契约常量漂移拦截 + 启动路径破坏性删表拦截」全流程：

```bash
python3 examples/invoice-hub/run_demo.py
```

看到如下输出即代表本机环境与全部核心门禁工作正常：

```json
{
  "evolution_rounds_passed": 5,
  "contract_drift_blocked": true,
  "startup_destructive_ddl_blocked": true,
  "overall": "PASS"
}
```

### 路径 B：在真实项目中配合 AI Coding Agent 端到端实操

#### 第 1 步：将 Docware 安装到你的目标代码仓

```bash
# 安装 4 个 Skills 与 L1 多 Agent 启动路由（若希望一步装好 Git pre-commit 与 CI 门禁，可在初始化蓝图后加 --install-gates）
./install.sh -p /path/to/your/repo -a agy,claude,codex,cursor --lang zh

# （可选纯命令行方式）直接初始化内嵌 Living Blueprint 并执行首次健康巡检；
# 也可跳过此步，在下一步直接让 Coding Agent 先做代码审计再自动初始化
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root /path/to/your/repo/blueprint \
  --topology embedded \
  --lang zh \
  --name "MyService" \
  --write-thin-pointers
python3 /path/to/your/repo/blueprint/scripts/check_blueprint_health.py
```

#### 第 2 步：在你的 Coding Agent（Claude Code / Codex / Antigravity / Cursor）中复制发送提示词

在 `/path/to/your/repo` 打开你的 AI Coding Agent，按真实生命周期直接发送以下提示词：

1. **首轮接管只读审计（触发 `docware-audit`，零文件改动）**：
   ```text
   请按仓库规约接管并只读审计当前项目：识别项目实际运行形态与最低兼容环境版本，摸清现行代码与既有文档的所有冲突，并给我有界拍板清单。
   ```
2. **确认业务裁决并完成建档（触发 `docware-fold`）**：
   ```text
   按你的审计拍板如下：以当前运行代码行为为准，采用 embedded 中文活态蓝图，启用物理 Git/CI 门禁与真实测试门禁。请完成蓝图初始化、旧散落文档归档至第 99 层、契约映射、面向人类使用者的根 README 快速开始教程更新，并通过健康巡检后提交基线。
   ```
3. **日常需求与契约演进（自动串联 `Fold -> Plan -> Exec -> Fold` 与单向门保护）**：
   ```text
   新需求：将未支付订单的自动取消窗口从 30 分钟缩短为 15 分钟，并同步更新契约、验收单测、对账回执与 README 说明后提交。（若触及 auth/ 或 migrations/ 等高风险单向门路径，Agent 会自动停机挂起待你批准具体 scope 后再施工。）
   ```
4. **下周新开会话（或换另一个 Agent 工具）零上下文接管**：
   ```text
   请按项目蓝图规约查看第四层当前断点与待办卡片，继续推进下一项功能并跑通全部验证门禁。（新会话无需历史聊天记录，且常规任务严禁读取第 99 层冷归档。）
   ```

### 目标项目的“三面同源、人机分流”文档定位

接入 Docware 后，目标仓库不堆砌重复的 `docs/DEVELOPER_GUIDE.md` 或多份增量补丁文档，而是保持三面清晰分工、单一事实源：

| 文档载体 | 主要读者 | 核心承载内容 | 防脑裂与维护边界 |
| :--- | :--- | :--- | :--- |
| **`README.md`**（仅超长时拆出 `docs/USER_GUIDE.md`） | **人类使用者、评估者、新成员** | 明确运行形态（库 / CLI / HTTP 服务）、环境要求、**可一键复制跑通的快速开始示例**、直白表述的**当前实际生效业务规则与权限表**、常见报错排查 | 不泄漏未获批的 `MIG-xx` 在途目标或内部门禁术语；在 `docware-fold` 收尾时与代码同步核验 |
| **`AGENTS.md`**（及 IDE 桥接文件） | **AI Coding Agent** | 启动路由薄指针、五条件三级分流、第 99 层冷归档禁读红线、门禁命令 | 仅服务 Agent 路由，普通使用者无需阅读即可使用软件 |
| **`blueprint/01..04`** | **架构师、开发者、AI Agent** | 第一层存纯业务终态；第二层存决策取舍与红线；**第三层直接承担开发者架构、模块分布、接口契约与五列 `AC-xx` 标尺**；第四层存 `MIG-xx` 在途卡与对账回执 | 唯一规范与架构真源；第九十九层仅做退役冷归档 |


## v1.5.0 契约映射与提交回执

启用可选 L2/L3 门禁后，代码变更必须与项目侧契约映射完成对账。这是明确的治理步骤，不能用聊天总结代替：

- `contract-map.json` 将已确认契约映射到源码路径、文档锚点、验收编号，以及可选的源码断言。
- `reconciliation.json` 是只追加的证据账本。每条回执记录精确变更路径、明确的 disposition 与 reason、验证证据，以及本次更新的文档锚点。
- `record_receipt.py` 自动收集暂存路径、检查新增源码是否命中 `code_globs` 或 `exclude_globs`，并追加回执。它不会替人决定业务分类或理由。

在目标项目安装可选门禁：

```bash
./install.sh -p /path/to/your/repo -a agy,claude,codex,cursor --lang zh --install-gates
```

代码暂存后生成回执：

```bash
python3 /path/to/your/repo/blueprint/scripts/record_receipt.py \
  --root /path/to/your/repo/blueprint \
  --repo /path/to/your/repo \
  --disposition no_doc_impact \
  --reason "仅内部重构，外部可观察行为没有变化。" \
  --verify-cmd "python3 -m unittest discover -s tests"
```

`disposition` 和 `reason` 必须显式选择。可以重复传入 `--verify` 添加证据引用，重复传入 `--verify-cmd` 执行验证命令（退出码必须为 `0`），并对每个发生变化的规范蓝图锚点传入 `--docs-updated`。新增源码未映射时，必须先通过 `docware-plan` / `docware-fold` 更新 `code_globs` 或 `exclude_globs`，不能等提交时才绕过门禁。

### 本地 L2 与 CI L3 的职责边界

- **L2 本地门禁**检查当前暂存增量。普通提交的回执必须与该提交的变更路径精确一致。有冲突的合并在人工解决后，检查器比较 Git 自动合并树与解决后的暂存树，只要求为代码/规范文档的解决增量提供独立回执，并将 `base_commit` 绑定到合并提交的第一父 SHA。若只冲突 `reconciliation.json`，应合并双方回执账本，不重复创建业务回执。
- **自动合并钩子转发**也有专门处理：Git 运行 `pre-merge-commit` 时可能尚未写出 `MERGE_HEAD`。若仓库钩子链将其转发到 `pre-commit`，Docware 会识别 `GIT_REFLOG_ACTION=merge ...`，比较自动合并树与暂存树，避免把多提交分支误判成单次普通提交。
- **L3 CI 门禁**逐提交检查完整 PR 或 Push 区间。`git commit --no-verify` 只能绕过本地 Hook，不能绕过受保护分支上的必需 CI 状态检查。应开启 Required Status Checks 与人工评审。

合并树校验要求 **Git 2.38 或更新版本**。破坏性迁移还必须具备有效、按路径限定的人类审批，以及 `data_preservation`、`idempotency`、`rollback_plan` 三项恢复证据。`--run-gates` 使用 `shell=False` 执行配置的 argv 数组，不会把未经拆分的 shell 命令字符串变成可信命令。注意：这些门禁实际运行在各受管仓库的当前工作树，而不是临时物化的 Git 暂存快照。若同一文件存在部分暂存，测试可能读到未暂存内容；不能将其结果当成暂存版本的验证证据，应先把该文件完整暂存。

### 常见门禁报错与一步排障速查

| 门禁报错代码 | 直白含义 | 一步解决方法 |
| :--- | :--- | :--- |
| `[CODE_DOC_SYNC_REQUIRED]` / `[DOC_CODE_SYNC_REQUIRED]` | 本次暂存的代码或规范文档变更尚未登记匹配当前父提交 SHA 与精确变更路径的对账回执 | 先 `git add` 完整暂存本次变更文件，再运行 `record_receipt.py` 显式填写 `--disposition`、`--reason` 与 `--verify-cmd` |
| `[UNMAPPED_NEW_CODE_FILE]` | 新增的源码文件既未归属任何契约的 `code_globs`，也未列入 `exclude_globs` | 在第三层 `contract-map.json` 中将该新路径纳入对应契约的 `code_globs`（或确属非业务辅助文件时加入 `exclude_globs`）并一并暂存 |
| `[CONTRACT_ASSERTION_DRIFT]` | 源码常量或关键片段违背了已确认契约（`authority: confirmed` 且 `aligned`）的 `source_assertions` | 若属误改代码，恢复对应实现；若属合法业务变更，先经 `docware-fold` / `docware-plan` 同步更新蓝图描述、契约断言与回执 |
| `[ONE_WAY_DOOR_BLOCKED]` | 增删改移了 `auth/`、`security/`、`migrations/`、`DROP/ALTER TABLE` 或受保护 CI 工作流，但缺少人工按路径范围批准 | 请负责人确认风险后，在第四层对应活跃 `MIG-xx` 卡写入具体路径锚点批准（如 `approved_by_human(@owner, 2026-12-13, scope: auth/rbac.py)`） |
| `[BOOT_PATH_DESTRUCTIVE_DDL]` / `[MIGRATION_DATA_PRESERVATION_MISSING]` | 在常规启动 `schema.sql` 中写了删表/删列语句，或一次性破坏性迁移卡缺少数据保全三要素 | 将破坏性 DDL 移至 `migrations/` 一次性脚本，并在已获批的 `MIG-xx` 卡补齐非空的 `data_preservation`、`idempotency` 与 `rollback_plan` |
| `[GIT_CHECK_ERROR] ... Git 2.38+` | 本机或 CI Runner 的 Git 版本低于 `2.38`，无法执行无损合并树比对 | 将 Git 升级至 `2.38` 或更高版本（`git --version`）后重试 |

## Living Blueprint：Skills 在目标项目中维护的知识结构

```text
<Project>-Blueprint/                 # 或单仓内嵌模式下的 <repo>/blueprint/
├── blueprint.manifest.json          # 工程拓扑、collaboration_mode (solo|team)、受管仓与门禁阈值
├── AGENTS.md                        # 蓝图根规约（内嵌模式下代码仓根目录放置 <=30 行薄指针 ../AGENTS.md）
├── 01-活态产品终态书/                # 第一层：纯自然语言描述当前生效产品行为与统一术语（零代码/零表名）
├── 02-认知演进与避坑账本/            # 第二层：被替代旧规、否决方案原因与实战红线（保留历史决策追溯）
├── 03-确定性契约与验收标尺/          # 第三层：技术栈基线、交互骨架、领域状态机、接口契约与五列 AC-xx 矩阵
├── 04-实时构建状态快照/              # 第四层：<=100 行焦点看板、四列 AC 封存表与 MIG-xx 演进卡
├── 99-历史归档与过程留痕/            # 第九十九层：退役文档冷归档区，常规任务严禁打开读取或作为现行依据
└── scripts/
    ├── check_blueprint_health.py    # L2 结构完备性、AC 表格深度校验、影子文档与按卡范围单向门检查器
    ├── install_gates.py             # 可选 L2 Git pre-commit 钩子与 L3 多提交 CI 门禁安装器
    └── record_receipt.py            # embedded / standalone 蓝图的暂存路径回执辅助工具
```

### 三种工程事实与冲突裁决机制

真实软件工程中同时存在三种事实，且随时可能产生偏差：

- **规范意图（第一层）**：产品按业务定义**应该**做什么。
- **工程契约（第三层）**：状态机、接口字段与五列 `AC-xx` 判据规定系统**如何实现与验收**。
- **运行事实（代码与测试）**：当前代码库在真实运行中**实际**表现出的行为（审计时严格区分 `runtime_verified` 实测证据与 `static_code_read_only` 静态读码推演）。

当**运行事实**与**蓝图描述**不一致，或新需求存在未确认的业务边界时，严禁任何一方静默覆盖或由 Agent 自行脑补：统一通过 `docware-audit` 或 `blocked_by_spec_gap` 暴露为有界拍板卡（Ruling Card），人工裁决后由 `docware-fold` 更新规范知识或由 `docware-plan` -> `docware-exec` 修复代码回归。

### 原地折叠与历史可追溯的双重保障

`docware-fold` 将相关知识层作为一次完整的知识变更协同更新，并在交接前验证结构一致性：

- **禁止无依据静默覆写**：唯有明确的用户新需求、已确认的 `Ruling Card` 或经核实的缺陷裁决，才允许改写既有第一层规则。
- **当前终态干净 + 重大替代必留痕**：第一层原地覆写保持零历史补丁噪音；凡是**替换或推翻**既有业务规则/契约，必须同步在**第二层（`00-重大取舍与否决方案录.md`）**记录「被替代旧规、替代原因、决策日期与来源」，并在**第四层（最近 5 次蓝图折叠记录）**留痕。

## 四个 Skills 的使用协议：任务路由、三级变更与写入权限

### 1. 三条生命周期路由主干

| 入口场景 | 标准工作路径 | 解决的问题 |
| :--- | :--- | :--- |
| **新接手 / 存量老项目接管** | `docware-audit` -> `docware-fold` | 只读摸底现行代码与散落文档差异（标注证据可信度与测试盲区），每轮最多 5 题拍板，初始化蓝图（缺少可运行测试门禁时传入 `--require-smoke-gate` 条件生成 `MIG-00` 冒烟卡） |
| **常规功能与契约演进** | （触及第一层变化先 `docware-fold`）-> `docware-plan` -> `docware-exec` -> `docware-fold` | 先确认业务歧义、锁定第三层契约与 `AC-xx` 再写代码，实测通过后回写证据封存 |
| **缺陷修复与描述漂移校准** | （归因存疑先 `docware-audit`）-> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold` | 先裁决是描述过时还是代码缺陷，再同步修正契约、代码与验收证据 |

### 2. 三级变更复杂度（五条件轻量准入红线）

改按钮文案不该背负完整演进卡负担，但仅看「改没改文档文字」会让悄悄改变鉴权默认分支或缓存/异常语义的代码绕过 `Plan`。因此轻量通道必须同时满足 **5 条硬红线**：

- **轻量变更（Lightweight）**：免建新 `MIG-xx` 演进卡，直接修改并跑通既有门禁；**必须同时满足全部 5 个条件**：
  1. 零第一层业务规则、角色权限或标准术语变更；
  2. 零第三层 API 路径/字段、状态机跃迁或 `AC-xx` 判据变更；
  3. **不改变既有 `AC-xx` 已覆盖的任何可观测行为边界**（如默认鉴权分支、异常返回语义、缓存过期或后台任务调度逻辑）；
  4. 仅限单一代码仓局部修改（无跨仓消费者波及）；
  5. 增、改、移、删（`ACMRD`）全量路径均不命中 `guardrails.one_way_door_patterns`（默认内置 `migrations/`、`alembic/`、`prisma/migrations`、`DROP TABLE`、`ALTER TABLE`、`auth/`、`security/` 7 项高危规则，项目可按需扩展如 `openapi.json`）。
- **标准变更（Standard）**：`docware-plan` 锁定第三层契约与完整五列 `AC-xx` 并建卡 -> `docware-exec` 实现与验证 -> `docware-fold` 写入证据封存。
- **高风险变更（High-Risk）**：完整建 `MIG-xx` 卡 + **契约先行双波次**（生产者 Wave 1 导出并验证契约后消费者 Wave 2 方可开工）及/或第四层**按卡带具体路径锚点的单向门人工批准**（`单向门已批准(@owner, YYYY-MM-DD, scope: <paths>)` 或 `approved_by_human(...)`，`scope` 必须包含至少一个不含通配符的具体目录或文件名段）。

### 3. 写入权限矩阵、交接铁律与熔断重置协议

| 蓝图目标层 | 唯一授权写入者 | 职责边界 |
| :--- | :--- | :--- |
| **第一层（活态产品终态书）** | **仅 `docware-fold`** | 纯业务终态定义；`Audit`、`Plan`、`Exec` 严格只读 |
| **第二层（认知演进与避坑账本）** | **仅 `docware-fold`** | 被替代旧规、否决方案依据与实战红线 |
| **第三层（确定性契约与验收标尺）** | `docware-fold` / `docware-plan` | 业务方向变化由 `docware-fold` 跨层同步；既定业务边界内的技术契约与五列 `AC-xx` 由 `docware-plan` 锁定 |
| **第四层（实时构建状态快照）** | `docware-plan` / `docware-exec` / `docware-fold` | `Plan` 定义卡片依赖与执行顺序；`Exec` 持久化门禁尝试记录；**`Fold` 负责带实测证据的最终 `AC-xx` 封存** |
| **第九十九层（历史归档）** | **仅 `docware-fold`** | 退役历史材料与升级前自定义脚本备份只读封存区 |

- **跨阶段交接铁律**：谁修改了蓝图（无论 `Fold` 还是 `Plan`），**必须在交接前让 `check_blueprint_health.py` 跑出 `exit 0`**；未过健康门禁的卡片一律不得进入 `docware-exec`。
- **停机与熔断重置协议**：
  - **`blocked_by_env`**：外部数据库、凭据、网络或工具链缺失时在第 0 次直接停机上报，不消耗修复重试次数。
  - **`circuit_broken`**：确定性门禁每次失败均将「命令 + 退出码 + 根因」持久化写入第四层演进卡，第 2 次修复仍失败即停机锁定 `circuit_broken`。
  - **`circuit_reset`（禁止删历史归零）**：严禁直接删除失败记录重置计数；恢复执行必须在卡片追加 `circuit_reset` 四要素记录（`original_failing_gate`、`prior_root_cause`、`new_strategy`、`reset_approved_by` + 时间戳）。

## 效果度量：精益六环追溯链与双核心指标

Docware 不强制发明六套繁琐编号，而是用**两套蓝图编号（`**AC-xx**` + `MIG-xx`）配合原生 Git 与实测锚点**实现零冗余的完整六环可追溯：

`原始需求/裁决来源（第二/四层折叠记录）` $\rightarrow$ `已确认业务定义（第一层）` $\rightarrow$ `技术契约与五列 AC-xx（第三层）` $\rightarrow$ `实际代码变更（MIG-xx + Git SHA）` $\rightarrow$ `门禁实测（命令 + exit 0）` $\rightarrow$ `带证据封存（第四层 AC-xx，受 [AC_UNVERIFIED_SEAL] 校验）`

1. **蓝图闭环验收交付率（Blueprint Closed-Loop Verified Delivery Rate）**：
   $$\text{蓝图闭环验收交付率} = \frac{\text{具备完整六环追溯证据的已验收变更}}{\text{全部已验收的行为或契约变更}}$$
2. **跨会话无损接管成功率（Cross-Session Takeover Success Rate）***（并列核心知识指标）*：全新 Agent 会话在不读取历史聊天记录的前提下，仅凭仓库内蓝图描述准确接续开发并通过验收的比例。

配套三项诊断指标：**描述覆盖率**、**Agent 首次验收率**、**描述漂移率**。关于单张 `MIG` 含多个 `AC` 的计量权重、回滚扣减以及跨会话无损接管盲测协议，详见 [METRICS.md](./METRICS.md)。

## 可选工程护栏（由宿主环境执行）

### 1. 默认 `solo` 单人直通、`team` 协同与外部工具解耦

- **`solo` 模式（默认）**：当前 Agent 会话直接认领 `unassigned` 演进卡，在同一闭环内走完 `Plan -> Exec -> Fold`。
- **team 模式（按需开启）**：Docware 只定义卡片归属边界和回执格式；由用户和宿主 Coding Agent 使用宿主平台原生的 Worker、工作树与任务工具。Docware 不启动或调度 Worker。
- **外部工具解耦**：第 1–3 层保持为可移植的 Markdown 文档，可按需链接 Jira、Linear 等跟踪工具。Docware 不要求、也不规划建设数据库、跨仓索引服务或外部编排器。

### 2. 四类验证职责分离与 `L1-L3` 三级约束边界

Docware 明确拆分四类检查职责，不让单一静态脚本越界承诺它做不到的事：

| 检查类别 | 负责机制 | 实际验证范围 |
| :--- | :--- | :--- |
| **Structural Integrity（结构完整性）** | `check_blueprint_health.py` | 必需文件、禁用词、第一层补丁词与代码泄漏、行数上限、`AC-xx` 深度表格校验（`[AC_DUPLICATE]`、`[AC_INCOMPLETE]`、`[AC_PARITY]`、`[AC_UNVERIFIED_SEAL]`）、影子需求文档（`[ROGUE_SPEC_FILE]`）及覆盖 `ACMRD` 增删改移的具体路径范围单向门隔离（`[ONE_WAY_DOOR_BLOCKED]`、`[ONE_WAY_DOOR_INVALID_SCOPE]`） |
| **Contract Consistency（契约一致性）** | 生产者契约导出 + 消费者类型校验 | 后端实际路由/Schema 与前端或调用方客户端的字段级一致 |
| **Knowledge Quality（知识语义质量）** | `docware-audit` / `docware-plan` + 人工拍板 | 业务边界是否遗漏、`AC-xx` 是否真正覆盖核心业务规则 |
| **Runtime Conformance（运行符合度）** | 各代码仓单元、集成与端到端测试套件 | 软件真实运行行为是否符合锁定的契约与 `AC-xx` 预期结果 |

| 护栏等级 | 载体 | 诚实能力与边界 |
| :--- | :--- | :--- |
| **L1** | `AGENTS.md` + 14 类原生规则全桥接 | 非破坏式维护根 `AGENTS.md` 受控块（豁免 30 行薄指针上限）、`@./AGENTS.md` 导入（`CLAUDE.md`、`GEMINI.md`）、共享指引块（`.github/copilot-instructions.md` 摒弃无效 `@../AGENTS.md`，以及 `.trae/rules/project_rules.md`）与独立 `alwaysApply` / `always_on` 规则文件；内置安装事务原子回滚与 `.agents/.docware-install.json` 受控块手改保护（需 `--force` 方可覆盖）。属提示词级软引导。 |
| **L2** | `check_blueprint_health.py` + Git `pre-commit` 钩子（`install_gates.py`） | **严格 Fail-Closed**（`PASS` 退出 `0`、`VIOLATION` 退出 `1`、无效 Git 区间或仓库异常报 `[GIT_CHECK_ERROR]` 退出 `2`）。兼容标准钩子、Git Worktree 与 `core.hooksPath`，拦截 `ACMRD` 全量违规（含 `git rm` 高危删除、跨卡串用、越界扩权及 `*` / `**/*` / `**/**` 等无字面锚点的全局通配作弊）。提供面向个人与低摩擦协作的**本地审批声明**（`approved_by_human(@owner, 日期, scope: ...)`），本地可被 `--no-verify` 跳过且不验证审批人真实身份。 |
| **L3** | `.github/workflows/docware-blueprint-gate.yml` + 分支保护 | **严格 Fail-Closed**：覆盖 PR `base..head`、多提交 `event.before..sha` 及切分零增量新分支（`ZERO_DELTA=1`）与初始全量扫描；`standalone` 多仓模式下通过 `vars.DOCWARE_BLUEPRINT_REPO` 自动检出兄弟蓝图仓，若缺失检查器立即报 `[MISSING_BLUEPRINT_CHECKER]`（`exit 2`）硬失败而非静默跳过。高风险生产项目应开启 GitHub Required Reviews 与 `CODEOWNERS`，以绑定具体 Commit SHA 的**平台身份审批**作为强制准入证据。 |

## 安装参数、发布包校验与兼容性参考

### 本地安装器与分发包一致性校验

```bash
# 全局安装：自动探测本机 ~/ 已安装的 Agent，或指定海外 / 国内（-a cn）目标
./install.sh
./install.sh -a agy,claude,codex,orca,cursor,copilot
./install.sh -a cn

# 项目级安装：安装技能 + L1 多入口桥接 + L2/L3 Git 钩子与多提交 CI 工作流
./install.sh -p /path/to/your/project -a agy,claude,codex,cursor,copilot,trae-cn --lang zh --install-gates

# 查看列表、空跑预览（--dry-run）、跳过 L1 桥接（--no-agents-md）或无损卸载（--uninstall）
./install.sh --list
./install.sh -p /path/to/your/project -a agy,claude,codex --lang zh --dry-run
./install.sh -p /path/to/your/project -a agy,claude,codex --no-agents-md
./install.sh -p /path/to/your/project -a agy,claude,codex,cursor,copilot,trae-cn --uninstall

# 生成 gitignored 的 dist/ ZIP 分发包与 SHA-256 清单，并逐字节校验与最新源码完全一致
python3 scripts/package_zips.py
python3 scripts/package_zips.py --verify
```

Windows PowerShell 与生态安装器：

```powershell
.\install.ps1 -Agent "agy,claude,codex,trae-cn,codebuddy,qoder"
.\install.ps1 -Project "C:\workspace\my-app" -Agent "agy,claude,codex,cursor,copilot" -Lang zh -InstallGates
```

```bash
npx skills add <你的用户名>/docware
agy plugin install https://github.com/<你的用户名>/docware.git
```

### 多代码仓并列拓扑（`standalone`）初始化与既有蓝图安全升级

```bash
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --topology standalone \
  --lang zh \
  --name "MyProduct" \
  --managed-repo ../myproduct-backend \
  --managed-repo ../myproduct-frontend \
  --write-thin-pointers \
  --install-gates

# 无损升级未手改的捆绑脚本与 checker_min_version（不改动第 1-4 层文档；本地改过的脚本受 .docware-scripts.json 保护，需加 --force 先备份至第 99 层）
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --upgrade-scripts \
  --install-gates
```

### 安装路径适配：29 个目标（不等于 29 个端到端认证）

29 个目标的准确含义是 **28 个具名宿主目录适配器 + 1 个通用 .agents/skills/ 目录规范**。它表示安装器知道技能应该放在哪里，不代表所有宿主版本均已完成技能原生发现、加载、调用和完整工作流的端到端验证。

| 证据类别 | 验证范围 | v1.5.0 对外口径 |
| :--- | :--- | :--- |
| **端到端宿主验证** | 指定宿主及版本能够发现并加载技能，在干净上下文中完成工作流，且保留实测证据 | 不宣称 29 个宿主均已端到端认证。只有留存日期、版本、命令和结果的宿主才能加入已验证清单。 |
| **安装路径适配** | 安装器能将技能包放入宿主约定的目录 | 下表列出 28 个具名适配器 + 1 个通用目录规范。 |

#### 已登记的安装路径适配器（28 个具名目标 + 1 个通用规范）

| 分组 | 已注册目标 |
| :--- | :--- |
| **海外及通用主力（17）** | Antigravity (`agy`)、Claude Code (`claude`)、OpenAI Codex (`codex`)、Gemini CLI (`gemini`)、Orca (`orca`)、Cursor (`cursor`)、OpenCode (`opencode`)、Windsurf (`windsurf`)、GitHub Copilot (`copilot`)、Cline (`cline`)、Roo Code (`roo`)、Kilo Code (`kilo`)、Continue (`continue`)、Goose (`goose`)、Kiro (`kiro`)、OpenHands (`openhands`)、Trae 国际版 (`trae`) |
| **国内主力（`-a cn`，11）** | Trae 国内版 (`trae-cn`)、腾讯云 CodeBuddy (`codebuddy`)、腾讯 WorkBuddy (`workbuddy`)、阿里 Qoder (`qoder`)、通义灵码 (`lingma`)、通义千问 Qwen Code (`qwen`)、Kimi CLI (`kimi`)、心流 iFlow (`iflow`)、华为云 CodeArts (`codearts`)、DeepSeek Harness (`dsh`)、百度文心快码 (`comate`) |
| **通用开放标准（1）** | `.agents/skills/` (`universal`) |

### 自动化验证与架构决策记录

```bash
python3 -m unittest discover -s tests -v
```

- [GLOSSARY.md](./GLOSSARY.md)：软件知识模型、精益六环追溯、五条件三级分流与 `L1-L3` 领域术语表。
- [METRICS.md](./METRICS.md)：双核心指标的严谨统计口径与跨会话无损接管盲测协议。
- [ADR-0001](./docs/adr/0001-four-role-orthogonal-skills-without-orchestrator-lockin.md)：四个正交生命周期 Skill 与编排器解耦。
- [ADR-0002](./docs/adr/0002-manifest-driven-dual-topology-and-mandatory-smoke-gate.md)：清单驱动的 `standalone` / `embedded` 双拓扑与条件触发 `MIG-00` 冒烟工作流规则。
- [ADR-0003](./docs/adr/0003-project-agents-md-entrypoint-and-native-bridges.md)：`L1` 护栏：项目级 `AGENTS.md` 受控入口与多 Agent 原生规则全桥接。
- [ADR-0004](./docs/adr/0004-physical-git-and-ci-blueprint-gates.md)：`L2 & L3` 护栏：覆盖 `ACMRD` 的按卡具体路径范围单向门隔离、深度 `AC` 校验与多提交 CI 门禁。

## 开源协议

MIT License
