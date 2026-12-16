# Docware

**代码是运行产物，描述才是软件定义。**
*`MEMORY.md` 承载跨 Agent 实时热记忆，`docs/specs/` 承载日常在途设计，`Living Blueprint` 承载定型产品规范与确定性契约，测试与回执证据证明代码与描述一致。*

[English](./README.md) | 简体中文

**快速导览**：[快速开始](#快速开始) · [日常极简命令速查](#日常极简-docware-命令速查) · [60 秒迭代示例](#60-秒看懂一次真实迭代闭环) · [项目知识结构](#living-blueprint-与三层知识目录结构) · [四个 Skills 协议](#四个-skills-的路由三级分流与写入权限) · [门禁回执与报错速查](#可选契约门禁提交回执与排障速查) · [安装与兼容参考](#高级安装多仓拓扑与兼容性参考)

Docware 是面向现有 AI Coding Agent 的**四个可组合 Skills + 极简 `docware` 命令行工具**（纯本地 Markdown + Python 标准库，零后台常驻进程、零第三方依赖）。它不提供自有 Agent 运行时、调度器或数据库，所有推理与工具执行均由宿主 Agent 原生承担。

使用多款 Coding Agent 开发项目时，业务规则、踩坑红线与未完任务极易散落在聊天窗口和各家工具的私有记忆目录中，换一个窗口就像“失忆接盘”。Docware 用**三层渐进式结构**解决这一问题，同时确保**日常改代码零繁琐折腾**：

| 治理层级 | 仓库载体 | 日常使用频率与职责 |
| :--- | :--- | :--- |
| **Tier 1 · 跨 Agent 共享热记忆** | `MEMORY.md`（`<= 8 KB`）+ `docs/memory/` | **每轮自动写穿**：接管 Claude Code、Gemini、Codex、Antigravity、Cursor、Kiro、WorkBuddy 等宿主私有记忆，超 20 条或超 8 KB 自动按月归档，换任何 Agent 零失忆接手。 |
| **Tier 2 · 日常在途任务规格** | `docs/specs/INDEX.md` + `SPEC-*.md` | **多轮特性拉扯**：在 `draft -> in_progress -> verified` 状态间自由迭代，**免除每轮对话都折叠蓝图或登记提交回执的负担**。 |
| **Tier 3 · 活态工程蓝图与物理门禁** | `blueprint/01..04` + 可选 Git/CI 门禁 | **里程碑定型封存**：仅在特性验收定型（`verified -> folded`）或变更业务不变量/高危单向门时原地折叠，在本地 Commit 与 CI 拦截未申报源码漂移、未映射新文件与破坏性 DDL。 |

*注：`README.zh-CN.md` 与 `README.md` 作为同一份产品定义的双语镜像同步维护，保持参数、能力范围与边界承诺完全一致。*

## 快速开始

**环境要求**：`Python 3.9+`（仅用标准库，无需 `pip install` 或 `npm install`）；启用可选 `L2/L3` 合并树物理门禁时要求 `Git 2.38+`。

```bash
git clone https://github.com/Digital-Teammates/docware.git
cd docware
```

### 第 1 步：两条命令完成本机安装与项目接入

```bash
# 1. 本机装一次：自动把 4 个 Skills 装入本机已检测到的所有 Agent，并生成全局 `docware` 命令（~/.local/bin/docware）
./install.sh

# 2. 进入你的项目，一条命令接入（自动识别中/英文、同步多 Agent 规则桥接 + MEMORY.md + 宿主记忆薄指针 + 内嵌 blueprint/）
cd /path/to/your/repo
docware init                  # 完整接入（加 --gates 可同步开启 Git pre-commit 与 CI 门禁）
# 或：docware init --lite     # 轻量接入（仅开启跨 Agent 共享 MEMORY.md + docs/specs/，暂不建四层蓝图）
# 或直接在 docware 目录执行：./install.sh /path/to/your/repo --init
```

### 第 2 步：在任意 Coding Agent 中直接说自然语言

打开项目目录下的任意 AI Coding Agent，**日常开发无需手敲底层脚本**：

1. **存量项目首次只读摸底（触发 `docware-audit`，零文件修改）**：
   ```text
   请按仓库规约只读审计当前项目：识别实际运行形态与最低兼容环境版本，摸清现行代码、散落文档与私有记忆的冲突，并给我拍板清单。
   ```
2. **确认裁决并对齐基线（触发 `docware-fold`）**：
   ```text
   以当前运行代码行为为准，启用物理 Git/CI 门禁与真实测试门禁，将旧散落文档归档至第 99 层，补齐契约映射与根 README 快速开始教程，并通过健康巡检。
   ```
3. **日常演进与跨 Agent 接力（自动三档分流）**：
   - **修小 Bug / 内部重构**：直接提需求，Agent 走五条件轻量通道改码并自动写穿 `MEMORY.md`，零蓝图折叠开销。
   - **新特性多轮设计**：让 Agent 在 `docs/specs/` 建在途规格书推进实现，里程碑验收通过后再折入 `blueprint/`。
   - **换另一个 Agent 接手**：新开会话直接说 `“继续推进当前在途任务并跑通验证门禁”`（自动读取 `MEMORY.md` 与 `docs/specs/INDEX.md`，常规任务严禁读取 `99-*` 冷归档）。

### 5 秒免配置沙盒实测（无需启动 AI Agent）

想在不碰任何现有仓库的前提下先验证门禁效果，可直接运行内置的 [InvoiceHub 可复现集成演示](./examples/invoice-hub/README.md)，在临时隔离 Git 沙盒中自动跑完「5 轮契约演进 + 常量漂移拦截 + 启动删表拦截」：

```bash
python3 examples/invoice-hub/run_demo.py
# 预期输出包含 "evolution_rounds_passed": 5, "contract_drift_blocked": true, "overall": "PASS"
```

## 日常极简 `docware` 命令速查

平时直接跟 Agent 对话即可；需要自己在终端看状态、记红线或打回执时，在项目目录内直接用零参数负担的 `docware` 命令：

```bash
docware                                      # 查看当前热记忆、>14 天陈旧提示与活跃在途 Spec（等同 docware boot）
docware focus "推进支付回调幂等改造"            # 更新当前唯一主线焦点
docware note "异步任务必须携带幂等键"           # 一句话记踩坑红线/业务裁决（写穿 MEMORY.md 并刷新已接入宿主指针）
docware log "完成幂等队列实现并通过单元门禁"      # 一句话记本轮进展（超 20 条或 8 KB 自动归档至 docs/memory/）
docware spec "异步重试幂等队列设计"             # 新建并登记 in_progress 在途 Spec（免折入蓝图）
docware spec done SPEC-20261216-异步重试幂等队列设计  # 标记为 verified（里程碑折入蓝图后执行 docware spec fold）
docware check                                # 一键校验 MEMORY.md <=8KB、Spec 索引一致性与四层蓝图健康度
docware receipt "内部重构不改对外契约" --cmd "pytest -q"  # 自动定位蓝图并生成、暂存 Git 提交对账回执
```

## 60 秒看懂一次真实迭代闭环

假设你对 Agent 说：*“把未支付订单的允许取消时间从 30 分钟缩短到 15 分钟，取消后立即释放预占库存。”*

1. **先澄清歧义，再原地折叠终态（`docware-fold`）**：比对第一层既有规则，先向你确认未说明的边界（*“从下单起算还是支付失败起算？支付回调中能否取消？存量未结订单是否追溯？”*），绝不自行脑补。确认后将 `01-活态产品终态书/` 原地更新为 `15 分钟`，并在 `02-认知演进与避坑账本/` 记录被替代的 `30 分钟` 旧规与原因。
2. **锁定确定性契约（`docware-plan`）**：在 `03-确定性契约与验收标尺/` 锁定 `POST /orders/{id}/cancel` 超时返回 `409 ORDER_CANCEL_WINDOW_EXPIRED`、状态跃迁及五列判据 `**AC-04**`，在 `04-实时构建状态快照/` 生成 `MIG-04` 并通过 `docware check`。
3. **受控实现与证据封存（`docware-exec` -> `docware-fold`）**：按契约改码补测，跑通测试与健康巡检，将实测命令与退出码回写第四层封存 `**AC-04**`，同步刷新 `MEMORY.md`。
4. **跨会话零聊天记录接管**：下周无论换用哪款 Agent，从 `MEMORY.md`、`AGENTS.md` 与 `blueprint/` 即可准确读到现行 `15 分钟` 规则、`30 分钟` 退役依据与 `AC-04` 实测锚点。

### 目标项目的“三面同源、人机分流”文档定位

接入 Docware 后，目标仓库不堆砌重复的 `docs/DEVELOPER_GUIDE.md` 或增量补丁文档，保持三面单一事实源：

| 文档载体 | 主要读者 | 核心承载内容 | 防脑裂边界 |
| :--- | :--- | :--- | :--- |
| **`README.md`**（仅超长时拆出 `docs/USER_GUIDE.md`） | **人类使用者、评估者、新成员** | 运行形态（库 / CLI / 服务）、环境要求、**可一键复制跑通的快速开始**、当前实际生效业务规则与排障速查 | 不泄漏未获批的 `MIG-xx` 在途目标或内部门禁术语；收尾时与代码同步核验 |
| **`AGENTS.md` + `MEMORY.md` + `docs/specs/`** | **AI Coding Agent（跨宿主统一记忆）** | `AGENTS.md` 负责启动路由；`MEMORY.md`（`<= 8 KB`）接管宿主私有记忆写穿；`docs/specs/INDEX.md` 管理在途规格（`draft -> in_progress -> verified -> folded`） | 超限流水自动轮转至 `docs/memory/CHANGELOG-YYYY-MM.md`，日常提交零回执摩擦 |
| **`blueprint/01..04`** | **架构师、开发者、AI Agent** | 第一层纯业务终态；第二层取舍与红线；**第三层架构基线、接口契约与五列 `AC-xx` 标尺**；第四层 `MIG-xx` 演进卡与回执 | 仅在里程碑定型或业务/契约变更时原地折叠；第九十九层仅做退役冷归档 |

## Living Blueprint 与三层知识目录结构

```text
<repo>/                              # 受管代码仓根目录
├── MEMORY.md                        # Tier 1：<=8KB 跨 Agent 共享热记忆（接管宿主私有记忆写穿）
├── docs/
│   ├── memory/CHANGELOG-YYYY-MM.md  # 自动轮转的按月历史交接冷归档
│   └── specs/                       # Tier 2：日常在途任务规格书（INDEX.md + SPEC-YYYYMMDD-*.md）
└── blueprint/                       # Tier 3：四层活态工程蓝图（并列多仓模式下为独立 <Project>-Blueprint/）
    ├── blueprint.manifest.json      # 工程拓扑（embedded|standalone）、协作模式（solo|team）与门禁配置
    ├── AGENTS.md                    # 蓝图根规约（内嵌模式下代码仓根 AGENTS.md 维护受控路由块）
    ├── 01-活态产品终态书/            # 第一层：纯自然语言描述当前生效产品行为与术语（零代码/零表名）
    ├── 02-认知演进与避坑账本/        # 第二层：被替代旧规、否决方案原因与实战避坑红线
    ├── 03-确定性契约与验收标尺/      # 第三层：技术基线、状态机、接口契约、五列 AC-xx 与 contract-map.json
    ├── 04-实时构建状态快照/          # 第四层：<=100 行焦点看板、AC 封存表、MIG-xx 卡与 reconciliation.json
    ├── 99-历史归档与过程留痕/        # 第九十九层：退役文档冷归档区，常规任务严禁打开或读取
    └── scripts/
        ├── docware_cli.py               # 统一极简命令行入口（聚合 init/boot/note/log/spec/check/receipt）
        ├── manage_memory.py             # 跨 Agent 热记忆 8KB 轮转、宿主记忆指针同步与在途 Spec 引擎
        ├── check_blueprint_health.py    # 结构完备性、8KB 上限、AC 深度校验、影子文档与单向门检查器
        ├── record_receipt.py            # 绑定父提交 SHA 与暂存路径的对账回执生成器
        └── install_gates.py             # 可选 L2 Git pre-commit 钩子与 L3 多提交 CI 门禁安装器
```

- **三种工程事实防静默覆写**：当**规范意图（第一层）**、**工程契约（第三层）**与**运行事实（代码实测 `runtime_verified` vs 静态读码 `static_code_read_only`）**出现冲突或业务边界未定义时，统一暴露为每轮不超过 5 题的 **Ruling Card（有界拍板卡）**，人工裁决后再原地折叠或修码，严禁静默覆盖。
- **终态干净 + 替代留痕**：第一层原地改写零历史补丁噪音；凡替换既有规则，同步在第二层记录被替代旧规、原因与日期，并在第四层保留最近 5 次折叠摘要。

## 四个 Skills 的路由、三级分流与写入权限

### 1. 生命周期路由与五条件轻量通道

- **三条主干路径**：
  - **存量接管**：`docware-audit`（只读摸底 + 拍板卡）-> `docware-fold`（初始化蓝图；缺可运行测试时加 `--require-smoke-gate` 生成 `MIG-00`）。
  - **功能与契约演进**：（涉第一层变化先 `docware-fold`）-> `docware-plan` -> `docware-exec` -> `docware-fold`。
  - **缺陷与漂移校准**：（归因存疑先 `docware-audit`）-> `docware-fold` -> `docware-plan` -> `docware-exec` -> `docware-fold`。
- **三级变更分流**：
  - **轻量变更（Lightweight）**：免建 `MIG-xx` 卡，直接改码过门禁并写穿 `MEMORY.md`，但**必须同时满足全部 5 条红线**：(1) 零第一层业务规则/权限/术语变更；(2) 零第三层接口/状态机/`AC-xx` 变更；(3) 不改变既有 `AC-xx` 覆盖的可观测行为边界（如鉴权默认分支、异常语义、缓存过期）；(4) 仅限单仓局部修改；(5) `ACMRD` 增删改移路径均不命中 `one_way_door_patterns`（默认含 `migrations/`、`alembic/`、`prisma/migrations`、`DROP TABLE`、`ALTER TABLE`、`auth/`、`security/`）。
  - **标准变更（Standard）**：`docware-plan` 锁第三层契约与五列 `AC-xx` -> `docware-exec` 实现验证 -> `docware-fold` 证据封存。
  - **高风险变更（High-Risk）**：建 `MIG-xx` 卡 + 契约先行双波次（Wave 1 生产者导出契约后 Wave 2 消费者开工）及/或第四层**按卡具体路径范围单向门人工批准**（`approved_by_human(@owner, YYYY-MM-DD, scope: auth/rbac.py)`，`scope` 严禁无字面锚点的全局通配）。

### 2. 写入权限矩阵与熔断协议

| 蓝图目标层 | 唯一授权写入者 | 关键约束 |
| :--- | :--- | :--- |
| **第一层 / 第二层 / 第九十九层** | **仅 `docware-fold`** | `Audit`、`Plan`、`Exec` 严格只读（且常规任务严禁读取第九十九层） |
| **第三层（确定性契约与验收标尺）** | `docware-fold` / `docware-plan` | 业务转向由 `Fold` 同步；既定业务边界内的技术契约与五列 `AC-xx` 由 `Plan` 锁定 |
| **第四层（实时构建状态快照）** | `docware-plan` / `docware-exec` / `docware-fold` | `Plan` 定义卡片依赖；`Exec` 持久化门禁尝试记录；**`Fold` 负责最终 `AC-xx` 实测封存** |

- **交接与熔断铁律**：任何修改蓝图的阶段交接前必须让 `check_blueprint_health.py` 退出 `0`。外部环境缺失立即报 `blocked_by_env`（第 0 次停机不扣重试）；同一确定性门禁连续修复 2 次仍失败则锁定 `circuit_broken`；恢复执行严禁删日志归零，必须追加包含 `original_failing_gate`、`prior_root_cause`、`new_strategy`、`reset_approved_by` 的 `circuit_reset` 记录。

## 可选契约门禁、提交回执与排障速查

启用可选 L2/L3 物理门禁后（`docware init --gates` 或 `./install.sh /path/to/repo --init --install-gates`），源码与规范文档提交会与第三层 `contract-map.json` 和第四层只追加账本 `reconciliation.json` 对账（`MEMORY.md` 与 `docs/specs/` 日常更新默认豁免回执摩擦）：

```bash
# 暂存本次变更文件后，一条命令执行验证并自动写入、暂存提交回执（默认 no_doc_impact；传 --doc 自动设为 docs_updated）
git add -A
docware receipt "内部重构，外部可观察行为不变" --cmd "python3 -m unittest discover -s tests"

# 若同步更新了蓝图规范章节或指定了特定分类（no_doc_impact | code_updated | docs_updated | docs_only | ruling_pending）：
docware receipt "订单取消窗口缩短至 15 分钟" \
  --type docs_updated \
  --doc "01-活态产品终态书/00-产品全景与核心原则.md" \
  --cmd "python3 -m unittest discover -s tests"
```

- **L2 本地钩子 vs L3 CI 门禁（要求 `Git 2.38+`）**：L2 `pre-commit` 校验当前暂存增量（自动识别 `MERGE_HEAD` 与 `GIT_REFLOG_ACTION=merge` 合并树，无冲突自动合并免重复回执，手工解冲突仅需为解决增量打回执；注意 `--run-gates` 以 `shell=False` 在当前工作树执行配置的 argv 数组，避免部分暂存导致工作树与暂存区不一致）。L3 GitHub Actions 逐提交校验完整 PR / Push 区间，防止本地 `--no-verify` 绕过分支保护。

### 常见门禁报错与一步排障速查

| 门禁报错代码 | 直白含义 | 一步解决方法 |
| :--- | :--- | :--- |
| `[CODE_DOC_SYNC_REQUIRED]` / `[DOC_CODE_SYNC_REQUIRED]` | 暂存的代码或蓝图变更缺少匹配当前 `HEAD` 父提交与精确路径的对账回执 | 完整 `git add` 本次变更后运行 `docware receipt "变更原因" --cmd "测试命令"`（纯文档改动加 `--type docs_only`） |
| `[UNMAPPED_NEW_CODE_FILE]` | 新增源码文件既未归属任何契约的 `code_globs`，也未列入 `exclude_globs` | 在第三层 `contract-map.json` 将新路径加入对应契约的 `code_globs`（或非契约辅助文件加入 `exclude_globs`）并一并暂存 |
| `[CONTRACT_ASSERTION_DRIFT]` | 源码违背了已确认契约（`confirmed` + `aligned`）的 `source_assertions` 断言 | 属误改则恢复代码；属合法业务演进则经 `docware-fold` / `docware-plan` 同步更新蓝图、断言与回执 |
| `[ONE_WAY_DOOR_BLOCKED]` | 增删改移了 `auth/`、`security/`、`migrations/`、`DROP/ALTER TABLE` 或受保护 CI 工作流且缺按路径批准 | 经负责人确认后，在第四层活跃 `MIG-xx` 卡写入具体路径批准（如 `approved_by_human(@owner, 2026-12-16, scope: auth/rbac.py)`） |
| `[BOOT_PATH_DESTRUCTIVE_DDL]` / `[MIGRATION_DATA_PRESERVATION_MISSING]` | 在启动 `schema.sql` 写了删表/清空语句，或一次性破坏性迁移卡缺恢复三要素 | 将破坏性 DDL 移至 `migrations/` 一次性脚本，并在已批 `MIG-xx` 卡补齐 `data_preservation`、`idempotency`、`rollback_plan` |
| `[MEMORY_SIZE_LIMIT]` / `[UNINDEXED_SPEC_FILE]` | `MEMORY.md` 超过 `8192` 字节，或 `docs/specs/` 存在未登记入 `INDEX.md` 的文件 | 运行 `docware log "归档整理"` 自动轮转超限流水，或运行 `docware spec "<标题>"` 登记在途规格书 |
| `[GIT_CHECK_ERROR] ... Git 2.38+` | 本机或 CI Runner 的 Git 低于 `2.38`，无法执行无损合并树比对 | 升级 Git 至 `2.38+`（`git --version`）后重试 |

## 工程护栏边界与效果度量

- **协作模式与四类验证分离**：默认 `solo` 单人直通模式；按需开启 `team` 模式时 Docware 仅定义卡片归属与回执格式，Worker 与 Worktree 调度完全由宿主平台原生承担。验证职责拆分为四类：**结构完整性**（`check_blueprint_health.py`）、**契约一致性**（Schema 导出与消费端类型校验）、**知识语义质量**（`Audit/Plan` + 人工拍板）与**运行符合度**（代码仓真实测试套件）。
- **`L1-L3` 三级约束诚实边界**：
  - **L1（`AGENTS.md` + 17 类 Agent 原生规则桥接）**：非破坏式维护根 `AGENTS.md` 受控块、`@./AGENTS.md` 原生导入（`CLAUDE.md`、`GEMINI.md`）、共享指引块（`.github/copilot-instructions.md`、`.trae/rules/project_rules.md`）与独立规则文件（Cursor、Windsurf、Kiro、WorkBuddy、Cline、Roo、Kilo、Continue、CodeBuddy、Qoder、通义灵码、文心快码），内置事务回滚与 `.agents/.docware-install.json` 手改保护（属提示词软引导）。
  - **L2（本地 `pre-commit` Fail-Closed 门禁）**：正常 `0` / 违规 `1` / 异常 `2`，拦截 `ACMRD` 全量违规与全局通配作弊（本地可被 `--no-verify` 跳过，不验证审批人真实身份）。
  - **L3（`.github/workflows/docware-blueprint-gate.yml` + 分支保护）**：覆盖 PR、多提交 Push 与零增量分支（`standalone` 模式通过 `vars.DOCWARE_BLUEPRINT_REPO` 检出蓝图仓，缺失检查器硬失败退出 `2`）；生产环境应配合 GitHub Required Reviews 与 `CODEOWNERS` 绑定真实身份审批。
- **精益六环追溯与双核心指标**：通过 `**AC-xx**` + `MIG-xx` 串联「裁决来源 $\rightarrow$ 第一层业务终态 $\rightarrow$ 第三层契约与五列 `AC-xx` $\rightarrow$ 代码提交 SHA $\rightarrow$ 门禁 `exit 0` $\rightarrow$ 第四层封存」，核心度量 **蓝图闭环验收交付率** 与 **跨会话无损接管成功率**（统计口径与盲测协议见 [METRICS.md](./METRICS.md)）。

## 高级安装、多仓拓扑与兼容性参考

### 1. 跨平台安装器与分发包校验

```bash
# 全局安装（自动探测本机已装 Agent，或按需指定海外 / -a cn 国内目标）
./install.sh
./install.sh -a agy,claude,codex,cursor,copilot,kiro
./install.sh -a cn

# 项目级一键接入（位置路径免 -p；自动检测中/英文；加 --init 同时建好内嵌蓝图，加 --install-gates 开启 Git/CI 门禁）
./install.sh /path/to/your/repo --init --install-gates

# 常用运维参数：查看支持清单、空跑预览、无损卸载
./install.sh --list
./install.sh /path/to/your/repo --dry-run
./install.sh /path/to/your/repo --uninstall

# 构建 dist/ ZIP 分发包并逐字节校验 SHA-256 与最新源码一致
python3 scripts/package_zips.py && python3 scripts/package_zips.py --verify
```

Windows PowerShell 与生态插件命令：

```powershell
.\install.ps1
.\install.ps1 "C:\workspace\my-app" -Init -InstallGates
```

```bash
npx skills add Digital-Teammates/docware
agy plugin install https://github.com/Digital-Teammates/docware.git
```

### 2. 多代码仓并列拓扑（`standalone`）与蓝图脚本无损升级

```bash
# 初始化管理多个兄弟代码仓的独立蓝图仓
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --topology standalone \
  --lang zh \
  --name "MyProduct" \
  --managed-repo ../myproduct-backend \
  --managed-repo ../myproduct-frontend \
  --write-thin-pointers \
  --install-gates

# 无损升级既有蓝图的 5 个内置脚本（不改动第 1-4 层业务文档；若本地改过脚本需加 --force 先自动备份至第 99 层）
python3 skills/docware-fold/scripts/init_blueprint.py \
  --root ../MyProduct-Blueprint \
  --upgrade-scripts \
  --install-gates
```

### 3. 安装路径适配清单（28 个具名宿主 + 1 个通用规范）

29 个目标指**安装器支持 28 个具名宿主目录约定 + 1 个 `.agents/skills/` 通用标准路径**（目录投放适配不等于宣称 29 个宿主全部版本已完成端到端认证）：

| 分组 | 已注册安装目标 ID |
| :--- | :--- |
| **海外及通用主力（17）** | Antigravity (`agy`)、Claude Code (`claude`)、OpenAI Codex (`codex`)、Gemini CLI (`gemini`)、Orca (`orca`)、Cursor (`cursor`)、OpenCode (`opencode`)、Windsurf (`windsurf`)、GitHub Copilot (`copilot`)、Cline (`cline`)、Roo Code (`roo`)、Kilo Code (`kilo`)、Continue (`continue`)、Goose (`goose`)、Kiro (`kiro`)、OpenHands (`openhands`)、Trae 国际版 (`trae`) |
| **国内主力（`-a cn`，11）** | Trae 国内版 (`trae-cn`)、腾讯云 CodeBuddy (`codebuddy`)、腾讯 WorkBuddy (`workbuddy`)、阿里 Qoder (`qoder`)、通义灵码 (`lingma`)、Qwen Code (`qwen`)、Kimi CLI (`kimi`)、心流 iFlow (`iflow`)、华为云 CodeArts (`codearts`)、DeepSeek Harness (`dsh`)、百度文心快码 (`comate`) |
| **通用开放标准（1）** | `.agents/skills/` (`universal`) |

### 4. 回归测试与架构文档

```bash
python3 -m unittest discover -s tests -v
```

- [GLOSSARY.md](./GLOSSARY.md)：知识模型、精益六环追溯、五条件三级分流与 `L1-L3` 术语表。
- [METRICS.md](./METRICS.md)：双核心指标统计口径与跨会话无损接管盲测协议。
- [ADR-0001](./docs/adr/0001-four-role-orthogonal-skills-without-orchestrator-lockin.md) · [ADR-0002](./docs/adr/0002-manifest-driven-dual-topology-and-mandatory-smoke-gate.md) · [ADR-0003](./docs/adr/0003-project-agents-md-entrypoint-and-native-bridges.md) · [ADR-0004](./docs/adr/0004-physical-git-and-ci-blueprint-gates.md)

## 开源协议

MIT License
