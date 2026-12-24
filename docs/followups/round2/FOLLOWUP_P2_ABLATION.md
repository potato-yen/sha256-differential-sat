# 專項計畫 P2：B+C 與 A+C 的指定約束消融實驗（1,200 runs）

> **隸屬總計畫**：[`docs/followups/round2/FOLLOWUP_V2_PLAN.md`](FOLLOWUP_V2_PLAN.md)（共同模型、CNF 契約、驗證紀律、統計方法假設、統一決策規則與 S0 `scripts/stats_v2.py` API 契約見總計畫 §3，模組所有權與凍結介面見 §4.1，本文件僅記載 P2 專屬設計與實作細節）。
> **狀態**：已定案（已完成兩輪獨立審查修訂並獲使用者確認，準備進入實作階段）。

---

## 1. 專項目標與研究命題

Round 1 的 `c-context` 實驗（seeds 201–300）測試了將 Group C 各步驟**單獨加入**背景的效果，僅建立了充分性（sufficiency），尚未建立必要性（necessity）。本專項鎖定兩組核心研究命題：

1. **命題 P2-1（B 背景下 `Cs9+Cs10` 的加速必要性、其餘 C 條件淨負荷與單步貢獻）**：
   - Round 1 中單加 `Cs9+Cs10`（4 條可證冗餘單位子句）即讓 `B` 的平均 PAR2 降 57%（3.930 → 1.692 秒），甚至快於完整 `B+C`（2.126 秒）。
   - 核心問題：**從完整 `B+C` 移除 `Cs9` 與 `Cs10` 後，加速是否顯著回退（而其餘 30 條 C 單獨之淨效應為何）？在 `Cs9+Cs10` 之上疊加其餘 30 條 C（`c3`）是否帶來額外搜尋負荷？移除後 `ΔW4, W5, W7` 三格同時歸零的路徑鎖定是否仍維持？以及 `Cs9`（`e8[31]=1`）與 `Cs10`（`e9[31]=1`）個別加入／移除之邊際貢獻為何？**
2. **命題 P2-2（A 背景下 `Cs5` 的路徑收斂必要性與效率影響）**：
   - Round 1 中單加 `Cs5`（14 條條件）即讓 `A` 的 Table 1 完整符合率從 34/100 升至 100/100（`Δe4` 斜線歸零），而 PAR2 點估計略升 +6.855 秒（區間跨零）。
   - 核心問題：**從完整 `A+C` 移除 `Cs5` 後，`Δe4` 斜線偏離是否重現、Table 1 完整符合率是否顯著下降？以及移除後 PAR2 如何變化？**

---

## 2. 實驗設計

### 2.1 分批設計與定案變體清單（共 12 變體 × 100 seeds = 1,200 runs，定案 D3）

為避免高耗時組（`A` 背景約 85–100 秒）與秒級組（`B` 背景約 1.7–4 秒）混跑造成後段並行負載偏移，本專項拆成兩個各自包含完整基線與對照組的獨立子批次。**預先聲明：`ablation-bc` 與 `ablation-ac` 之間不進行任何跨批次比較。**

#### 子批次 P2-a：`ablation-bc`（B 背景消融，8 變體 × 100 seeds = 800 runs）

| 變體名稱（標準 `followup.py` 語法） | 報告簡稱 | 角色 | 附加 C 條件數（單訊息） | 總子句數 |
|---|---|---|---:|---:|
| `B` | `B` | 空白 C 基線（同批重測） | 0 | 151,706 |
| `B+Cs9+Cs10` | `B+Cs9+Cs10` | 正向對照（合加） | 2 | 151,710 |
| `B+C` | `B+C` | 完整 C 對照 | 32 | 151,820 |
| **`B+Cs4+Cs5+Cs6+Cs7+Cs8`** | **`B+C\Cs9+Cs10`** | **核心消融（同時移除 `Cs9, Cs10`）** | 30 | 151,816 |
| `B+Cs9` | `B+Cs9` | 單步正向細分（僅加 `e8[31]=1`） | 1 | 151,708 |
| `B+Cs10` | `B+Cs10` | 單步正向細分（僅加 `e9[31]=1`） | 1 | 151,708 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs10` | `B+C\Cs9` | 單步移除消融（僅移除 `Cs9`） | 31 | 151,818 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs9` | `B+C\Cs10` | 單步移除消融（僅移除 `Cs10`） | 31 | 151,818 |

#### 子批次 P2-b：`ablation-ac`（A 背景消融，4 變體 × 100 seeds = 400 runs）

| 變體名稱（標準 `followup.py` 語法） | 報告簡稱 | 角色 | 附加 C 條件數（單訊息） | 總子句數 |
|---|---|---|---:|---:|
| `A` | `A` | 空白 C 基線（套用凍結 W5 規則） | 0 | 150,554 |
| `A+Cs5` | `A+Cs5` | 正向對照（僅加 `Cs5`） | 14 | 150,608 |
| `A+C` | `A+C` | 完整 C 對照 | 32 | 150,668 |
| **`A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10`** | **`A+C\Cs5`** | **核心消融（移除 `Cs5` 54 條子句；套用凍結 W5 規則）** | 18 | 150,614 |

> **範圍邊界（定案 D3）**：`Cs5` 內部同時包含 `a4[31]=¬c4[31]`、`e4[31]=1`、`e3[9,18,29]=f3[9,18,29]` 與 9 條 W5 位元條件（`C13..C21`）。本輪暫不追加 `Cs5` 內部 W5 位元消融，故 `A+C\Cs5` 之結論嚴格界定為**「步驟 5 條件集合層級」**，不外推至單一子條件。

### 2.2 控制變量、Seeds 與事前最小可偵測效應（MDE）評估（定案 D3）

- **固定設定**：Kissat 4.0.4（與正式與 Round 1 相同二進位、無額外選項）、12 workers、300 秒 timeout、AMD Ryzen 5 3600、同批內 `schedule_seed=0`。
- **全新 Seeds `301–400`（100 個共用 seeds）**：避開已用來形成假說的 Formal（`101–200`）與 Round 1（`201–300`），以 `disjoint_from = range(101, 301)` 程式防呆防止重疊。重申：換用新 seeds 檢驗的是同一 18 步標準 IV CNF 實例在獨立隨機種子集上的行為，而非更換碰撞實例。
- **同批對照原則**：兩子批次均完整重跑各自基線、正向對照與完整對照，絕不跨批與 Round 1 `c-context` 相減耗時。
- **事前 MDE（最小可偵測效應）與檢定力預期**（依 Round 1 `c-context` $n=100$ 實測變異估算）：
  - `ablation-bc`：`B` 均值約 3.93 s、配對差 CI 半寬約 0.4–0.6 s（約 10–15%），具備高檢定力偵測 $\ge 20\%$ 以上之 PAR2 變化（MDE 約 15–20%），可清楚區分大幅加速／減速與 `0b` 區間。
  - `ablation-ac`（效率維度）：`A` 均值約 94 s、Round 1 `A→A+C` 配對 CI 半寬約 10.4 s（約 11%），已略大於 10% 實務門檻，故 `ablation-ac-eff` 在結構上幾乎不可能達 `0b`（實質 MDE 約 18–25%）。此事前評估再次確認 **P2-b 以路徑結構為主要確認焦點，效率維度預期較可能落於 `0c`（不確定），並如實報告之**。

### 2.3 預先指定比較 Family、四層分級與防過度推論解讀矩陣（定案 D6）

所有統計檢定皆呼叫共用模組 **`scripts/stats_v2.py`**，並完全遵循總計畫 §3.4 之主檢定（配對 studentized bootstrap-t）、敏感度檢定（sign-flip）、統一分類規則（`−`/`+`/`0a`/`0a*`/`0b`/`0c`＋`robust`/`divergent`；以**各比較自身 `before` 組**為分母採聯合配對相對 CI）與「**未達顯著 $\neq$ 無效應或等效**」規範。

#### 2.3.1 核心命題與預先指定比較 Family 對照表

| 子批次與 Family | 對應命題與層級 | 預先指定比較清單（$m$） | 統計方法、實務門檻與特殊註記 |
|---|---|---|---|
| **P2-a 主確認性 Family**<br>（`ablation-bc-primary`，**$m = 3$**） | **P2-1 核心必要性與淨負荷**（確認性） | `c1: B → B+C\Cs9+Cs10`<br>`c2: B+C\Cs9+Cs10 → B+C`<br>`c3: B+Cs9+Cs10 → B+C` | **主尺度**：PAR2；**主檢定**：配對 studentized bootstrap-t（$R=10^4$）＋ Holm（$m=3$）；**敏感度**：配對 sign-flip（$B=10^5$，各自 Holm $m=3$）＋ 精確 sign test ＋ RMST / Capped Time(300 s) 平行表；實務門檻相對 `before` $\ge 10\%$。 |
| **P2-a 重現檢核 Family**<br>（`ablation-bc-rep`，**$m = 2$**） | 確認 Round 1 基準效應於 seeds 301–400 重現 | `r1: B → B+C`<br>`r2: B → B+Cs9+Cs10` | 同上方法，Holm（$m=2$）。**重現閘門規則**：若 `r1` 或 `r2` 未呈現負向顯著重現，標記本批「基準未重現」，將下方 `(c1, c2)` 消融歸因一律降級為「不確定／描述性觀察」，不得宣稱必要性。 |
| **P2-a 結構檢核**<br>（`ablation-bc-path`，**$m = 1$**） | 檢驗 `B+C\Cs9+Cs10` 是否保留 `ΔW4, W5, W7` 路徑鎖定 | `B → B+C\Cs9+Cs10`：「300 s 內成功且 **`ΔW4, ΔW5, ΔW7` 三格同時為 0**」比例 | 全體 100 seeds 配對精確 McNemar（**併報成功子集條件比例與 Fisher 精確檢定**以分離速度與結構）；實務門檻 $\ge 10\text{ pp}$。 |
| **P2-a 次要單步拆解與交互 Family**<br>（`ablation-bc-sub`，**$m = 5$**） | **P2-1 單步細分與背景交互**（標記為**次要／探索性**，不稀釋主 $m=3$ family） | `B → B+Cs9`、`B → B+Cs10`、`B+C\Cs9 → B+C`、`B+C\Cs10 → B+C`、以及背景交互差中差 **`c2 − r2`**（`(B+C\Cs9+Cs10→B+C) − (B→B+Cs9+Cs10)`，檢驗其餘 30 條 C 是否改變 `Cs9+Cs10` 的邊際效應） | 同 P2-a 主檢定方法，獨立 Holm（$m=5$）＋ 95% 未校正 CI，報告中明確標註次要／探索性層級。 |
| **P2-b 主路徑結構 Family**<br>（`ablation-ac-path`，**$m = 3$**） | **P2-2 核心路徑必要性**（確認性主要焦點） | `a1: A → A+C\Cs5`<br>`a2: A+C\Cs5 → A+C`<br>`a3: A+Cs5 → A+C` | 全體 100 seeds 上兩個預先定義配對二元事件：(i)「300 s 內成功且完整 Table 1 符合」、(ii)「300 s 內成功且無 `Δe4` 斜線」，採配對精確 McNemar ＋ Holm（$m=3$）；**強制併報成功子集條件比例與 Fisher 精確檢定**以分離速度與結構（註明選擇偏誤）；實務門檻 $\ge 10\text{ pp}$。**事前天花板註記**：Round 1 中 `A+Cs5` 已達 100/100 完整符合，故 `a3` 結構上預期 $b+c \approx 0$（天花板導致不顯著，非檢定力缺失）。另報 `A→A+C` 與 `A→A+Cs5` 重現檢核（$m=2$），以及 `A` 與 `A+C\Cs5` 上凍結 W5 八位元規則之**描述性**重現計數。 |
| **P2-b 主求解效率 Family**<br>（`ablation-ac-eff`，**$m = 3$**） | **P2-2 效率維度**（與路徑維度分離判讀） | `a1: A → A+C\Cs5`<br>`a2: A+C\Cs5 → A+C`<br>`a3: A+Cs5 → A+C` | 同 P2-a 主檢定方法，PAR2 主尺度 Holm（$m=3$）＋ RMST / Capped Time(300 s) 平行表（預期受 `A` 變異影響較易落於 `0c`，如實報告）。 |

#### 2.3.2 完備 3×3 消融解讀矩陣與 `c3` 專屬解讀（修訂版，消除過度推論）

在 `ablation-bc-rep`（`r1`, `r2`）通過重現檢核的前提下，下表窮舉 `ablation-bc` 核心對比 `(c1, c2)` 的全部 9 種組合（`0` 統稱 `0a`/`0a*`/`0b`/`0c`，並於報表逐格呈現次狀態與 `robust`/`divergent` 標記；`ablation-ac-eff` `(a1, a2)` 同構適用）：

| c1 (`B → B+C\Cs9+Cs10`) | c2 (`B+C\Cs9+Cs10 → B+C`) | 嚴謹解讀（嚴格禁止從 `0` 推論無效或等效） |
|---|---|---|
| **`+`** | **`−`** | **強必要性且具摩擦**：其餘 30 條 C 單獨導致顯著且達門檻之減速，補回 `Cs9+Cs10` 後轉為顯著且達門檻之加速；若 `B+C\Cs9+Cs10` 仍使 `ΔW4, ΔW5, ΔW7` 三格同時歸零，則實證「路徑鎖定與求解加速分離」。 |
| **`0`** | **`−`** | **支持 `Cs9+Cs10` 為關鍵必要加速成分**：本批未偵測到其餘 30 條 C 單獨帶來達門檻之加速（須依 `c1` 之 `0a`/`0a*`/`0b`/`0c` 說明是否隱藏小幅效應），而補回 `Cs9+Cs10` 帶來顯著且達門檻之加速。 |
| **`−`** | **`−`** | **雙重疊加貢獻**：`Cs4..Cs8` 與 `Cs9+Cs10` 各自均呈現顯著且達門檻之加速，完整 `B+C` 的效能不可單獨歸因於 `Cs9+Cs10`。 |
| **`−`** | **`0`** | **`Cs4..Cs8` 已具實質加速，未偵測到補回 `Cs9+Cs10` 帶來達門檻之額外加速**：**不得宣稱 `Cs9+Cs10` 嚴格無效或完全可替代**。僅當 `c2` 屬 `0b`（95% 相對 CI 完整落於 $\pm 10\%$ 內）時述明「在 95% 區間內未見 `Cs9+Cs10` 帶來 $\ge 10\%$ 的邊際加速」；若屬 `0c` 則判為「對 `Cs9+Cs10` 之邊際貢獻不確定」。 |
| **`−`** | **`+`** | **反向交互（干擾）**：`Cs4..Cs8` 單獨呈實質加速，補回 `Cs9+Cs10` 反呈顯著減速，與原假說相反。 |
| **`0`** | **`0`** | **結果不確定／未偵測到達門檻之加速**：**不得宣稱兩配置等效或 C 無效**。須核對 `r1`、`r2` 重現狀態與各比較之 `0a`/`0a*`/`0b`/`0c` 及 `robust`/`divergent` 標記。 |
| **`0` 或 `+`** | **`+`** | **減速／反方向效應**：補回 `Cs9+Cs10` 導致顯著減速，推翻 `Cs9+Cs10` 在完整 `B+C` 中促成加速之假說。 |
| **`+`** | **`0`** | **其餘 C 造成顯著減速，且未偵測到補回 `Cs9+Cs10` 具顯著抵銷效應**：須核對 `c2` 次狀態與 `r1: B→B+C` 確認完整 `B+C` 之淨表現。 |

- **`c3`（`B+Cs9+Cs10 → B+C`）專屬解讀規則**：`c3` 衡量在已具備 `Cs9+Cs10` 的前提下，疊加其餘 30 條 C 條件之淨效率影響——
  - 若 **`c3 = +`**（如 Round 1 預期方向）：支持其餘 30 條 C 雖可鎖定 `ΔW4, W5, W7` 路徑，但在求解速度上構成顯著淨負擔（摩擦）；
  - 若 **`c3 = −`**：代表其餘 30 條 C 在 `Cs9+Cs10` 之上仍提供進一步加速；
  - 若 **`c3 = 0`**：依 `0a`/`0a*`/`0b`/`0c` 誠實報告未偵測到達門檻之淨負荷或額外加速（不宣稱零負荷）。
- **P2-b 路徑結構判讀防過度推論規範**（事件口徑與 10 pp 門檻嚴格對齊，並與成功子集條件比例並列呈現）：
  - 若 `a2`（`A+C\Cs5 → A+C`）於「300 s 內成功且無 `Δe4` 斜線」（及完整 Table 1 符合）達 $p_{\text{adj}} < 0.05$ 且比例差 $\ge 10\text{ pp}$（同時核對成功子集條件比例確認非純粹由逾時率差異造成），則支持「`Cs5` 為 `A+C` 壓制第 4 步進位斜線之必要條件集合」。
  - 若 `a2` 未達顯著，**不可**僅因 $p_{\text{adj}} \ge 0.05$ 就宣稱 `Cs5` 對路徑無影響；僅當 `A+C\Cs5` 本身在成功子集與全體指標上皆已達高符合率（例如 $\ge 90\%$ 且遠高於同批 `A` 基線）時，方可推論「`Cs5` 以外之步驟在無 `Cs5` 時仍能大幅壓制第 4 步進位（挑戰『唯有 `Cs5` 可消除斜線』之獨占性假說）」，同時對 `a2` 的小幅邊際差異維持不確定保留。

---

## 3. 實作步驟

> **前置相依**：Step 3（`scripts/summarize_followup.py` V2 報表模式）相依於共用統計模組 **S0（`scripts/stats_v2.py`）**；Step 1 與 Step 2 可與 S0 平行進行。

### Step 1：於 `scripts/followup.py` 建立獨立 `V2_PLANS` 登錄表（保護 Round 1 與凍結介面）
> **關鍵迴歸防範**：`scripts/prepare_followup_data.py:162` 遍歷 `PLANS` 並要求每個 plan 對應 `docs/experiments/followups/<plan>/manifest.json` 與 `seeds == DEFAULT_SEEDS`，而 `tests/test_dashboard_data.py:132-136` 斷言 Round 1 恰為 4 個 plan、7,100 runs、64 contrasts。因此**嚴禁**修改既有 `PLANS`，且須維持總計畫 §4.1 所列 P1 唯讀凍結介面簽名不變。

1. 保留 `PLANS` 原封不動，新增獨立字典 **`V2_PLANS`**（與 helper `ALL_PLANS = {**PLANS, **V2_PLANS}`）。
2. 定義 `FOLLOWUP_V2_SEEDS = tuple(range(301, 401))`、`PRIOR_SEEDS = tuple(range(101, 301))` 與 `BRIDGE_SEEDS = tuple(range(101, 201))`。
3. 在 `V2_PLANS` 註冊三個計畫：
   - `"ablation-bc"`（8 變體）：聲明 `variants`、`contrasts`、`primary_contrasts`（`c1, c2, c3`）、`replication_contrasts`（`r1, r2`）、`secondary_contrasts`（4 條單步＋`c2−r2` 交互）、`path_contrasts`、`disjoint_from=PRIOR_SEEDS`、`default_seeds=FOLLOWUP_V2_SEEDS`、`source="docs/followups/round2/FOLLOWUP_P2_ABLATION.md"`。
   - `"ablation-ac"`（4 變體）：聲明 `variants`、`contrasts`、`primary_contrasts`（`a1, a2, a3`）、`replication_contrasts`、`path_contrasts`、`rule_variants=("A", "A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10")`、`disjoint_from=PRIOR_SEEDS`、`default_seeds=FOLLOWUP_V2_SEEDS`、`source="docs/followups/round2/FOLLOWUP_P2_ABLATION.md"`。
   - `"kissat-bridge"`（2 變體 `B`, `B+Cs9+Cs10`，供 P1 執行 D2 橋接批）：`primary_contrasts=(("B", "B+Cs9+Cs10"),)`、`disjoint_from=()`、`default_seeds=BRIDGE_SEEDS`、`source="docs/followups/round2/FOLLOWUP_P1_CADICAL.md"`。

### Step 2：微調 `scripts/run_followup.py` 支援 `V2_PLANS`
1. CLI `--plan` 的 `choices` 改讀 `sorted(ALL_PLANS)`。
2. 種子預設改為：`seeds = list(args.seeds or plan.get("default_seeds", DEFAULT_SEEDS))`，並確保無論走 `--seeds` 或 `default_seeds` 皆執行 `disjoint_from` 重疊檢查；更新 `--seeds` help 文字。
3. `manifest["source"]` 改讀 `plan.get("source", "docs/followups/round1/FOLLOWUP_DESIGN.md")`，且僅當 plan 定義 V2 family 欄位時才寫入 manifest，確保 Round 1 舊 plan 的 manifest 鍵值與內容完全不變（不寫入 CaDiCaL 專屬欄位）。

### Step 3：於 `scripts/summarize_followup.py` 新增 V2 報表模式（唯讀匯入 `scripts/stats_v2.py`）
> **關鍵相容防範**：既有 `summarize_followup.report()` 寫死 `"post hoc, no multiple-comparison correction ... not evidence of significance"`，且 `prepare_followup_data.py` 會逐位元組比對 Round 1 四份 `report.md`。

1. 維持既有的 `bootstrap_ci()`、`deviation_counts()` 與 `report()` 輸出**逐位元組不變**。
2. 新增獨立報表函式 `report_v2()` 與 CLI 選項 `--mode v2`（記錄 `python_version`），**唯讀匯入 `scripts/stats_v2.py`** 全套函式，依四層結構分節輸出：
   - 重現檢核 family（附重現閘門通過／降級狀態）；
   - 主確認性 family（PAR2 主尺度＋RMST(300 s) 平行表；含 `p_adj_primary`、`p_adj_sensitivity`、精確 sign test、偏態／設限診斷、未校正 95% 絕對與聯合相對 CI，以及 `−`/`+`/`0a`/`0a*`/`0b`/`0c`＋`robust`/`divergent` 標記）；
   - 路徑結構 McNemar 檢定（全體 100 seeds 事件並列成功子集條件比例與 Fisher 精確檢定）與描述性 W5 規則；
   - 次要／探索性拆解（`ablation-bc-sub`，含 `c2 − r2` 背景交互）。

### Step 4：測試補強（`tests/test_followup.py`）
1. 驗證 `V2_PLANS` 全部變體通過 `validate_variants`，且 `PLANS` 鍵集合維持 Round 1 原樣（`make test` 與 `test_dashboard_data.py` 零迴歸）。
2. 驗證精確子句數：`B+Cs4+Cs5+Cs6+Cs7+Cs8` 為 `151,816`（比 `B+C` 少 4 條）、`B+Cs9` 與 `B+Cs10` 各為 `151,708`、`B+C\Cs9` 與 `B+C\Cs10` 各為 `151,818`、`A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10` 為 `150,614`（比 `A+C` 少 54 條）。
3. 驗證新變體全為 `111` 子集，兩組文獻碰撞對全滿足。
4. 驗證 `disjoint_from` 在「預設種子路徑」與「明確傳入 `--seeds 150` / `--seeds 250`」時皆正確拒絕重疊，同時驗證 `"kissat-bridge"` 允許 seeds `101–200`。
5. 測試 `report_v2()` 與 `scripts/stats_v2.py` 之端對端整合（含 `0a`/`0a*`/`0b`/`0c`、`robust`/`divergent`、重現閘門與 Round 1 既有 `report()` 逐位元組不變性回歸檢查）。

---

## 4. 驗證標準（獨立驗收關卡）

1. **既有測試零迴歸**：`make test`（含 `tests/test_stats_v2.py` 與 `tests/test_dashboard_data.py` 對 Round 1 四份報表的逐位元組核對）全數通過。
2. **新增單元測試全過**：`CNF_TRACE_DRIVER=build/cnf_trace_driver python3 -m unittest discover -s tests -p test_followup.py` 全綠。
3. **本機冒煙測試**：以 `--seeds 301 302 --timeout 60` 跑通 `ablation-bc` 與 `ablation-ac`，確認 CNF 雜湊、逐原子 C 驗證與 V2 報表輸出無誤。
4. **正式執行驗收**：`ablation-bc`（800 runs）與 `ablation-ac`（400 runs）共 1,200/1,200 筆完整覆蓋，0 `ERROR`、0 `UNSAT`，所有 `SAT` 皆通過獨立 C 逐原子驗證，報表可離線逐位元組重算。

---

## 5. 預期產出與算力估計

- 程式碼與測試：`scripts/followup.py`、`scripts/run_followup.py`、`scripts/summarize_followup.py`、`tests/test_followup.py`（共用統計模組見 S0 `scripts/stats_v2.py`）。
- 封存數據與報表：
  - `docs/experiments/followups-v2/ablation-bc/`（`manifest.json`、`runs.csv`、`report.md`）
  - `docs/experiments/followups-v2/ablation-ac/`（`manifest.json`、`runs.csv`、`report.md`）
- 算力估計（AMD Ryzen 5 3600，12 workers，300 s timeout）：
  - `ablation-bc`：8 變體 × 100 seeds = **800 runs**（單筆約 1.7–4.5 s），12 workers **約 4–5 分鐘**。
  - `ablation-ac`：4 變體 × 100 seeds = **400 runs**（單筆約 85–105 s），12 workers **約 50–65 分鐘**。

---

## 6. 風險評估與緩解措施

| 風險 | 可能性 | 影響 | 緩解措施 |
|---|---|---|---|
| **將新 plan 加入 `PLANS` 或改動凍結介面導致 `test_dashboard_data.py` 或 P1 失敗** | 已排除（設計防範） | 高 | 使用獨立登錄表 `V2_PLANS` 與獨立 `report_v2()`，遵守總計畫 §4.1 凍結介面清單並以 `make test` 驗證。 |
| **未達顯著時過度解讀為「約束無效或配置等效」** | 已排除（規範防範） | 高 | 報表強制透過 `stats_v2.classify_effect` 輸出 `0a`/`0a*`/`0b`/`0c` 與 `robust`/`divergent` 並對照修訂矩陣；明文禁止從不顯著推論等效。 |
| **`A` 背景變異大導致 `ablation-ac-eff` 結構上難達 `0b`（檢定力有限）** | 高 | 低（事前已預估 MDE） | 已於 §2.2 事前估計 MDE（約 18–25%），將路徑結構（McNemar＋成功子集條件比例＋W5 描述性重現）設為 P2-b 主焦點，效率維度若為 `0c` 則如實報告不確定性。 |
| **`ablation-bc` 基準重現（`r1`/`r2`）在 seeds 301–400 失效** | 低 | 高 | 預先設定重現閘門：若 `r1` 或 `r2` 未重現，強制將消融歸因降級為不確定／描述性觀察，避免在失效基線上錯誤推論。 |
| **長變體名稱在表格中冗長** | 中 | 低 | CSV 與檔名維持標準 `+` 語法以相容 `parse_variant`，報表與論文文內並附簡稱（`B+C\Cs9+Cs10`、`B+C\Cs9`、`B+C\Cs10`、`A+C\Cs5`）。 |
| **`Cs5` 內含多類條件，`A+C\Cs5` 僅能歸因至步驟 5 集合** | 中 | 低 | 依定案 D3 暫不追加 W5 位元細分；於結論精確界定為「步驟 5 集合層級必要性」，不過度宣稱單一子條件必要。 |
