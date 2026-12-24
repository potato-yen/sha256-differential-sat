# 專項計畫 P1：CaDiCaL 跨求解器完整實驗（900 runs + Kissat Bridge 200 runs）

> **隸屬總計畫**：[`docs/followups/round2/FOLLOWUP_V2_PLAN.md`](FOLLOWUP_V2_PLAN.md)（共同模型、CNF 契約、驗證紀律、統計方法假設、統一決策規則與 S0 `scripts/stats_v2.py` API 契約見總計畫 §3，模組所有權見 §4.1，本文件僅記載 P1 專屬設計與實作細節）。
> **狀態**：已定案（已完成兩輪獨立審查修訂並獲使用者確認，準備進入實作階段）。
> **決議 D5 執行紀錄**：Pilot 與 `--seed` 隨機行為診斷已完成，配置鎖定為 CaDiCaL 預設（`solver_options = []`），據以載入報表的方法論限制見 [`FOLLOWUP_P1_SEED_DIAGNOSTIC.md`](FOLLOWUP_P1_SEED_DIAGNOSTIC.md)。該文件同時更正本文件 §2.3 與 Step 1 所載之 `--conflicts=5000`（實際旗標為 `-c`）。

---

## 1. 專項目標與待檢驗命題

既有正式 8 組（800 runs）與 Round 1 延伸實驗（7,100 runs）全部基於 Kissat 4.0.4。依官方摘要頁（全文尚未核對），近作 Feng & Gao（2026，IACR ePrint `2026/1505`）指出閘層級（`Ch`/`Maj`）conditional-affine 冗餘子句在 CaDiCaL 與 Kissat 上的表現分歧。本研究探討的並非閘層級子句而是路徑約束組與跨步排程蘊含單位子句，故本專項定位為**檢驗本研究既有核心結論在第二套主流 CDCL 求解器（CaDiCaL）上的穩健性，並量化兩求解器之間在各約束效應上的交互作用差異**，而非對 Feng & Gao 的重現或反駁。

本專項預先指定檢驗六項研究命題（M1–M6；**衝突數因逾時截尾，一律歸入描述性觀察而非確認性主張**）：

1. **M1（B 在四種背景下皆加速）**：在 CaDiCaL 下，加入 `B` 是否在全部四種背景（`none→B`、`C→B+C`、`A→A+B`、`A+C→A+B+C`）皆顯著降低 PAR2（且於主效應層級為三組約束中幅度最大之負向效應，由 Family P1-A′ 共同檢視）？
2. **M2（C 的背景反轉交互作用）**：在 CaDiCaL 下，單獨加入 `C`（`none→C`）是否惡化、疊加於 `B`（`B→B+C`）與 `A+B`（`A+B→A+B+C`）時反轉為加速，**且對應之差中差交互作用 `(B→B+C) − (none→C)`、`(A+B→A+B+C) − (none→C)` 與 `B×C` 因子交互作用皆顯著為負**？
3. **M3（已有 B 時加 A 減速）**：`B → A+B` 在 CaDiCaL 下是否顯著提高 PAR2？
4. **M4（速度、偏離與完整符合三者分離）**：CaDiCaL 找到的碰撞是否呈現與 Kissat 類似的偏離結構（`B → B+C` 消除 `ΔW4, W5, W7` 偏離、`A → A+C` 消除 `Δe4 → Δf5 → Δg6 → Δh7` 斜線，以及 `A` 上凍結 W5 八位元規則之描述性重現）？
5. **M5（零剪枝冗餘子句加速）**：在 CaDiCaL 下，`B → B+Cs9+Cs10`（命題 2 已證明零剪枝之四條單位子句）是否顯著降低 PAR2？其與完整 `B+C` 的邊際差距如何？
6. **M6（Solver × A/B/C 與 Solver × 冗餘子句之跨求解器交互作用，定案 D6.4）**：Kissat 4.0.4 與 CaDiCaL 在 7 項 $2^3$ 因子效應（主效應 `A`、`B`、`C`，二階 `A×B`、`A×C`、`B×C`，三階 `A×B×C`）及 `B → B+Cs9+Cs10` 效應上，是否存在顯著的跨求解器效應差（並以相對比值與 RMST 敏感度區分整體速度縮放與真實結構差異）？

---

## 2. 實驗設計

### 2.1 待測配置與統一命名（9 組 × 100 seeds = 900 runs）

不採抽樣驗證，在單一完整批次中同時納入基礎 8 組與 `B+Cs9+Cs10`。為避免檔名、CSV、排程與報表之間出現多套命名映射，**本專項所有內部鍵值、CNF 檔名與 `runs.csv` 統一採用 `scripts/followup.py` 既有的標準變體名稱**，僅在報表輸出基礎 8 組時於 summarizer 內建固定對照表（`VARIANT_TO_MASK`）並列顯示三位元 ABC 編碼：

| 標準變體名稱（統一鍵） | 對應 ABC 編碼 | 附加約束 | 總子句數（含 149,402 基礎） |
|---|---|---|---:|
| `none` | `000` | 無 | 149,402 |
| `C` | `001` | Group C（64 條位元條件） | 149,516 |
| `B` | `010` | Group B（36 字 `Δa, Δe`） | 151,706 |
| `B+C` | `011` | B + C | 151,820 |
| `A` | `100` | Group A（18 字 `ΔW0..17`） | 150,554 |
| `A+C` | `101` | A + C | 150,668 |
| `A+B` | `110` | A + B | 152,858 |
| `A+B+C` | `111` | A + B + C | 152,972 |
| `B+Cs9+Cs10` | —（第 9 組） | B + `e8[31]=1, e9[31]=1`（4 單位子句） | 151,710 |

- **CNF 子句本體一致**：直接呼叫 `scripts/followup.py` 的 `write_variant_batch`／`verify_variant_batch` 產生全部 9 份 CNF 與共用 `mapping.json`；前 8 組去除註解標頭後之子句本體與 `abc-000.cnf`–`abc-111.cnf` 逐位元組相同（既有 `tests/test_followup.py` 已驗證）。
- **逐原子 C 驗證**：復用 `scripts/run_followup.py` 的 `verify_variant_pair`（內部呼叫 `followup.pair_evidence` 與 `violated_atoms`），並記錄 `deviations`、`delta_w`、`group_c_m1_flags`、`group_c_m2_flags`。針對 `A`（`100`）之成功碰撞執行凍結 W5 八位元規則檢查——此項定位為**預先指定之描述性重現查核**（不修改凍結規則）；若 `A` 在 CaDiCaL 上有逾時，須註明僅能分類成功樣本之潛在選擇偏誤。

### 2.2 求解器鎖定、Seeds 與 Kissat Bridge（定案 D1 & D2）

- **CaDiCaL 版本鎖定（D1）**：於 Step 1 先以 `git ls-remote --tags https://github.com/arminbiere/cadical.git` 確認穩定版 `rel-2.2.1`（或最新穩定 2.x release），**鎖定其完整 commit SHA**，建置於 `build/cadical-<version>/`。`manifest.json` 記錄 `solver_name="cadical"`、`solver_version`（`cadical --version` 實測值）、`solver_commit`、`solver_compiler`、`solver_build_flags`、`solver_sha256`、`rss_source="cadical_stdout_mb"`、`python_version` 與 `solver_options`。
- **CaDiCaL Formal（D2）**：採 **`101–200`**（100 個共用 seeds），區塊內以 `schedule_seed=0` 對 9 組配置亂序排程（900 jobs），每次 **300 秒** solver wall-clock、**12 workers**，與正式 Kissat 批次相同主機（AMD Ryzen 5 3600），支援 `--shard-seeds` 多機分片。
- **Kissat Bridge 批次（`kissat-bridge-101-200`，定案 D2 納入必執行範圍）**：由 P2 在 `scripts/followup.py` 的 `V2_PLANS` 註冊專屬 `"kissat-bridge"` plan（`variants=("B", "B+Cs9+Cs10")`、`default_seeds=range(101, 201)`、`disjoint_from=()`、`source="docs/followups/round2/FOLLOWUP_P1_CADICAL.md"`）。本專項直接執行 `python3 -m scripts.run_followup docs/experiments/followups-v2/kissat-bridge-101-200 --plan kissat-bridge`（200 runs，鎖定 Kissat 4.0.4，12 workers 約 1 分鐘），確保 manifest 語意正確且不與 `disjoint_from` 衝突，使 M5 與 M6 的 `Solver × (B→B+Cs9+Cs10)` 比較免於混用 Round 1 數據。

### 2.3 固定輸入驗收與 Pilot 實驗（隨機性規範依定案 D5）

1. **固定輸入驗收（`make test-cnf-cadical`）**：
   - 新增獨立測試檔 `tests/test_cnf_cadical.py`（不復用含 Kissat 版本斷言的 `test_run_experiment.py`），對 Sanadhya & Sarkar Tables 3、4 兩組已知碰撞在全部 **9 組變體**上固定 1,024 個輸入位元執行 CaDiCaL，預期 **18 次全部 `SAT`**（解碼與 C trace 一致），加上 2 個反例（於基準變體 `none` 上固定相同區塊、已知末態相異區塊）預期 **2 次 `UNSAT`**。
2. **Pilot 實驗（`cadical-pilot`，定案 D5）**：
   - **設定**：9 組 × 5 seeds（`1–5`）= **45 runs**，時限 **60 秒**，12 workers，**優先使用 CaDiCaL 預設配置（`solver_options=[]`）搭配 `--seed=<k>`**。
   - **四項觀測與閘門要求（不設硬性衝突數多樣性門檻）**：
     1. **預設 `--seed` 隨機行為診斷（D5 核心規範，含固定衝突預算對照）**：
        - 不採用「5 seeds 至少產生 4 個相異 `conflicts`」的硬性門檻。
        - **排除牆鐘雜訊（針對逾時組）**：因逾時 run 的 `conflicts`/`decisions` 受牆鐘時間浮動影響、無法判定搜尋軌跡是否隨 `--seed` 改變，Pilot 除記錄 45 runs 完整診斷表（欄位：`variant`、`seed`、`status`、`solver_seconds`、`conflicts`、`decisions`、`propagations`、`witness_sha256`）外，另加跑一組**純唯讀、不調參之固定衝突預算診斷**（以預設配置加 `--conflicts=5000` 在代表快組 `B` 與代表慢組 `none` 各跑 seeds `1–5`，檢視相同衝突數下的 `decisions`、`propagations` 與學習子句摘要是否隨 `--seed` 變化）。
        - 若觀察到隨機變異不足，**嚴禁自行調整選項後直接進入 Formal**：必須先實機查證 `--seed` 與 CaDiCaL 內建隨機化選項（如 `--shuffle`、`--shufflequeue`、`--walk` 等）的實際行為，撰寫簡短診斷報告提出「維持預設」或「特定固定選項」之建議與理由，**停下等待使用者確認**。
        - **方法論認知明文載入報告**：低隨機性本身也可能是求解器設計特性，**不可**為追求結果多樣性而反覆調參；同時，即使觀察到相異的 `conflicts` 數值，亦**不足以證明**不同 seeds 之搜尋軌跡具嚴格統計獨立性。
     2. **`SIGTERM` 逾時與統計完整度**：確認外部 wall-clock 送出 `SIGTERM` 後，CaDiCaL 是否在 2 秒寬限內輸出完整統計（`conflicts`、`decisions`、`propagations`、`maximum resident set size`）及退出碼行為；**若 CaDiCaL 捕捉 `SIGTERM` 後輸出統計並以正常碼退出（無 `s ` 狀態行），執行器一律判為 `TIMEOUT`**。若逾時筆缺統計，維持空值不補零並於報表標註有效樣本數 $n$。
     3. **Witness 相容性**：確認 CaDiCaL 的 `v` 行格式可由既有 `decode_witness` 零錯誤解碼並通過獨立 C 驗證。
     4. **300 秒預算預檢與配置鎖定**：觀察 60 秒下各組耗時與逾時情形；Formal 維持 300 秒固定預算。**Formal 啟動前須鎖定全部求解器選項與控制變量，嚴禁依據 Formal 結果事後調整配置。**

### 2.4 預先指定比較 Family、Solver × A/B/C 交互作用與四層解讀（定案 D6）

所有統計計算均透過共用模組 **`scripts/stats_v2.py`** 執行，並遵循總計畫 §3.4 之主檢定（studentized bootstrap-t / studentized permutation）、敏感度檢定（sign-flip）、統一決策規則（`−`/`+`/`0a`/`0a*`/`0b`/`0c`＋`robust`/`divergent`）與「未達顯著 $\neq$ 無效應／等效」禁令。

#### 2.4.1 Per-Seed 因子對比向量 $Z_{g,s}^{(k)}$ 顯式定義

對每個求解器 $g \in \{\text{Kissat}, \text{CaDiCaL}\}$、每個 seed $s$ 及因子子集 $F \subseteq \{A, B, C\}$（$|F| \in \{1, 2, 3\}$），定義單 seed 對比值（由 `stats_v2.factorial_seed_contrasts` 實作，權重與除數完全對齊 `scripts/summarize_experiment.py:factorial_effects`——主效應除 4、二階除 2、三階除 1）：
$$Z_{g,s}^{(F)} = \frac{1}{2^{3-|F|}} \sum_{m \in \{0,1\}^3} (-1)^{\#\{i \in F : m_i = 0\}} \, y_{g,s}(m)$$
兩項 M2 條件反轉差中差亦定義為單 seed 向量：
- $Z_{g,s}^{(\text{rev-B})} = [y_{g,s}(\text{B+C}) - y_{g,s}(\text{B})] - [y_{g,s}(\text{C}) - y_{g,s}(\text{none})]$
- $Z_{g,s}^{(\text{rev-AB})} = [y_{g,s}(\text{A+B+C}) - y_{g,s}(\text{A+B})] - [y_{g,s}(\text{C}) - y_{g,s}(\text{none})]$

第 8 項跨求解器對比定義為 $Z_{g,s}^{(\text{Cs9+10})} = y_{g,s}(\text{B+Cs9+Cs10}) - y_{g,s}(\text{B})$。上述 $y_{g,s}$ 在主尺度下為 **PAR2**，在無罰分敏感度尺度下為 **capped time（$c_{g,s} = \min(t_{g,s}, 300\text{ s})$，即 RMST(300 s)）**。

#### 2.4.2 M1–M6 預先指定比較 Family 總表（確認每項命題皆有對應檢定與 Holm 校正）

| Family（主尺度 Holm 數 $m$） | 對應命題 | 預先指定比較清單 | 主檢定、敏感度檢定與尺度規範 |
|---|---|---|---|
| **Family P1-A**<br>（$m = 8$，CaDiCaL 內 $2^3$ 條件簡單效應） | **M1**（4 條）<br>**M2 簡單邊**（3 條）<br>**M3**（1 條） | **M1**：`none→B`、`C→B+C`、`A→A+B`、`A+C→A+B+C`<br>**M2**：`none→C`、`B→B+C`、`A+B→A+B+C`<br>**M3**：`B→A+B` | **主尺度**：PAR2；**主檢定**：配對 studentized bootstrap-t（$R=10^4$）＋ Holm（$m=8$）；**敏感度**：配對 sign-flip（$B=10^5$，各自 Holm $m=8$）＋ 精確 sign test（非參數補充）＋ **RMST / Capped Time(300 s) 平行敏感度表**（各自 Holm $m=8$）。若 `C`（`001`）100% 逾時，涉及 `C` 之 PAR2 幅度標註「右設限截斷」。 |
| **Family P1-A′**<br>（$m = 9$，CaDiCaL 內 $2^3$ 因子效應與 M2 交互作用） | **M1 因子層級**<br>**M2 正式交互作用** | 7 項 $2^3$ 因子效應：`A`、`B`、`C`、`A×B`、`A×C`、`B×C`、`A×B×C`<br>＋ 2 項 M2 條件反轉差中差：`(B→B+C)−(none→C)`、`(A+B→A+B+C)−(none→C)` | 以每 seed 之 $Z_{\text{CaDiCaL},s}^{(k)}$ 執行單樣本 studentized bootstrap-t（主）＋ sign-flip（敏），各自於 $m=9$ 內 Holm 校正；併報 **RMST / Capped Time(300 s) 平行敏感度表**（解決「一邊顯著、一邊不顯著不等於交互作用」之方法論缺口）。 |
| **Family P1-B**<br>（$m = 2$，CaDiCaL 內第 9 組冗餘效應） | **M5** | `B→B+Cs9+Cs10`、`B+Cs9+Cs10→B+C`（另於新採集之 `kissat-bridge-101-200` 內獨立檢定 `B→B+Cs9+Cs10`，$m=1$） | 同 Family P1-A（PAR2 主尺度、studentized bootstrap-t 主檢定、sign-flip 敏感度、10% 實務門檻＋聯合相對 CI）。 |
| **Family P1-C**<br>（$m = 2$，CaDiCaL 內路徑結構變化） | **M4** | (1) `B→B+C`：「300 s 內成功且 `ΔW4, ΔW5, ΔW7` 三格同時為 0」比例<br>(2) `A→A+C`：「300 s 內成功且無 `Δe4` 斜線」比例 | 全體 100 seeds 配對精確 McNemar ＋ Holm（$m=2$）；**強制併報成功子集條件比例與 Fisher 精確檢定**以分離速度與結構（註明選擇偏誤）；實務門檻 $\ge 10\text{ pp}$。`A` 上凍結 W5 八位元規則重現計數列為**預先指定描述性重現查核**。 |
| **Family P1-D**<br>（$m = 8$，**跨求解器 Solver × 約束交互作用**，D6.4） | **M6** | 7 項 $2^3$ 因子效應之跨求解器差（CaDiCaL Formal 101–200 vs. Kissat Formal 101–200）：`Solver × A`、`B`、`C`、`A×B`、`A×C`、`B×C`、`A×B×C`<br>＋ 1 項 `Solver × (B→B+Cs9+Cs10)`（CaDiCaL Formal vs. Kissat Bridge 101–200） | **嚴禁跨求解器按相同 seed 編號配對！**<br>**唯一預先指定主尺度**：**PAR2 加法尺度**（以兩求解器各自獨立樣本 $Z_{g,1..100}^{(k)}$ 執行 Welch $t$ 雙樣本 studentized permutation，$B=10^5$，Holm $m=8$，並以各求解器獨立重抽樣 $R=10^4$ 得 95% CI）。<br>**兩項預先指定敏感度表（不混入主 $m=8$）**：<br>(1) **尺度無關相對比值敏感度（防整體速度倍數混淆）**：7 項因子各自除以該求解器 8 組總平均 PAR2（`independent_ratio_diff_ci`），`B→B+Cs9+Cs10` 除以各自 `B` 均值 PAR2；<br>(2) **RMST / Capped Time(300 s) 敏感度**：以無 $2T$ 罰分之 $c_{g,s}$ 重算 8 項。 |

**四層分析清楚分流（D6.5）**：
1. **統計顯著性**：上述五個預先指定 family（P1-A、P1-A′、P1-B、P1-C、P1-D）各自之主尺度 Holm `p_adj_primary` 與 `robustness` 標記；**特別標註**：Kissat Formal（`101–200`）為既已觀測資料，為並列方向對照而補算之 Kissat 內部顯著性一律標記為 **`post hoc` 參考檢定**（而 Kissat Bridge 與 CaDiCaL Formal 為本輪新採集資料）。跨求解器效應差未達顯著時，僅得表述為「未偵測到跨求解器顯著差異」，絕不宣稱兩求解器效應完全相等。
2. **實務效應大小**：點估計、相對 `before` 百分比差、未校正 95% CI 與 `−`/`+`/`0a`/`0a*`/`0b`/`0c` 分類；並對照跨求解器相對比值敏感度以區分「整體速度倍數差異」與「相對比例結構差異」。
3. **描述性觀察**：9 組耗時分布、`conflicts`/`decisions`/`propagations` 中位數（附有效樣本數 $n$ 與截尾標註）、`max_rss_bytes` 峰值（僅作資源監測）、偏離熱圖、存活曲線、`A` 上凍結 W5 八位元規則重現。
4. **探索性分析**：基礎 8 組中未列入 P1-A 的其餘 4 條條件邊（`none→A`、`C→A+C`、`A→A+C`、`B+C→A+B+C`）、無設限 `B` 條件子立方體跨求解器交互作用（`Solver × A|B`、`C|B`、`A×C|B`）及事後分層，一律標記 `exploratory`。

---

## 3. 實作步驟

> **前置相依**：Step 3（`scripts/summarize_cadical.py`）相依於共用統計模組 **S0（`scripts/stats_v2.py`）**；Kissat Bridge 執行相依於 P2 於 `V2_PLANS` 註冊 `"kissat-bridge"`；Step 1 與 Step 2 可與 S0 平行進行。

### Step 1：CaDiCaL 建置與輸出規格實機核對
1. 依定案 D1 查詢並鎖定 `arminbiere/cadical` `rel-2.2.1` commit SHA，建置於 `build/cadical-<ver>/`（記錄編譯器版本、編譯旗標與 binary SHA-256）。
2. 實機檢驗以下四項並留存原始樣本供單元測試使用：
   - `cadical --version` 輸出字串；
   - 預設配置下 `--seed=<k>` 與 `--conflicts=5000` 的實際行為（同時盤點內建隨機化／洗牌選項之正確旗標名，僅作 D5 診斷備用，不預先啟用）；
   - 統計行精確正則格式：`c conflicts:`、`c decisions:`、`c propagations:`、以及實際記憶體行文字（如 `c maximum resident set size of process:`；解析兩位小數 `MB` 並換算為 `max_rss_bytes = round(mb * 1024 * 1024)`，僅供資源監測）；
   - `SIGTERM` 訊號處理退出碼與統計輸出完整度（確認捕捉 `SIGTERM` 後是否回傳非訊號退出碼，以便執行器以「逾時且無 `s ` 狀態行 → `TIMEOUT`」精確對應）。

### Step 2：獨立執行器 `scripts/run_cadical_experiment.py`
考量既有 `scripts/run_followup.py` 與 `scripts/run_experiment.py` 內部寫死 Kissat 4.0.4 版本驗證、`parse_kissat_stats` 與 `args.kissat`，且不得改動 Round 1 manifest 結構以免舊批次比對失效，本專項採**最小風險的獨立分叉執行器**（約 250 行，唯讀複用總計畫 §4.1 凍結介面）：
- **明確複用清單**：
  - 自 `scripts/followup.py`：`validate_variants`、`write_variant_batch`、`verify_variant_batch`、`cnf_filename`、`ordered_atoms`、`parse_variant`、`table1`、`format_deviations`。
  - 自 `scripts/run_followup.py`：`verify_variant_pair`。
  - 自 `scripts/run_experiment.py`：`decode_witness`、`schedule`、`resolve_memory_limit`、`detect_cpu`、`detect_git_revision`、`atomic_write`、`save_json`、`wait_for_solver`、`digest`（並在逾時處理層補上「逾時送出 `SIGTERM` 後若無 `s ` 狀態行不論退出碼一律記為 `TIMEOUT`」之邏輯）。
- **CLI 介面（與既有執行器對齊，採用 `nargs="+"` 實際語法）**：
  ```sh
  python3 -m scripts.run_cadical_experiment <output_dir> \
    --phase {pilot,formal} \
    --variants none C B B+C A A+C A+B A+B+C B+Cs9+Cs10 \
    --seeds $(seq 101 200) [--shard-seeds ...] \
    --timeout 300 --workers 12 --schedule-seed 0 \
    [--solver-option ...] [--memory-limit-bytes ...] \
    --cadical build/cadical-<ver>/build/cadical \
    --trace-driver build/cnf_trace_driver
  ```
- 支援 `.lock` 防並行衝突、嚴格 `manifest.json` 比對（含 `solver_name="cadical"`、鎖定 `solver_version`/`solver_commit`/`solver_sha256`、`solver_compiler`、`solver_build_flags`、`python_version`）、中斷續跑與分片。

### Step 3：專用報表與跨求解器比較工具 `scripts/summarize_cadical.py`
新增獨立報表模組 `scripts/summarize_cadical.py`，**全部統計邏輯（含 `factorial_seed_contrasts`）集中唯讀匯入 `scripts/stats_v2.py`**（不自行實作統計公式）：
- **明確複用清單**：
  - 自 `scripts/stats_v2.py`：總計畫 §3.4.4 定義之全套配對、因子對比、RMST／capped time、跨求解器獨立重抽樣、相對比值、McNemar／Fisher、Holm 與 `classify_effect` 函式。
  - 自 `scripts/summarize_experiment.py`：`Run`、`CONFIGS`（僅供讀取 Kissat Formal 資料結構）。
  - 自 `scripts/followup.py`：`w5_table`、`format_w5_table`、`parse_deviations`。
  - 自 `scripts/summarize_followup.py`：`deviation_counts`（唯讀呼叫）。
- 內建 `VARIANT_TO_MASK` 映射，支援 `--shard` 合併與 `--compare-kissat <formal_dir> --compare-kissat-bridge <bridge_dir>` 產出 `cross_solver_comparison.md`，並依四層架構（統計顯著性／實務效應大小／描述性觀察／探索性分析）分節輸出。

### Step 4：測試與 `Makefile` 目標
1. `tests/test_cadical_experiment.py`：以假 CaDiCaL 腳本完整測試 CLI 驗證、真實 stdout 範例統計解析（含 MB→bytes 與缺失值）、`SIGTERM` 正常碼無 `s ` 行判為 `TIMEOUT`、續跑、分片合併、9 組 CNF 核對、UNSAT/ERROR 攔截、Family P1-A/A′/B/C/D 報表整合（含驗證打亂單側求解器 seed 順序後 Family P1-D 估計量與 p 值不變）。
2. `tests/test_cnf_cadical.py`：固定輸入 18 SAT（9 組 × Tables 3/4）+ 2 UNSAT 反例（於 `none` 上測試）。
3. `Makefile`：新增 `test-cnf-cadical` 目標及對應 `.PHONY`/`help` 行（比照 `test-cnf-kissat`，不納入免求解器之預設 `make test`）。

---

## 4. 驗證標準（獨立驗收關卡）

1. **既有測試零迴歸**：`make test`（已由 S0 納入 `tests/test_stats_v2.py`，並含 `tests/test_dashboard_data.py`）全數通過。
2. **新增單元測試全過**：`python3 -m unittest discover -s tests -p test_cadical_experiment.py` 全綠。
3. **固定輸入驗收全過**：`make test-cnf-cadical CADICAL=...` 通過 18 SAT + 2 UNSAT。
4. **Pilot 驗收通過（依定案 D5）**：45 runs 無 `ERROR`、無 `UNSAT`，witness 解碼、RSS 解析與 `SIGTERM` 統計均正常，並完成預設配置下 `--seed` 隨機行為診斷表（含固定衝突預算 `--conflicts=5000` 診斷）；**若發現變異不足，已提交診斷報告並獲得使用者書面確認鎖定配置後，方可進入 Formal**。
5. **Formal 與 Kissat Bridge 驗收通過**：CaDiCaL Formal 900/900 筆與 Kissat Bridge 200/200 筆完整覆蓋，0 `ERROR`、0 `UNSAT`，所有 `SAT` 經獨立 C 逐原子驗證，報表（含 Family P1-A/A′/B/C/D 與敏感度表）可完全離線逐位元組重算。

---

## 5. 預期產出

- 程式碼與測試：`scripts/run_cadical_experiment.py`、`scripts/summarize_cadical.py`、`tests/test_cadical_experiment.py`、`tests/test_cnf_cadical.py`、`Makefile`（`test-cnf-cadical`）。
- 封存數據與報表：
  - `docs/experiments/followups-v2/cadical-pilot/`（`manifest.json`、`runs.csv`、`report.md`）
  - `docs/experiments/followups-v2/cadical-formal/`（`manifest.json`、`runs.csv`、`report.md`、`cross_solver_comparison.md`）
  - `docs/experiments/followups-v2/kissat-bridge-101-200/`（`manifest.json`、`runs.csv`、`report.md`）

---

## 6. 風險評估與緩解措施

| 風險 | 可能性 | 影響 | 緩解措施 |
|---|---|---|---|
| **CaDiCaL 預設 `--seed` 隨機變異偏低，或逾時筆因牆鐘雜訊造成假性衝突數差異** | 中 | 高（影響樣本變異與詮釋） | 依定案 D5：Pilot 優先以預設配置實測並加跑固定衝突預算 `--conflicts=5000` 診斷排除牆鐘雜訊；若變異不足，先查明機制並提交選項建議與理由**待使用者確認**，不為追求多樣性反覆調參，亦不將相異衝突數誤判為統計獨立證明。 |
| **CaDiCaL 捕捉 `SIGTERM` 後以正常碼退出，導致 `wait_for_solver` 誤判為非逾時** | 中 | 高 | Step 1 實機核對 `SIGTERM` 退出碼；執行器規定凡達時限送出訊號且 stdout 無 `s SATISFIABLE`/`s UNSATISFIABLE` 行者一律判為 `TIMEOUT`；逾時筆缺統計維持空值不補零。 |
| **兩求解器整體速度倍數差異混淆加法尺度之 Solver × 約束交互作用** | 中 | 高 | Family P1-D 主表報 PAR2 加法交互作用，同時強制併報「尺度無關之相對比值敏感度表」與「RMST(300 s) 敏感度表」，區分比例縮放與結構差異。 |
| **CaDiCaL 在無 B 組別（`none/C/A/A+C`）出現嚴重右設限** | 中 | 中 | 維持 300 秒固定預算不事後改時限；所有相關 family 皆併報無 $2T$ 罰分之 RMST / Capped Time(300 s) 平行敏感度表，涉及 100% 逾時組時明註幅度截斷。 |
| **跨求解器比較誤將同 seed 編號相減或受非對稱差值干擾** | 低 | 高 | 由共用 `scripts/stats_v2.py` 強制實作獨立重抽樣與 Welch $t$ 置換，單元測試驗證打亂單側 seed 順序不影響結果；同批內採 studentized bootstrap-t 為均值差主檢定並附 sign-flip 穩健性標記。 |
| **900 runs 牆鐘耗時偏長（最壞 6.25 小時）** | 中 | 低 | 支援中斷續跑與 `--shard-seeds`；單獨排程執行避免與其他批次搶資源。 |
| **CaDiCaL 統計輸出格式隨小版本變動** | 低 | 中 | 鎖定單一 commit SHA（D1），於執行器強制核對 `cadical --version` 與 binary hash，單元測試綁定該版本真實 stdout 範例。 |
