# Docware：软件知识 Skills、跨 Agent 记忆接管与生命周期路由入口

代码是运行产物，描述才是软件定义。
Living Blueprint 承载软件的规范意图与工程契约，代码承载当前运行实现，测试与验收证据证明两者一致。

## 跨 Agent 记忆全面接管与三层知识分流（禁止每次都折叠进蓝图）
Docware 统一接管所有 Coding Agent（Claude Code、Gemini、Codex、Antigravity、Cursor、Windsurf、Kiro、WorkBuddy、Copilot、Trae、Cline、Roo、Qoder 等）的记忆系统，并将高频日常上下文与低频蓝图契约彻底解耦：
1. **第一层（热记忆层）：仓库根 `MEMORY.md`（硬上限 `<= 8 KB`）+ `docs/memory/` 按月冷归档**：
   - **开工必读与宿主记忆写穿劫持**：每轮会话开工必先读取根 `MEMORY.md` 与 `docs/specs/INDEX.md`（或执行 `python3 <blueprint>/scripts/manage_memory.py boot`，未建蓝图时用 `.agents/skills/docware-fold/scripts/manage_memory.py`）。
   - **严禁私有化项目记忆**：Claude 私有目录（`~/.claude/projects/.../memory/`）、Gemini `memory_save`、Codex 与各 IDE 内部记忆仅允许保留指向仓库 `MEMORY.md` 的薄指针；任何跨会话进展、待拍板问题与踩坑红线必须通过 `manage_memory.py remember` 写穿回根 `MEMORY.md`（超 20 条流水或 8 KB 自动轮转至 `docs/memory/CHANGELOG-YYYY-MM.md`）。
2. **第二层（在途规格层）：`docs/specs/INDEX.md` + `SPEC-YYYYMMDD-<slug>.md`**：
   - 日常特性方案、阶段设计稿与重构任务书统一由 `manage_memory.py spec` 登记在 `docs/specs/`（状态流转：`draft -> in_progress -> verified -> folded`）。**常规迭代直接在 `docs/specs/` 原地演进，无需每次会话都折叠进 Living Blueprint**。
3. **第三层（规范蓝图层）：`./blueprint/` 或独立兄弟蓝图仓**：
   - **仅在特性里程碑实测收口（`verified`）或触及第一层业务不变量 / 第三层对外公共契约变更时**，才执行 `docware-fold` 将净终态折叠进 `blueprint/01..04`，并将对应规格书标记为 `folded`。

## 三种事实、初始化对齐与动态防漂移记忆闭环
1. **规范意图（第一层）**定义产品应该做什么；**工程契约（第三层）**定义状态机、接口与 `AC-xx` 验收标尺；**运行事实**由现行代码与实测结果体现。
2. **初始化必做代码与文档一轮对齐**：接手任何非空代码仓（无论**完全无文档的纯代码仓**，还是**文档与代码已不一致的存量仓**），严禁只生成空模板占位符就开写新功能：必须先经 `docware-audit` 从运行代码反推现有业务规则与契约、对齐或裁决旧文档冲突，再由 `docware-fold` 落盘真实四层基线并归档过期散落文档。
3. **动态发现漂移与持久记忆同步**：Living Blueprint 与根 `MEMORY.md` 共同构成锚定代码仓的持久真源（同时接管并为宿主记忆系统提供核验基准）。后续任何规划、编码或排障中一旦动态发现**未记载的代码行为、文档与代码失步或新踩坑教训**：当前任务范围内的冲突必须立即停机请人裁决并同步；顺带发现的非当前范围漂移必须当场登记到 `MEMORY.md` 与第四层（`待拍板事项` 或新建 `MIG-xx` 校准卡），收尾时由 `docware-fold` 对照 `git diff` 核验第一至三层并将新红线折入第二层，绝不让新发现随会话结束或记忆压缩而丢失。
4. **第 99 层历史归档隔离红线**：严禁把过时聊天记录、未经核对的旧会话记忆或第九十九层历史归档（`99-历史归档与过程留痕/` 或 `99-historical-archive/`）当作现行事实源。除非人类显式要求做历史归档考古溯源，常规启动建联、需求折叠、拆单规划、编码施工与缺陷校准任务**严禁枚举、打开、读取或检索 `99-*` 归档目录下的任何文件**（探查上下文时仅读取 `MEMORY.md`、`docs/specs/INDEX.md`、`blueprint.manifest.json` 与 `01-*` 至 `04-*` 四层活态目录）。

## 强制生命周期路由（禁止绕过契约直接改代码）
按任务场景与变更分级路由，无需每次机械串联全部四个技能或每轮折叠蓝图：
- **项目首次建档 / 零文档代码仓反推 / 存量失步仓接管**：`docware-audit` -> `docware-fold`（同步初始化蓝图、`MEMORY.md` 与 `docs/specs/INDEX.md`）。
- **日常特性开发与契约演进**：读取 `MEMORY.md` -> 在 `docs/specs/` 创建或更新任务规格书（`in_progress`）->（若触及第一层业务意图新增或反转，先由 `docware-fold` 折叠业务定义与决策账本）-> `docware-plan`（含目标切面漂移预检）-> `docware-exec` -> 写穿更新 `MEMORY.md`（里程碑收口时由 `docware-fold` 含 `git diff` 一致性复核并封存）。
- **缺陷修复与动态漂移校准**：（归因有争议先 `docware-audit`）-> `docware-fold`（若属描述落后于有效代码）-> `docware-plan` -> `docware-exec` -> `docware-fold`。

### 三级变更复杂度（五条件轻量准入红线）
- **轻量变更（Lightweight）**：免建新 `MIG-xx` 演进卡，直接修改、跑通既有门禁并写回 `MEMORY.md`；**必须同时满足全部 5 条红线**：(1) 零第一层业务规则/权限/术语变更；(2) 零第三层接口路径/字段/状态机/`AC-xx` 变更；(3) 不改变既有 `AC-xx` 覆盖的任何可观测行为边界（如鉴权默认分支、异常语义、缓存过期或后台调度策略）；(4) 仅限单代码仓局部修改；(5) 不命中任何 `one_way_door_patterns`。任一不满足自动升级。
- **标准变更（Standard）**：`docware-plan` 锁定契约与 `AC-xx` -> `docware-exec` 编码与门禁实测 -> `docware-fold` 封存。
- **高风险变更（High-Risk）**：完整建 `MIG-xx` 卡 + 契约先行双波次（消费者等待生产者契约验证导出）及/或第四层按卡带具体路径范围的单向门人工批准（`单向门已批准(@owner, YYYY-MM-DD, scope: <paths>)` 或 `approved_by_human(...)`）后方可施工。

## 协作模式、分层写入权限与交接铁律
- `collaboration_mode` 默认为 `solo`（当前 Agent 可直接认领 `unassigned` 卡并在同一闭环内走完 `Plan -> Exec -> Fold`）；设为 `team` 时仅执行明确派发的演进卡。
- **写入权限与交接铁律**：所有 Agent 均通过 `manage_memory.py` 读写根 `MEMORY.md` 与 `docs/specs/`；蓝图第一层、第二层、第九十九层及第四层最终封存**仅 `docware-fold` 可写**；`docware-plan` 在既定第一层边界内锁定第三层技术契约/`AC-xx` 并定义第四层演进卡依赖与执行顺序；`docware-exec` 修改目标代码仓并持久化第四层门禁执行与熔断计数。**谁修改了蓝图，谁必须在交接前让 `check_blueprint_health.py` 退出码为 `0`；未过健康门禁的卡片一律不得进入 `docware-exec`。**

## 生命周期技能
{{DOCWARE_SKILL_INDEX}}

## L1-L3 三级约束边界
L1 通过 `AGENTS.md`、根 `MEMORY.md` 与全套宿主入口桥接引导启动工作流并劫持宿主私有记忆写穿；L2（`check_blueprint_health.py` + `manage_memory.py` + `install_gates.py`）在本地与 `pre-commit` 校验 `MEMORY.md` 8 KB 上限与 `docs/specs/INDEX.md` 登记完备性（`MEMORY.md`、`docs/memory/` 与 `docs/specs/` 演进免除 `reconciliation.json` 摩擦），同时拦截蓝图违规、无证据封存 `AC`、未收编影子 PRD 与未按卡带具体 `scope` 批准的单向门增删改移（`ACMRD`）；新蓝图默认启用 contract-map.json；每次代码/规范蓝图变更须在第四层 reconciliation.json 写入完整回执，DRIFT-xx 未销账不得丢弃。--run-gates 执行 manifest 中的 argv 数组门禁。L3 配合托管平台多提交 CI 必需检查（Required Checks）与分支保护实现合并硬约束。
