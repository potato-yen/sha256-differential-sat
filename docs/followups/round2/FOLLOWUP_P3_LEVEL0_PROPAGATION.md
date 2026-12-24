# 專項計畫 P3：Level-0 傳播檢查與傳播捷徑假說驗證

> **隸屬總計畫**：[`docs/followups/round2/FOLLOWUP_V2_PLAN.md`](FOLLOWUP_V2_PLAN.md)（共同模型、CNF 契約與驗證紀律見總計畫 §3，本文件僅記載 P3 專屬設計與實作細節）。
> **狀態**：已定案（已完成兩輪獨立審查修訂並獲使用者確認，準備進入實作階段）。

---

## 1. 專項目標與研究問題

在 Round 1 `c-context` 中，僅 4 條單位子句的 `Cs9+Cs10`（兩份訊息之 $e_8[31]=1$ 與 $e_9[31]=1$）使 `B` 的平均 PAR2 下降 57%、中位衝突數下降 65%。命題 2 已從代數證明這 4 條子句在基礎 CNF 加上 `B` 的任何解中必然成立（零剪枝）。本專項對「傳播捷徑工作假說」進行求解器層級之機制檢驗，回答四個子問題：

1. **Q1（純單元傳播）**：僅給 `B` 時，標準布林單元傳播（Pure BCP）能否在 decision level 0 推導出 $M_1, M_2$ 的 $e_8[31]=1$ 與 $e_9[31]=1$？
2. **Q2（求解器預設預處理與 effort 敏感度）**：在零搜尋決策（`decisions == 0`）下，Kissat 4.0.4 的初始預處理（`probe_initially`：congruence、backbone、sweep、factor 與條件觸發之 substitute）能否在 decision level 0 固定這 4 個 literal（或其等價代表元）？解除 sweeping effort 限制後結果是否改變？
3. **Q3（瓶頸定位）**：若僅給 `B` 時根層級未固定，改直接加入命題 2 之中間結論 **`B+W9+W10`**（$\Delta W_9 = \Delta W_{10} = 0$）或完整 **`A+B`** 後，根層級能否固定 $e_8[31]=1, e_9[31]=1$？藉此區分瓶頸落於「訊息排程倒推段（$W_{16}, W_{17} \to W_9, W_{10}$）」或「第 9、10 步 `Ch` 模加段」。
4. **Q4（搜尋期間行為）**：在 Kissat 4.0.4 預設完整求解 `B` 的過程中，目標 literal（或其代表元）是否會在衝突分析或 inprocessing（含 BVE、vivify、sweeping）後被固定於 `level == 0`（記錄首次固定之階段、conflicts、decisions），抑或直到回傳 `SAT` 都從未於 level 0 固定？

---

## 2. 實驗設計

### 2.1 三階段推導行為的嚴格定義（依 Kissat 4.0.4 原始碼核實）

經查核本專案鎖定之 Kissat 4.0.4 原始碼（`search.c`、`preprocess.c`、`probe.c`、`options.h`、`eliminate.c`、`fastel.c`、`kimits.c`、`lucky.c`、`inlineassign.h`、`flags.c`、`compact.c`），三個觀測階段精確定義如下：

| 階段代號 | 精確操作定義 | Kissat 4.0.4 實際執行之推理機制 | 對應測試方式與防洩漏要求 |
|---|---|---|---|
| **Stage 1：Pure BCP** | 純布林單元傳播固定點（從輸入 CNF 原始單位子句反覆傳播至收斂） | 僅 Unit Propagation；無等價替換、無 lucky、無任何預處理 | (a) 獨立 Python worklist BCP 引擎；(b) Kissat Probe `--preprocess=0 --lucky=0 --decisions=0`（此時 `kissat_initially_propagate` 不執行，傳播發生於搜尋迴圈首次 `kissat_search_propagate`，隨即於 `decision_limit_hit` 結束）。 |
| **Stage 2：L0-Preprocess** | 執行 Kissat 4.0.4 初始預處理，在**任何一次分支決策前**停止（`decisions == 0, conflicts == 0`） | `preprocess.c` 呼叫 `probe_initially`（`probe.c:44-67`），流程為：**congruence（若發現等價則緊接 substitute）→ backbone → sweep（若發現等價則緊接 substitute）→ 若前兩者皆未觸發 substitute 則末尾補跑一次 substitute → factor**。**注意**：Kissat 4.0.4 預設 `fastel=0` 且 `eliminateinit=500`、`probeinit=100`，故 Stage 2 **不含 BVE、不含 failed-literal probing、亦不含 vivify**；且此時不會觸發 `kissat_compacting`（僅在 `reduce.c` 呼叫）。 | 設 `--lucky=0 --decisions=0`，**嚴禁修改 `probeinit` 或 `eliminateinit` 為 0**（否則 `search.c` 迴圈會在 `decision_limit_hit` 前洩漏額外 probing／BVE）。另增一組 **effort 敏感度掃描**（見 §2.4）檢查預設 `SET_EFFORT_LIMIT` 是否為推導瓶頸。 |
| **Stage 3：Search & Inprocessing** | 以**完整預設選項**（含 `lucky`、`preprocess`、inprocessing、BVE 與 compaction）執行正常搜尋至 `SAT`（300 s 上限） | 完整 CDCL 衝突學習 + 搜尋期 probing / vivify / sweeping / BVE / compaction | 於 20 個代表性 seeds（`201–220`）透過唯讀觀察點記錄目標（或其代表元）首次於 `level == 0` 被固定之階段（`preprocessing` / `probing` / `focused` / `stable`）、`conflicts`、`decisions` 與 `propagations`，並以未修改 Kissat 之 DRAT 證明檔交叉核對。**Probe 僅作機制觀測，不作正式效能計時依據（定案 D4）。** |

> **禁止的方法論陷阱**：將目標否定單位（如 `-lit(M1.e8[31])`）加入 CNF 後以 `--decisions=0` 測是否 `UNSAT`，實質測的是「對該位元主動做 failed-literal 反證」，其推理強度嚴格大於被動 level-0 推導。此類 refutation probe **不可**用來回答 Q1/Q2，若需補充僅能明確另標為「主動反證探查」。

### 2.2 觀測目標 Literal 與被替換變數的等價追蹤（關鍵技術約束）

所有目標 literal 一律由共用 `mapping.json`（SHA-256 `860f52d6…`）動態查詢，絕不硬編碼變數編號：

1. **核心目標（4 個外部 literal）**：`M1.after_step[8].e[31]`、`M2.after_step[8].e[31]`、`M1.after_step[9].e[31]`、`M2.after_step[9].e[31]`。
2. **附帶診斷觀測點**：全部 7 條 Group C 單一位元條件（雙訊息共 14 個外部 literal），以及命題 2 中間鏈 `W0..2, W9..10, W12..17` 之 M1／M2 對應位元等價關係。
3. **必須處理等價替換（SCC Substitution）與 BVE 導致之 `eliminated` 狀態**：
   - 經查證 `flags.c:78-100`（`kissat_mark_eliminated_variable`）、`substitute.c:259`、`eliminate.c` 與 `fastel.c:455`：當 `B` 施加 $\Delta e_8[31] = 0$ 與 $\Delta e_9[31] = 0$ 時，CNF 中存在二元等價子句 `M1.e8[31] ↔ M2.e8[31]` 與 `M1.e9[31] ↔ M2.e9[31]`。在 Stage 2 的 `kissat_substitute` 中，**每對中的其中一個變數必然被標記為 `import->eliminated = true`**，此時其 `import->lit` 會被改寫成 `solver->eliminated` 堆疊索引，**不再是內部 literal**，不可直接拿去查 `solver->values[]`！
   - 因此每個目標外部 literal 的查詢結果必須定義為**四態**（嚴格先查 `import->eliminated` 與有號代表元映射表）：
     1. `fixed_true`（`+1`）
     2. `fixed_false`（`-1`）
     3. `unfixed`（`0`）
     4. `eliminated_via_repr` 或 `eliminated_bve`：
        - 若 `import->eliminated == true` 且在 `substitute.c`／`congruence.c` 紀錄之有號代表元映射表中存在 `(eliminated elit → signed repr elit)`，則歸為 `eliminated_via_repr`，沿路徑壓縮解析最終代表元（含極性反轉）之 level-0 狀態，並**同時回報直接狀態與代表元解析狀態**；
        - 若 `import->eliminated == true` 且**不在**代表元映射表中（涵蓋 `eliminate.c` 與 `fastel.c:455` 兩條 BVE 消除路徑），則一律歸為 **`eliminated_bve`**（不可判定，不猜測）。

### 2.3 受測真實 18 步 CNF 變體矩陣（9 個研究受測組）

> **重要原則（工具驗收與研究觀測分離）**：下表 9 個真實 18 步 SHA-256 變體**全數屬於待觀測之研究對象**，其於 Stage 1/2/3 之任何輸出（包含 `none` 在預處理下是否固定目標 literal）均作為實測數據如實記錄，**不得設為工具正確性驗收條件**。工具正確性一律以 §4 Step 4 與 §5.1 定義之**答案已知、且經 Kissat 計數器資格認證之人工合成 CNF** 建立陰／陽性與四態對照。

| 變體 | 研究目的 | 實驗設計角色 |
|---|---|---|
| `none` | 觀測無差分約束之基礎 18 步 CNF 根層級行為 | 無差分基線參考組（待觀測研究結果） |
| `B+Cs9+Cs10` | 觀測已顯式納入目標 4 條單位子句時之基準狀態 | 顯式目標參考組 |
| **`B`** | **核心受測組** | 回答 Q1、Q2、Q4 |
| `B+Cs9`、`B+Cs10` | 觀測給出其中一條後，另一條能否於 level 0 連帶推出 | 對應 P2 單步細分 |
| **`B+W9+W10`** | **關鍵瓶頸定位組**（直接給 $\Delta W_9 = \Delta W_{10} = 0$，跳過 $W_{16}, W_{17}$ 排程倒推） | 回答 Q3（區分排程段 vs. `Ch` 段） |
| **`A+B`** | 完整訊息＋狀態差分 | 對比 `B` vs `A+B` 根層級差異 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 對應 P2 消融組 `B+C\Cs9+Cs10` | 觀測其餘 30 條 C 能否間接促成 level-0 固定 |
| `B+C` | 完整 B+C 參考組 | 完整對照組 |

### 2.4 Kissat 4.0.4 Stage 2 預處理子模組拆解與 Effort 敏感度（修正自原始碼）

查核 `preprocess.c:14-27` 與 `options.h:90-95` 確認：
- `kissat_preprocessing` 要求 `preprocess=1`、`probe=1`、`preprocessprobe=1` 三者同時為真，否則整段初始預處理皆被跳過；
- Sweeping 預處理選項實際名稱為 **`preprocessweep`**（Kissat 原始碼拼法，單一 `s`）；
- `probe_initially` 受四個子開關控制：`preprocesscongruence`、`preprocessbackbone`、`preprocessweep`、`preprocessfactor`；且 `sweepcomplete=1` 會直接解除 sweeping effort 上限（`sweepmaxdepth` 預設即為 `3`，不須重複傳入 `--sweepmaxdepth=3` 或冗餘 `--sweepeffort=1000`）。

因此，對 `B`、`B+W9+W10`、`A+B` 之 Stage 2 拆解設定固定以 `--lucky=0 --decisions=0 --preprocess=1 --probe=1 --preprocessprobe=1` 為總閘，搭配以下 6 組子開關與 effort 敏感度配置：
1. **僅 substitute 基線**：四個子開關全設 `0`（僅剩末尾補跑一次之 `kissat_substitute`）。
2. **僅開 congruence**：`--preprocesscongruence=1`，其餘三項為 `0`。
3. **僅開 backbone**：`--preprocessbackbone=1`，其餘三項為 `0`。
4. **僅開 sweep**：`--preprocessweep=1`，其餘三項為 `0`。
5. **預設完整預處理**：四項全 `1`（預設 effort）。
6. **無上限 Sweeping 敏感度測試**：四項全 `1` 加上 `--sweepcomplete=1`（另可視需要追加 `--sweepcomplete=1 --sweepmaxdepth=5` 測更深局部視窗），區分「原則上 sweeping 推得出但受預設 effort 截斷」與「即使解除 effort 上限仍未固定」。

---

## 3. 驗證方法評估與 Kissat Probe 定案（定案 D4 & D7）

### 3.1 四種方法對比（依 Kissat 4.0.4 原始碼核實）

| 方法 | 可涵蓋階段 | 是否改動原版 Kissat | 能力與精確邊界 |
|---|---|---|---|
| **M-A：純 Python worklist BCP** | 僅 Stage 1 | 否 | 獨立、透明、可做單元測試；須另寫標準多遍 occurrence-list BCP（不可沿用 `tests/test_cnf.py` 的單遍 emitter-order `propagate`）。 |
| **M-B：未修改 Kissat DRAT 證明（`--no-binary`）** | Stage 1（派生單位）、Stage 2（部分）、Stage 3（部分） | 否 | 查核 `inlineassign.h:35-43` 確認：在 `level == 0` 且 `reason != UNIT_REASON` 時 Kissat **會**呼叫 `ADD_UNIT_TO_PROOF`，故純 BCP 派生單位與 `kissat_learned_unit` 皆會寫入 DRAT。限制在於：(1) 原始單位與 `sweep.c:407/869/950` 之 `kissat_assign_unit` 路徑不寫入 DRAT；(2) 看不到被等價替換變數與代表元之對應關係；(3) 缺乏首次固定當下的 `conflicts`/`decisions` 時間戳與階段標記。 |
| **M-C：獨立建置唯讀 Kissat 4.0.4 Probe（定案主方案，D4）** | **Stage 1 + Stage 2 + Stage 3 完整覆蓋** | **否（嚴禁修改原版原始碼與二進位；僅對獨立副本套用可審查 patch）** | (1) 單一固定出口掛鉤：`flags.c:60` 的 `kissat_mark_fixed_literal` 已接收所有 level-0 固定並已匯出外部 literal `elit`，直接在此寫出 JSONL 事件，並由 `solver->preprocessing`、`solver->probing`、`solver->stable` 判定階段；(2) 在 `substitute.c`／`congruence.c` 增設唯讀映射表記錄 `(eliminated elit → signed repr elit)`；凡 `import->eliminated == true` 且無映射紀錄者（涵蓋 `eliminate.c` 與 `fastel.c:455`）一律標為 `eliminated_bve`；(3) 補丁規模約 120–200 行 C，須通過人工合成對照（含 Kissat 計數器資格認證）與同機零行為漂移驗證；**僅作機制觀測，不得作正式效能計時依據**。 |
| **M-D：CaDiCaL 原生 C++ `Solver::fixed(lit)`（選配延伸，定案 D7）** | Stage 1 + Stage 2（CaDiCaL 側） | 否（官方 C++ API，極薄 C++ wrapper 連結 `libcadical`） | 列為 **Phase 2b 選配延伸，不阻塞 P3 主體驗收**；實作前須先實機確認 CaDiCaL 預設是否執行初始預處理（或須呼叫 `simplify(0)`）以及 `fixed(lit)` 對等價替換變數之回傳行為。 |

### 3.2 實作採用架構（定案 D4）

- 採用 **M-A（Python BCP）+ M-C（獨立唯讀 Kissat 4.0.4 Probe）+ M-B（未修改 Kissat DRAT 交叉核對）**。
- **原版完整性與同平台建置鐵律**：既有的 `build/kissat-4.0.4/` 原始碼工作樹與 `build/kissat-4.0.4/build/kissat` 二進位**嚴禁任何修改**。從同一 `rel-4.0.4` commit `8af8e56` 複製至獨立目錄 `build/kissat-4.0.4-probe/`，套用單一可審查補丁 `scripts/patches/kissat-4.0.4-level0-probe.patch` 並於**與正式執行相同之主機與工具鏈**以相同 `./configure` 參數建置。
- **Compaction 防護**：針對 Stage 3 的 compaction（`compact.c:39-60` 會把已固定變數合併至單一內部變數 `mfixed`），因事件紀錄於 `kissat_mark_fixed_literal` 當下直接輸出外部 `elit`，不受後續 compaction 影響；結束快照亦嚴格先查 `import->eliminated` 與代表元映射表再讀取 `solver->values`。

---

## 4. 實作步驟

### Step 1：純 Python 多遍 BCP 引擎與腳本骨架（`scripts/check_level0.py`）
1. 實作標準 occurrence-list worklist BCP fixpoint 函式 `bcp_fixpoint(nvars, clauses)`，回傳所有於 level 0 強制固定之賦值字典 `{var: bool}`、是否矛盾與傳播統計。
2. 呼叫 `scripts/followup.py` 的 `write_variant_batch`（落地全部 9 組 CNF 與 `mapping.json`）與 `verify_variant_batch`，從 `mapping.json` 動態查出 4 個核心目標 literal 與 14 個 Group C 單位條件 literal。
3. 執行 Stage 1（Pure BCP）並輸出結構化 JSON。

### Step 2：唯讀 Kissat 4.0.4 Probe 補丁與同機零行為漂移閘門
1. 撰寫 `scripts/patches/kissat-4.0.4-level0-probe.patch`（僅套用於獨立副本 `build/kissat-4.0.4-probe/`）：
   - 在 `flags.c:kissat_mark_fixed_literal` 加入唯讀事件輸出（記錄 `elit`、階段標記 `preprocessing/probing/focused/stable`、`conflicts`、`decisions`、`propagations`）；
   - 在 `substitute.c`／`congruence.c` 加入唯讀代表元紀錄表，記下 `(eliminated elit → signed repr elit)`；
   - 於 `kissat_search` 結束後依 `--probe-lits` 清單輸出四態查詢快照（`fixed_true` / `fixed_false` / `unfixed` / `eliminated_via_repr` / `eliminated_bve`；凡 `import->eliminated == true` 且無代表元紀錄者涵蓋 `eliminate.c` 與 `fastel.c:455` 皆標 `eliminated_bve`）。
2. 於 `Makefile` 新增 `build-kissat-probe` 目標及對應 `.PHONY`/`help` 行。
3. **同機零行為漂移與原版完整性檢查（修正跨平台誤報風險）**：
   - 驗證 `build/kissat-4.0.4/` git 狀態乾淨且 `build/kissat-4.0.4/build/kissat` SHA-256 零變動；
   - **主閘門（同主機、同工具鏈、覆蓋全部 4 個 Stage 3 變體）**：對 `B`、`B+W9+W10`、`A+B`、`B+Cs4+Cs5+Cs6+Cs7+Cs8` 在 seeds `201–205` 上比對 `build/kissat-4.0.4-probe/build/kissat` 與**同機原版 `build/kissat-4.0.4/build/kissat`** 重跑結果，強制斷言 `conflicts`、`decisions`、`propagations`、統計行與解碼後 `M1, M2` **逐項完全一致**。
   - **次要比對（Linux 正式執行主機）**：在與 Round 1 封存相同之 Linux AMD Ryzen 5 3600 主機上，額外核對 `B` 與 `B+Cs9+Cs10` 與封存檔 `docs/experiments/followups/c-context/runs.csv` 之確定性紀錄一致（於 macOS 開發機僅以同機原版重跑為主閘門，避免因編譯器／FMA 差異誤報）。

### Step 3：整合三階段掃描、DRAT 交叉核對與報表生成
1. `scripts/check_level0.py` 依序執行：
   - Stage 1：Python `bcp_fixpoint` vs. Kissat Probe `--preprocess=0 --lucky=0 --decisions=0` 交叉一致核對；
   - Stage 2：9 組變體之預設預處理，及 `B`、`B+W9+W10`、`A+B` 之 6 組子開關＋`--sweepcomplete=1` 敏感度掃描；
   - Stage 3：`B`、`B+W9+W10`、`A+B`、`B+Cs4+Cs5+Cs6+Cs7+Cs8` 在 seeds `201–220`（20 seeds，預設選項，300 s）之搜尋期 level-0 事件追蹤，並抽樣 3 個 seeds 與未修改 Kissat `--no-binary` 產出之 DRAT 證明檔核對。
2. 產出 `docs/experiments/followups-v2/level0-propagation/` 下的 `manifest.json`、`results.json` 與 `report.md`（嚴禁過濾或改寫任何與假說不符的實測紀錄）。

### Step 4：經 Kissat 計數器資格認證之人工合成對照單元測試（`tests/test_level0.py`）
以**答案完全已知、且每個 gadget 皆附帶精確選項組與 Kissat 內部計數器資格斷言**之小型人工合成 CNF（完全獨立於 18 步 SHA-256 實例）建立工具正確性測試，杜絕空轉測試：

| 對照類別 | 人工 CNF 構造原則 | 執行選項組 | 強制 Kissat 計數器資格斷言 | 預期 Probe 四態輸出 |
|---|---|---|---|---|
| **1. 人工陰性對照（無等價、無 backbone）** | 對稱三元可滿足 CNF，例如 `(x ∨ y ∨ z) ∧ (¬x ∨ ¬y ∨ ¬z)`（無二元等價結構，每變數皆在解中取 0 與 1） | Stage 1 & Stage 2 預設（`--lucky=0 --decisions=0`） | `units == 0`、`substituted == 0`、`congruent == 0` | `x, y, z` 於 Stage 1 & 2 全為 `unfixed` |
| **2. 人工直接／鏈式 BCP 陽性對照** | `(a) ∧ (¬a ∨ b) ∧ (¬b ∨ c) ∧ (¬d)`（另測矛盾 CNF） | Stage 1（`--preprocess=0 --lucky=0 --decisions=0`）＋ Python BCP | `units >= 4`（與 Python BCP 100% 一致） | `a, b, c: fixed_true`、`d: fixed_false` |
| **3. 人工未固定等價對照（正／反相）** | 正向 `(-x ∨ y) ∧ (-y ∨ x)` 與反相 `(u ∨ v) ∧ (¬u ∨ ¬v)` 搭配未約束三元子句（防止全消除） | Stage 2（`--lucky=0 --decisions=0`） | `substituted >= 2` 或 `congruent >= 1` | 每對之一為 `eliminated_via_repr` 且解析代表元為 `unfixed` |
| **4. 人工 Stage 2 子開關專屬陽性對照** | (a) **Substitute gadget**：`(a ∨ b) ∧ (a ∨ ¬b)`；<br>(b) **Sweep 專屬 gadget**：4 條三元子句 `(a ∨ b ∨ c) ∧ (a ∨ b ∨ ¬c) ∧ (a ∨ ¬b ∨ c) ∧ (a ∨ ¬b ∨ ¬c)`；<br>(c) **Congruence／Backbone gadget**：實作時於 `test_level0.py` 建構並實機鎖定對應 Kissat 計數器 | 分別搭配對應開關開／關（如 sweep gadget 比較 `--preprocessweep=1` vs `--preprocessweep=0`） | (a) `substitute=0` 時 `units==0`、開啟時 `units>=1`；<br>(b) `preprocessweep=0` 時 `units==0`、開啟時 `sweep_units>=1`；<br>(c) 對應 `congruent`/`backbone_units` $>0$ | Stage 1 為 `unfixed`；對應子開關開啟時 Stage 2 為 `fixed_true`，關閉時回退為 `unfixed` |
| **5. 人工 Stage 3 學習單位＋代表元固定對照** | 構造含二元等價對（正向 `x ↔ y` 與反相 `u ↔ ¬v`）並以小型不可滿足核心（如 PHP(3,2) 受選擇器 `¬x`/`¬u` 守衛）迫使搜尋產生衝突才於 level 0 學習 `(x)` 與 `(u)`；另附一組 `--preprocess=0 --lucky=0` 純搜尋學習單位對照 | (a) 預設選項完整搜尋（測 Stage 2 先替換、Stage 3 衝突後固定代表元）；<br>(b) `--preprocess=0 --lucky=0`（測純搜尋學習單位） | 強制斷言 `conflicts > 0`（確認非 Stage 2 預先固定），且 (a) 具 `substituted >= 2` | Stage 3 JSONL 事件記錄 `conflicts > 0` 與非 `preprocessing` 階段；快照中 `y` 經代表元解析為 `fixed_true`、`v` 經反相代表元解析為 `fixed_false` |
| **6. 人工 BVE 消除對照（`eliminated_bve`）** | 含可由 BVE 消除變數 `e`（出現於非等價三元子句，如 `(e ∨ p ∨ q) ∧ (¬e ∨ r ∨ s)`）並附加獨立不可消除子句保持公式非空 | `--fastel=1 --lucky=0 --decisions=0`（覆蓋 `fastel.c:455` 路徑；另於衝突後驗證 `eliminate.c` 路徑） | 強制斷言 `eliminated >= 1`（確認 BVE 確實執行且變數不在代表元表中） | `e` 精確回報為 **`eliminated_bve`**（絕不誤報為 `fixed_*` 或 `unfixed`） |

- 於 `Makefile` 新增 `test-level0` 目標（執行上述 6 類人工合成對照、跨引擎 Stage 1 一致性與同機 Probe 零行為漂移檢查，不阻塞免 solver 之 `make test`）。

---

## 5. 驗證標準（嚴格區分工具驗收與研究觀測）

### 5.1 工具正確性驗收關卡（全數須通過，且完全不預設任何 18 步研究結果）

1. **既有測試零迴歸**：`make test` 全數通過。
2. **人工合成陰／陽性與四態對照全過（含計數器資格認證）**：`tests/test_level0.py`（及 `make test-level0`）涵蓋 Step 4 全部 6 類人工 CNF 與對應 Kissat 內部計數器斷言，全數精確通過。
3. **Stage 1 跨引擎實作一致**：獨立 Python `bcp_fixpoint` 與 Kissat Probe `--preprocess=0 --lucky=0 --decisions=0` 在所有人工 CNF 與 9 組真實 18 步 CNF 上的固定狀態 100% 一致（此項驗證兩套 BCP 實作等價，而不對真實 CNF 的固定與否預設預期值）。
4. **原版完整性與同機零行為漂移通過（定案 D4）**：原版 `build/kissat-4.0.4/` 原始碼與二進位 SHA-256 零變動；Probe 版在同主機／同工具鏈下，於全部 4 個 Stage 3 變體（seeds `201–205`）之 `conflicts`、`decisions`、`propagations`、統計行與解碼訊息與原版重跑完全一致（Linux 正式主機另比對 Round 1 封存值）。
5. **DRAT 抽樣交叉核對通過**：抽樣 Stage 3 seeds 中，所有非 sweeping 學習單位與未修改 Kissat `--no-binary` 產出之 DRAT 證明檔一致。

### 5.2 研究實驗觀測紀律（非工具驗收條件）

- 9 組真實 18 步 CNF（包含 `none`、`B`、`B+Cs9+Cs10`、`B+W9+W10`、`A+B`、`B+C\Cs9+Cs10`、`B+C` 等）在 Stage 1/2/3 的固定狀態與搜尋事件，**全部作為待觀測之實驗結果**。
- **任何與研究假說或直覺不符的觀測**（例如 `none` 在預處理後固定了任一目標 literal，或 `B` 在 Stage 1／Stage 2 即固定 `e8[31]`/`e9[31]`），**必須 100% 如實保留於 `results.json` 與 `report.md` 並記錄成因分析**，嚴禁修改測試斷言、工具或過濾資料以迎合預期。
- Probe 所記錄之牆鐘時間僅供診斷參考，**嚴禁作為正式效能計時數據引用**。

---

## 6. 預期產出

- 程式碼、補丁與測試：`scripts/check_level0.py`、`scripts/patches/kissat-4.0.4-level0-probe.patch`、`tests/test_level0.py`、`Makefile`（`build-kissat-probe`、`test-level0`）；若後續啟動 D7 選配延伸則另含 CaDiCaL C++ `fixed()` wrapper 原始碼與建置目標。
- 封存結果：`docs/experiments/followups-v2/level0-propagation/`（`manifest.json`、`results.json`、`report.md`），含：
  - 9 組真實變體 × 3 階段之目標四態與代表元解析總表；
  - `B`、`B+W9+W10`、`A+B` 之 6 組預處理子開關與 `--sweepcomplete=1` 敏感度對照表；
  - Stage 3（20 seeds）首次於 level 0 固定之比例、衝突數分布與觸發階段摘要。

---

## 7. 機制主張邊界與研究限制（嚴格預先界定）

預先規定五種可能實測結果各自**可支持的主張**與**明確禁止的過度宣稱**：

| 可能實測結果 | 可嚴謹主張的結論 | 明確禁止的過度宣稱 |
|---|---|---|
| **結果 0**：`B` 在 **Stage 1（Pure BCP）即已固定**目標 | **直接推翻**「純 BCP 無法推導 `Cs9+Cs10`」的前提，顯示該 4 條單位子句在 BCP 層級即為冗餘；必須全面重寫加速機制假說，改向子句出現順序、傳播佇列優先順序或初始啟發式軌跡擾動方向檢視。 | 不可繼續宣稱「補上原本缺失的根層級推導」或「傳播捷徑」。 |
| **結果 A**：`B` 在 Stage 1（Pure BCP）與 Stage 2 預設預處理下均**未固定**目標（含代表元），且 Stage 3 多數 seeds 需大量衝突後（或至 SAT 皆未）固定 | 證實：在現行二輸入 ripple-carry CNF 與 Kissat 4.0.4 **預設預處理 effort 限制下**，求解器於根層級未觀測到自行推導命題 2 蘊含之 `Cs9+Cs10`；顯式加入 4 條單位子句確實補上了原本缺失的根層級賦值。（另結合 `--sweepcomplete=1` 敏感度結果，區分是受限於預設 effort 還是即使解除 effort 上限仍未推出。） | 不可宣稱「求解器原則上永遠無法推導」；亦**不可宣稱**「省去推導這 4 個 bit 是 57% PAR2 加速的唯一因果機制」（仍可能涉及 VSIDS、初始相位與子句學習路徑之次級效應）。 |
| **結果 B**：`B` 在 Stage 1 未固定，但在 Stage 2 預設預處理（例如 `preprocesscongruence` 或 `preprocessweep`）**已固定**目標（含代表元） | **推翻**「Kissat 預設預處理無法推導 `Cs9+Cs10`」的假說；將加速機制重新歸因於「省去預處理步驟成本」或「改變初始子句與啟發式啟動軌跡」。 | 不可繼續沿用「預設根層級未推導」作為論文解釋。 |
| **結果 C**：`B` 在 Stage 2 未固定，但 `B+W9+W10` 或 `A+B` 在 Stage 2 **已固定** | 將預設根層級推導瓶頸精準定位於**「跨越 $W_{16}, W_{17}$ 32-bit 模加排程倒推 $W_9, W_{10}$」**，而非第 9、10 步的 `Ch` 局部結構。 | 不可外推至多輸入 Espresso 加法器或其他 CNF 編碼。 |
| **結果 D**：目標變數在 Stage 3 遭 BVE 消除（`eliminated_bve`）且無單一等價代表元可對應 | 如實標記為「於 BVE 後不可直接判定該外部變數之 level-0 固定值」，僅報告消除前最後可觀測狀態。 | 不可將 `eliminated_bve` 誤計為「未固定」或「已固定」。 |

**共同限制**：
1. 所有機制結論僅適用於本專案之 18 步二輸入 ripple-carry CNF 編碼與受測求解器版本，不可泛化為所有 CDCL 求解器或所有 SHA-256 編碼之通則。
2. 本專項僅觀測 `level == 0` 之全局固定；求解器仍可能在較高決策層（`level > 0`）透過局部學習子句隱含利用相關約束。

---

## 8. 風險評估與緩解措施

| 風險 | 可能性 | 影響 | 緩解措施 |
|---|---|---|---|
| **等價替換（`substitute.c`）使目標之一落入 `import->eliminated=true` 導致誤讀 `solver->values`** | **必然發生**（`B` 具二元等價） | 高（直接產生錯誤數值） | 強制先檢 `import->eliminated`，區分 `eliminated_via_repr` 與 `eliminated_bve`（涵蓋 `eliminate.c` 與 `fastel.c:455`），並以通過計數器資格認證之人工正／反相代表元與 BVE CNF 測試。 |
| **人工 gadget 未實際觸發目標預處理／搜尋機制造成空轉驗收** | 已排除（設計防範） | 高 | Step 4 強制為每個 gadget 附帶 Kissat 內部計數器斷言（`substituted`、`congruent`、`sweep_units`、`eliminated`、`conflicts`）與開／關對照。 |
| **將預期研究結果誤設為工具驗收條件造成確認偏誤** | 已排除（設計防範） | 高 | 工具正確性驗收完全建立在答案已知之人工合成 CNF 上；9 組真實 18 步變體僅作實驗觀測，任何反直覺結果皆如實保留。 |
| **跨平台編譯器／FMA 差異導致零行為漂移比對封存值誤報** | 中 | 中 | 以同主機／同工具鏈重跑原版 Kissat（覆蓋全部 4 個 Stage 3 變體）為主閘門；Linux 正式執行機上另核對 Round 1 封存值。 |
| **Kissat 唯讀補丁引入細微行為漂移或誤當正式計時** | 低 | 高 | 嚴禁修改原版原始碼與二進位；僅於獨立目錄套用唯讀觀察 patch；強制通過零行為漂移驗證；明文禁止將 Probe 時間用於正式效能比較。 |
| **Stage 3 中 compaction 改寫內部 literal 編號或誤混入 `lucky` 賦值** | 低 | 中 | `kissat_mark_fixed_literal` 當下直接匯出外部 `elit`；Stage 1/2 一律顯式設定 `--lucky=0`。 |
