# G7 模拟审核包：ContourLab（2026-11-30）

本文给负责人，用来请一位 IEC 62304 审核员对 ContourLab 做一次模拟审核（[定位计划](2026-11-19-positioning-gaps-plan.md) 的 G7）。审核由人做。本文只准备材料、命令、预期问题和记录方式，**不声称任何合规结论**。

## 1. 目的与范围

**目的：** 检验章程的一条度量：审核员审阅 `build release` 的输出，在追溯和配置管理上零发现（[charter](../charter.md#how-we-know-it-works)）。零发现可能做不到；有发现就记下来，每条发现是后续工作的输入。

| | 内容 |
|---|---|
| 范围内 | ContourLab 的软件（React 客户端、ASP.NET API）及其由 MedHarness 保管的 DHF（`DHF/`：UC、CRS、SYS、SRS、MODULE、SWDD、SYSARCH、RISK、RCM、SOUP、CR、REL，和 `DHF/documents/plans/` 的七份计划）；CI 流水线（`.github/workflows/ci-pipeline.yml`）；MedHarness 工具本身（风险评级、`build validation`） |
| 范围外（MedHarness 不碰，别指望它的输出能回答） | ISO 13485 的质量体系条款（文件控制、记录控制、CAPA、培训、供应商、投诉，见 [for-quality](../for-quality.md#what-it-does-not-do-and-what-stays-with-you)）；ISO 14971 中对风险结论正确性的判断（工具只让判断可见）；临床评价和临床验证；可用性工程（IEC 62366）；网络安全过程（威胁建模、渗透测试、补丁策略），工具只给 SBOM 和 OSV 漏洞扫描；部署和现场的运行环境 |
| 不是本次要验证的 | 需求、风险结论本身对不对；功能好不好用 |

## 2. 给审核员的材料清单

「来源」是命令或文件。「缺口」列写 MedHarness 没有提供、要团队自备的内容。下表各项在 [for-quality](../for-quality.md#the-records-it-produces) 的记录表里都有，这里按条款重排，并加上它没列的部分。

| 62304 条款 | 材料 | 来源 | 缺口或说明 |
|---|---|---|---|
| 4.3 安全分级 | `software_safety_class: C` 和理由 | `DHF/config/global.yaml`（MedHarness 不读这两个键，只当记录保存） | 理由与产品描述不一致，见第 5 节 C3。不在发布包里，要单独交 |
| 5.1 开发计划 | 软件开发计划及其余六份计划 | `plans/*.pdf`（源文件 `DHF/documents/plans/*.md`） | 计划是 ContourLab 自己写的文档，MedHarness 只渲染、不检查内容 |
| 5.2 软件需求 | UC、CRS、SYS、SRS 规格 | `specifications/{UC,CRS,SYS,SRS}_Specification_*.pdf` | 需求的内容、完整性和正确性由团队负责；工具只查链接、覆盖和字段 |
| 5.2.3 / 7.3 风险与需求 | RISK、RCM 规格；风险到控制措施追溯 | `specifications/RISK_*`、`RCM_*`；`traceability/Risk_to_Control_Measures_Traceability_Report.*` | 14971 的风险管理文件（可接受性准则、剩余风险评价）工具不产出，由 `risk_management_plan` 引用团队自备的部分 |
| 5.3 架构 | SYSARCH、MODULE 规格；系统需求到架构追溯 | `specifications/SYSARCH_*`、`MODULE_*`；`traceability/System_Requirements_to_System_Architecture_*` | 5.3.3 SOUP 的功能和性能要求，见 8.1.2 行 |
| 5.4 详细设计 | SWDD 规格；SRS 到 SWDD、MODULE 到 SWDD 追溯 | `specifications/SWDD_*`；`traceability/Requirements_Traceability_Report.*`、`Module_to_Detailed_Design_*` | 代码与设计的对应**没有**机器检查（MODULE 都没声明 `paths`），见 C1 |
| 5.5 单元实现与验证 | Vitest 单元测试结果 | `test-results/verification-junit.xml` | 单元验收准则、静态分析、代码评审记录不在发布包里；代码评审是 PR 评审，要给 GitHub PR 记录 |
| 5.6 集成与集成测试 | 集成测试结果 | CI 的 `.NET` JUnit（`verify-srs-api-junit`）和 Playwright JUnit | 集成计划在 `plans/integration_plan.pdf` |
| 5.7 系统测试 | 系统测试结果；需求到测试覆盖 | CI 的 `verify-sys-junit`、`validate-crs-junit`；`verify tests --strict` 的输出；`evidence-summary.json` | 见 M2：发布包不记录发布是否被拒 |
| 5.8 软件发布 | 发布基线、已知异常、版本 | `release-baseline.json`（版本、commit、工具版本、纳入的 CR、已知异常）；`evidence-manifest.json`（每个文件的 SHA-256） | 发布前文档完成的判断（5.8.1）、归档和交付（5.8.5-5.8.8）要团队自备；基线只有 `--write` 才记成 REL 条目 |
| 6 维护 | 维护计划；每个变更的 CR | `plans/maintenance_plan.pdf`；`specifications/CR_Specification_*.pdf`；`DHF/items/07_cr`、`09_cr` | 现场反馈和投诉的接收（6.1）不在工具范围内 |
| 6.2 / 7.4 变更的影响分析 | 每个 CR 的 `impact_analysis`、`reviewed_items`、`affected_risk_items`、`implementation_notes` | CR 条目；CR 分支上跑 `verify impact`（CI 日志） | 工具查完整性和与分支一致，不判断理由是否真实，见 [trust.md](../trust.md) |
| 7 风险管理 | 同 5.2.3；变更对风险的影响 | CR 的 `affected_risk_items` 和风险维度 | 新危害若不连到任何条目，工具看不见（trust.md 的已知漏项） |
| 8.1 配置标识 | 条目 ID、版本、发布基线、哈希清单 | `release-baseline.json`、`evidence-manifest.json`、git 历史 | |
| 8.1.2 SOUP | SOUP 规格；软件物料清单；CycloneDX SBOM；漏洞扫描结果 | `specifications/SOUP_*`；`software-bom.json`；`sbom.cdx.json`；`verify soup` 的输出 | SOUP 的标题、制造商、功能要求在条目里，由团队写；见 C4 |
| 8.2 变更控制 | CR 生命周期、PR 评审、CI 门禁配置 | CR 条目；`.github/workflows/ci-pipeline.yml`；GitHub 分支保护设置 | 开发中的批准是 PR 评审，工具不读谁批准；审核员要看 GitHub 的评审记录和分支保护截图（工具读不到） |
| 8.3 配置状态记录 | 发布内容与变更历史 | `release-baseline.json` 的 `included_crs`；`--write` 时的 `DHF/releases/VERSION/changes.md` | 同上，只有 `--write` 才有 |
| 9 问题解决 | 已知异常及其理由；缺陷条目 | `release-baseline.json` 的 `known_anomalies`；`DHF/items/14_defects` | 缺陷录入、调查、趋势分析：ContourLab 的缺陷目录是空的，见 C5 |
| 发布签名 | 签名的批准单 | `item approve --release`、`verify approval --release`、`build approvals` | ContourLab 没有 `approvers.yaml`，没有签名，见 C6 |
| 工具确认（13485 §4.1.6 / 80002-2） | 工具的预期用途、风险评级、自带 DHF、安装验证报告 | [validation.md](../validation.md)；MedHarness 仓库的 `DHF/` 和每次发布附带的测试证据；`build validation` 的报告 | 这是工具供应商的证据；用户用的是否是同一份由 `build validation` 回答 |
| 人和 AI 各做了什么 | CR 的 `impact_analysis`（AI 起草）、PR 评审、`docs/cr-specs/` | [trust.md](../trust.md)；[ai-security.md](../ai-security.md)；`docs/cr_spec_workflow.md` | 工具不记录哪一行是 AI 写的；记录是 PR 和评审，见问题 12 |

QMS 层面的内容（SOP、培训记录、供应商评价、文件控制程序）一律由团队提供。[for-quality](../for-quality.md#text-for-your-software-change-sop) 末尾有 SOP 的参考段落，ContourLab 应填好再交。

## 3. 生成材料的步骤

正式审核时重做一遍。命令以 ContourLab 当前钉的 MedHarness 版本为准；现在钉的是 0.93.1，MedHarness 的 `main` 是 0.94.0，审核前先升级（G6，需负责人明确要求）。

1. **用审核时的 commit。** `git checkout <审核的 commit>`，记下 SHA；`release-baseline.json` 会写同一个 SHA。
2. **取完整的测试证据。** 本地跑不全（需要 dotnet、Docker、Playwright 浏览器）。从该 commit 的 CI 运行下载 artifact：`verify-srs-junit`、`verify-srs-api-junit`、`verify-sys-junit`、`validate-crs-junit`、`verify-contract-junit`、`verify-listeners-junit`，放进 `test-results/{srs,srs-api,sys,crs,contract}/`，目录与 `ci-pipeline.yml` 的 `compliance` 任务一致。
3. **检查：**

```bash
pip install "medharness[docs]==<ContourLab 钉的版本>"
medharness --dhf DHF verify dhf --strict
medharness --dhf DHF verify soup --strict --dependency-file requirements.txt --dependency-file pnpm-lock.yaml
medharness --dhf DHF verify tests --strict --junit test-results/srs --junit test-results/srs-api --junit test-results/sys --junit test-results/crs --junit test-results/contract
```

4. **发布包（演练，不记录）：**

```bash
medharness --dhf DHF build release --release 0.0.0-audit --out-dir <证据目录>/release --doc-format pdf \
  --dependency-file requirements.txt --dependency-file pnpm-lock.yaml \
  --junit test-results/srs --junit test-results/srs-api --junit test-results/sys --junit test-results/crs --junit test-results/contract
```

   不带 `--write`，DHF 不变。要把这次记成一个 REL，由负责人决定，再加 `--write` 并提交 `DHF/releases/<版本>/`。
5. **签名（仅当负责人要演示）：** 先建 `DHF/config/approvers.yaml`，再按 [ci.md](../ci.md#signing-a-release) 跑 `item approve --release`、`verify approval --release <版本>`、`build approvals --release <版本> --out-dir <证据目录>/release`。
6. **工具验证：** `medharness build validation --out-dir <证据目录>/validation`（4 核约 35 秒；PDF 报告加 `--doc-format pdf`）。
7. **打包交付：** 证据目录 + `DHF/documents/plans/` + `DHF/config/global.yaml` + 本页第 2 节的清单 + CI 配置 + GitHub 的 PR 评审和分支保护截图。

## 4. 审核员可能会问的问题

| # | 问题 | 答案在哪 | 当前能答到什么程度 |
|---|---|---|---|
| 1 | 每条需求是否追溯到上游和下游、是否都有测试？ | `traceability/Requirements_Traceability_Report.*`；`verify dhf --strict`；`verify tests --strict` | 链条完整（见第 5 节）；测试覆盖取决于完整的 JUnit |
| 2 | 每个变更是否都有 CR？如何防止绕过？ | CR 条目；`ci-pipeline.yml` 的 CR 校验；`verify impact`（不带 `--cr`，改了 DHF 却不指明 CR 就失败） | 代码文件的改动不受此约束（C1）；分支保护要看 GitHub 设置 |
| 3 | 一个具体 CR 的影响分析怎么做的、谁评审的？ | 如 CR-029 的 `impact_analysis`；该 PR 的评审记录 | 工具查完整性，理由是否真实由人评审（trust.md） |
| 4 | 影响分析漏掉东西会怎样？你们怎么知道会被发现？ | [trust.md](../trust.md) 的拦截表（12/15）；`build validation` | 三个已知漏项要直说 |
| 5 | SOUP 如何识别、评价和监控已知漏洞？ | `SOUP_Specification`；`software-bom.json`；`verify soup` | 见 C4 |
| 6 | 发布时的已知异常有哪些、为什么可以带着发布？ | `release-baseline.json` 的 `known_anomalies` | 现在为空，因为没有缺陷条目（C5）；空不等于没有缺陷 |
| 7 | 软件配置项怎么标识、发布的内容怎么确定？ | `release-baseline.json`、`evidence-manifest.json`、git SHA | 只有 `--write` 才有 REL 条目和 `manifest.yaml`；演练的包只能证明那一刻 |
| 8 | 这个工具谁验证过、怎么验证、在你们的环境里验证过吗？ | validation.md；`build validation` 报告 | 报告 194/194 通过（0.93.1，本机）；ContourLab 的 CI 没有跑这一步 |
| 9 | 发布谁批准的？证据是什么？ | `build approvals` 的批准单；`approvers.yaml` | ContourLab 目前没有（C6） |
| 10 | 安全分级怎么定的、依据是什么？ | `global.yaml` 的 `classification_rationale`；`development_plan` | 与产品描述不一致（C3），审核员几乎肯定会问 |
| 11 | 软件代码和详细设计怎么对应、改了代码设计会不会同步？ | MODULE 的 `paths`；`verify impact` | 现在没有对应：`verify dhf` 报 `[blind] code: not checked`（C1） |
| 12 | AI 做了什么、人怎么评审？AI 的输出如何受控？ | trust.md；ai-security.md；`docs/cr_spec_workflow.md`；PR 评审记录 | 工具不标记哪些内容由 AI 写；回答靠流程文档和 PR 记录，质量体系文件里要有对应程序（QMS 范围） |
| 13 | 测试证据是不是和被发布的版本是同一个 commit？ | `release-baseline.json` 的 `commit_sha`；JUnit 来自该 commit 的 CI | 工具不校验 JUnit 与 commit 的对应（只看内容），要靠 CI 运行记录证明 |
| 14 | 记录能不能被事后改动？ | git 历史；`evidence-manifest.json`；`DHF/approvals/`（有签名时） | 无签名时靠 git 和分支保护；MedHarness 不做哈希基线（范围决定） |
| 15 | 缺陷和现场反馈怎么处理、怎么回到变更流程？ | `maintenance_plan`；缺陷条目 | 现场反馈和 CAPA 超出 MedHarness（QMS 范围） |

## 5. 试跑结果

2026-11-30，在 ContourLab `origin/main`（`04a106bd`，钉 MedHarness 0.93.1）的一次性副本上跑，用 PyPI 的 `medharness[docs]==0.93.1` 在新建的 Python 3.11 虚拟环境里，只往临时目录写，没有 `--write`，没有提交。证据目录：`/private/tmp/claude-501/-Users-charles-Code-MedHarness/41aaf776-75dc-4266-96d2-ba5ae46eecd6/scratchpad/evidence/`（临时目录，会被清理；要保留请先拷走）。

### 5.1 跑了什么

| 命令 | 结果 |
|---|---|
| `verify dhf --strict` | 通过。200 个条目，0 错误，1 警告：`[blind] code: not checked`（没有 MODULE 声明 `paths`）。覆盖：UC→CRS 6/6、CRS→SYS 14/14、SYS→SRS 18/18、SRS→SWDD 26/26、SYS→SYSARCH 18/18、MODULE→SWDD 10/10、RISK→RCM 11/11 |
| `verify soup --strict --dependency-file requirements.txt --dependency-file pnpm-lock.yaml`（联网查 OSV） | 通过，退出码 0。48 个 SOUP，43 个已查，无未解决漏洞；17 条警告：5 个没写 `ecosystem` 未查（SOUP-038、040 至 043），12 个「not shipped: no manifest resolves it」（SOUP-038 至 049） |
| `verify tests --strict` | **失败**，退出码 1，42/58 个需求有通过的测试。原因是只有部分 JUnit：Vitest 441 个测试全过（57 个文件，`pnpm --filter @contourlab/client test`，用 `npx pnpm@9`）和契约检查（`scripts/ci/check_medharness_contract.py`）。**没跑** .NET API 测试（本机无 dotnet）、Playwright 的 sys 和 crs 端到端测试（需要浏览器和整套服务）、监听端口检查。缺的 16 项：CRS 10 项、SRS-032、SYS 5 项；SRS-032 在 Playwright 的 `dark-mode-contrast.spec.ts` 里，其余 CRS/SYS 同理。这是证据不全，不是发现 |
| `build release --release 0.0.0-audit --doc-format pdf`（同样的 JUnit） | **被拒**，退出码 1，「not ready: 51 problem(s)」；全是上面那些覆盖缺口，加 CR-014、CR-025、CR-027 因此覆盖不足。**拒绝时仍写出了完整的证据包**（见 5.2） |
| `verify approval --release 0.0.0-audit` | 失败，退出码 1：`approvers.yaml` 不存在，所以谈不上签名 |
| `build validation` | 通过，194/194 个测试点，约 34 秒 |

### 5.2 发布包里有什么

32 个文件，1.6 MB：`specifications/`（11 份 PDF：UC、CRS、SYS、SRS、SWDD、SYSARCH、MODULE、RISK、RCM、SOUP、CR）、`plans/`（7 份 PDF）、`traceability/`（4 份报告，各有 JSON 和 PDF：需求链、风险到控制、系统需求到架构、模块到设计）、`test-results/`（拷入的 JUnit）、`release-baseline.json`、`software-bom.json`、`sbom.cdx.json`、`evidence-summary.json`、`evidence-manifest.json`（每个文件的 SHA-256）。基线里有：版本、`commit_sha`、`medharness_version`、纳入的 11 个 CR、SOUP 数 48、`known_anomalies: []`、发布说明。没有批准单（没有签名）、没有 `manifest.yaml`/`changes.md`（没 `--write`）。

### 5.3 预期的审核发现

**MedHarness 的问题（工具、文档、发布包）**

| # | 预期发现 | 说明 | 条款 |
|---|---|---|---|
| M1 | 被拒的发布也写出完整的证据包，包里没有任何地方写明它被拒 | 拒绝只在命令的 stdout JSON 里。`evidence-summary.json` 的 `gate_passed` 是 `verify dhf` 的结果，这次是 `true`，而发布是被拒的；也没有测试通过/失败的汇总。for-quality 说该文件是「pass/fail summary」，实际上是 DHF 门禁的结果。审核员拿到这个包会误读。待办：包里写一个发布的结论（通过或拒绝和原因），或拒绝时给目录加醒目标记 | 5.8、8.3 |
| M2 | `evidence-summary.json` 含 31 处本机绝对路径（`out_dir` 和各文件路径） | 证据包要交给外人，里面不应有生成者的目录结构；也使包不可复现比对 | 8.1 |
| M3 | 包里没有索引：审核员打开 32 个文件，不知道哪个对应哪个条款 | 第 2 节的表在包外。待办：包里放一份清单，或把本表的条款映射做进文档 | 全部 |
| M4 | 工具不证明 JUnit 来自被发布的 commit | JUnit 是调用者给的；`release-baseline.json` 写了 SHA，但 JUnit 里没有。要靠 CI 运行记录 | 5.7、8.1 |
| M5 | 发布包的 REL 只有 `--write` 才有，演练包没有版本记录 | 这是设计，但审核员问「这个版本是怎么确定的」时，演练的 `0.0.0-audit` 没法回答 | 8.1、8.3 |
| M6 | 工具对 AI 的参与不留记录 | 不标记哪些内容由 AI 起草；只能靠 CR/PR 的记录。审核员问问题 12 时答案靠文档而不是证据 | 5.1、8.2 |
| M7 | 钉的版本落后：ContourLab 在 0.93.1，MedHarness 已到 0.94.0；本次是用 0.93.1 跑的 | 正式审核前升级（G6）；否则审核员看的版本不是推广的版本 | 8.1 |

**ContourLab 的内容缺口**

| # | 预期发现 | 说明 | 条款 |
|---|---|---|---|
| C1 | 代码到设计没有对应：10 个 MODULE 都没有 `paths`，`verify impact` 对代码文件的改动不起作用 | CR-029 的假设里自己写了「declaring MODULE paths is a separate change」。章程的第三条承诺在代码层面没有生效；不带 CR 改代码也不会被拦 | 5.4、8.2 |
| C2 | 测试证据不全，不能证明 `verify tests --strict` 通过 | 本次本地只有 Vitest。完整证据在 CI。正式审核要用 CI 上同一个 commit 的全部 artifact；`build release` 在 CI 里是 `continue-on-error`，也就是说发布包生成失败不会阻塞流水线 | 5.5 至 5.7 |
| C3 | 安全分级理由与产品描述不一致 | `global.yaml` 和 `development_plan` 写 ContourLab 是「Treatment Planning System」，「calculates radiation dose and delivers treatment plans directly to radiotherapy equipment」；README 说它是 contouring workspace（勾画、RTSTRUCT 导入导出）。C 类可以成立，但理由要说清产品到底做什么、危害情形是什么，审核员肯定会问 | 4.3 |
| C4 | SOUP 登记不全：5 个 SOUP 没写 `ecosystem`，漏洞没查；12 个登记了但没有任何清单里的包与之对应 | 要么登记过期，要么是工具链（不随产品发布），都要写明；`software-bom.json` 与登记表对不上会被追问 | 8.1.2 |
| C5 | 没有缺陷条目：`14_defects` 是空的，所以 `known_anomalies` 为空 | 审核员会问「历史上没出过缺陷吗」；问题报告若在 GitHub issue 里，需要说明如何与发布关联（9.1 至 9.7） | 9 |
| C6 | 没有 `approvers.yaml`，发布没有签名；没有 `--write` 过正式的 REL | 唯一的 `REL-001` 是 `draft` 的历史基线，纳入 CR-003 至 CR-013，写明这些 CR 没有关闭记录，没有回补。审核员会问这些 CR 的证据在哪 | 5.8、8.2 |
| C7 | 需求—测试有一部分在 Playwright 端到端，依赖整套服务，审核员无法单独复跑 | 需要说明测试环境和数据（DICOM 样例）；`dev-integration` 任务有记录 | 5.7 |
| C8 | 开发中的批准是 PR 评审，工具不读；审核员要看谁评审、是否独立于作者 | 若 PR 作者和评审者是同一个人（单人团队，CR 请求人 `charles`），独立性要有说明 | 8.2 |
| C9 | CR 目录分在 `07_cr`（CR-015 起）和 `09_cr`（CR-001 至 014），CR-022 缺号，CR-026 状态为 `new` | 缺号要解释（取消或在别处）；打开状态的 CR 不会进入发布 | 8.2、8.3 |

没发现问题的地方（供参考，不是通过的结论）：七条覆盖链全部 100%，`verify dhf --strict` 通过，发布包能生成 PDF，`build validation` 全部通过。

## 6. 记录方式

每条发现一行，审核后由负责人归类并转成待办。严重度用审核员自己的用语（例如：重大、次要、观察项），不要替他换算。

| 编号 | 发现（原话） | 条款 | 严重度 | 证据位置 | 归属 | 处理 | 状态 |
|---|---|---|---|---|---|---|---|
| A-01 | | 例：8.1.2 | | 文件或命令 | MedHarness / ContourLab / 两者 / QMS（范围外） | 修复、文档化、接受并写理由 | 开 / 关 |

归属规则：能靠改工具输出、文档或检查消除的，归 MedHarness；靠补内容、补流程的，归 ContourLab；属于质量体系的，记为「QMS（范围外）」，不算在零发现的度量里，但要如实写进结果。另记两项度量：审核耗时，以及 ContourLab 每个 CR 的合规耗时（G7 要求）。审核有结果前，README 和对外文字不写任何「已通过审核」之类的话。
