# 補充研究總計畫（Follow-up Round 2）：跨求解器穩健性、關鍵約束消融與 Level-0 傳播機制

> **狀態**：已定案（使用者已確認 D1–D7 決議並完成兩輪獨立審查修訂，準備進入實作階段）。
> **定位**：本文件為第二輪補充研究（Follow-up Round 2）之**總計畫**，集中定義整體研究目標、共用統計基礎模組（S0）API 契約、三項專項（P1–P3）之間的關係、**共同實驗規範、統計方法假設與決策規則**、模組所有權、執行排程與最終結果整合方式。各專項之具體實驗設計、實作步驟、驗證關卡與風險評估見對應專項計畫，不在此重複。

---

## 1. 研究背景與整體目標

正式 $2^3$ 全因子實驗（`docs/experiments/formal/`，seeds 101–200，800 runs，Kissat 4.0.4）與第一輪探索性延伸實驗（Round 1，`docs/experiments/followups/`，seeds 201–300，7,100 runs，Kissat 4.0.4）已完成並封存。對照新穎性與投稿可行性審查匯總（`docs/novelty_investigation/00_FINAL_SYNTHESIS_REPORT.md`）與期末報告（`docs/report/FINAL_REPORT.md`），現有證據仍留有三項最容易受到審稿人質疑的缺口：

1. **單一求解器的外部效度缺口**：既有 7,900 次實驗全部綁定於 Kissat 4.0.4。依官方摘要頁（全文尚未核對），近作 Feng & Gao（2026，IACR ePrint `2026/1505`）在閘層級（`Ch`/`Maj`）conditional-affine 冗餘子句上觀察到 CaDiCaL 與 Kissat 的結果分歧；雖然該文與本研究之「跨步訊息排程蘊含單位子句」屬不同子句類型、並非重現或反駁關係，但仍凸顯跨 CDCL 求解器檢驗核心 $2^3$ 交互作用、Solver × 約束交互作用與 `B+Cs9+Cs10` 效應之必要性。
2. **充分性與必要性的歸因缺口**：Round 1 的 `c-context` 僅測試單步加入（充分性），尚未檢驗移除式消融（必要性）——包含從完整 `B+C` 移除 `Cs9`、`Cs10` 後加速是否回退，以及從完整 `A+C` 移除 `Cs5` 後 `Δe4` 斜線偏離是否重現。
3. **傳播捷徑工作假說的機制缺口**：命題 2 已從代數證明 `B` 與訊息排程邏輯蘊含 `e8[31]=1` 與 `e9[31]=1`，但目前「Kissat 在預設根層級推理下未能自行推導、顯式補入四條單位子句提供傳播捷徑」仍停留在缺乏求解器直接證據的工作假說。

本總計畫在實作上先建立**共用統計基礎模組（S0）**，再將三項研究缺口拆分為三個可**獨立實作、獨立驗收、獨立 commit** 的專項計畫：

| 工作項 | 文件路徑 | 核心問題與職責 | 定案實驗規模 |
|---|---|---|---|
| **S0（前置共用）** | 本文件 §3.4 & §4.1 | 集中實作 `scripts/stats_v2.py`、`tests/test_stats_v2.py` 與 `Makefile` 整合，統一 P1／P2 統計方法並確保 Round 1 零迴歸 | 純函式庫與單元測試（無實驗 runs） |
| **P1** | [`docs/followups/round2/FOLLOWUP_P1_CADICAL.md`](FOLLOWUP_P1_CADICAL.md) | 既有 $2^3$ 結論與 `B+Cs9+Cs10` 效應在 CaDiCaL 上是否穩健？Solver × A/B/C 交互作用為何？ | Pilot 45 runs + Formal **900 runs**（9 組 × 100 seeds）+ **Kissat Bridge 200 runs**（定案 D2） |
| **P2** | [`docs/followups/round2/FOLLOWUP_P2_ABLATION.md`](FOLLOWUP_P2_ABLATION.md) | `Cs9`/`Cs10` 對 `B+C` 加速、`Cs5` 對 `A+C` 路徑收斂之必要性與個別貢獻為何？ | 兩小批共 **1,200 runs**（`ablation-bc` 800 + `ablation-ac` 400，seeds 301–400，定案 D3） |
| **P3** | [`docs/followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md`](FOLLOWUP_P3_LEVEL0_PROPAGATION.md) | 僅給 `B` 時，純 BCP、預設預處理與搜尋期能否在 decision level 0 推導 `e8[31]=1, e9[31]=1`？ | 靜態 BCP + 預處理掃描 + 20 seeds 搜尋期追蹤（約數分鐘；選配 D7 CaDiCaL `fixed()`） |

---

## 2. 各工作項之間的關係與證據互補

```mermaid
flowchart TD
  F["既有基礎<br/>Formal (800 runs, Kissat 4.0.4)<br/>Round 1 Followups (7,100 runs, Kissat 4.0.4)<br/>Proposition 1 & 2 代數證明"]

  S0["S0：共用統計模組<br/>scripts/stats_v2.py + tests/test_stats_v2.py<br/>（集中實作，獨立測試與 commit）"]

  F --> S0
  S0 --> P1["P1：CaDiCaL 跨求解器完整實驗<br/>(Formal 900 runs + Kissat Bridge 200 runs)<br/>→ 檢驗外部效度與 Solver × A/B/C 交互作用"]
  S0 --> P2["P2：B+C 與 A+C 消融實驗<br/>(ablation-bc 800 + ablation-ac 400)<br/>→ 補齊必要性歸因與新種子檢驗"]
  F --> P3["P3：Level-0 傳播檢查<br/>(Pure BCP / Preprocess / Search)<br/>→ 檢驗傳播捷徑工作假說（可與 S0 立即平行開發）"]

  P2 -. "在 V2_PLANS 註冊 kissat-bridge<br/>供 P1 以 run_followup.py 執行" .-> P1
  P1 -. "選配延伸（D7）：共用 libcadical<br/>提供 C++ fixed() 交叉查核" .-> P3
  P2 -. "B+C\\Cs9+Cs10 納為 P3 受測變體之一" .-> P3

  P1 --> M["最終整合<br/>arXiv / IACR ePrint 論文修訂<br/>期末報告附錄與 STATUS 更新"]
  P2 --> M
  P3 --> M
```

- **S0 解除 P1 與 P2 的統計重複與衝突**：P1 與 P2 皆唯讀匯入 `scripts/stats_v2.py`，確保兩專項統計口徑與數值完全一致。
- **P2 與 P1 的唯一輕量銜接**：`scripts/followup.py` 由 P2 獨占維護，P2 於 `V2_PLANS` 一併註冊 `"kissat-bridge"`（seeds `101–200`、無不相交限制），讓 P1 直接以 `run_followup.py --plan kissat-bridge` 執行橋接批而不須多人共改 `followup.py`。
- **P3 與 S0／P1／P2 完全解耦**：P3 以純 Python BCP 與獨立唯讀 Kissat Probe（定案 D4）為主體，可與 S0 同時啟動開發與驗收；CaDiCaL `fixed()` 列為選配延伸（定案 D7），不阻塞 P3 主線。

---

## 3. 共同實驗規範（單一事實來源）

以下規範對 S0 與 P1–P3 一律適用；各專項計畫不重複重述，僅記載專項特例與擴充。

### 3.1 固定密碼模型與共用 CNF 契約

1. **碰撞模型不變**：18 步（steps 0–17，zero-based，LSB-0）SHA-256 壓縮函數，兩個相異 512-bit 原始區塊（無 padding），共用標準 IV，末態 256-bit 工作狀態相等；差分採 bitwise XOR。
2. **共用編碼與變數映射**：不修改 `encoder/` 的閘模板、二輸入 ripple-carry 模加、變數配置與子句順序。所有變體沿用既有 `mapping.json`（SHA-256 `860f52d67bae69b890df8859cd276bb9ed7d4df5e85ae179feacf81b48521e29`）、**23,033 個變數**與 **149,402 條基礎子句**（`base_body_sha256` 為 `9c16535f513583622b6f89c11c8ac01dbf9cf2a62ace78fb5b31ff44f51edeb2`）。
3. **已知可行性不變**：所有受測變體皆為配置 `111` 之子句集合子集。Sanadhya & Sarkar（2008）Tables 3、4 兩組碰撞均滿足 `111`，故每一變體皆有已知解。任何變體若回傳 `UNSAT`，視為異常事件，須立即中止解讀並排查編碼、工具或求解器呼叫設定。
4. **單一實例範圍重申**：換用不同 solver seeds 只改變求解器隨機選擇，不代表更換碰撞實例；所有結果皆僅適用於本 18 步標準 IV 路徑與現行 ripple-carry 編碼。

### 3.2 獨立驗證與完整性檢查

1. **SAT 本身不構成證據**：每筆 `SAT` 必經 `decode_witness` 依 `mapping.json` 還原兩份 512-bit 訊息區塊，交由獨立 C 參考實作（`build/cnf_trace_driver`）驗證 $M_1 \neq M_2$、18 步 working state 與 compression output 相等，以及該變體啟用之**每一原子**（逐字 Table 1 差分、逐條 Table 2 條件）。
2. **零容忍錯誤處理**：解碼失敗、C 驗證未通過或原子違反一律記為 `ERROR` 並保留 `stdout.log`、`stderr.log` 與 `result.json`；任何含未解決 `ERROR` 或異常 `UNSAT` 的批次禁止產生正式摘要報表。
3. **逐位元組 CNF 驗證**：每批啟動與續跑前，皆須以 `verify_variant_batch` 核對 `mapping.json` 與所有變體 CNF 是否與 `encoder/` 產出逐位元組一致。

### 3.3 執行、排程、續跑與隔離紀律

1. **優先複用且保護既有測試**：沿用既有 `encoder/`、`scripts/followup.py`、`scripts/run_experiment.py`、`scripts/run_followup.py` 之驗證與編排原語，**不得破壞既有 Round 1 登錄表（`PLANS`）、Round 1 報表逐位元組重算與 `make test`（含 `tests/test_dashboard_data.py`）**。
2. **完整環境封存（`manifest.json`）**：
   - **共同欄位**：`phase`、`plan`（或 P1 變體清單）、變體與原子清單、預先指定對比、`seeds`、`timeout_seconds`、`workers`、`environment`（`cpu`、`os`、`memory_limit_bytes`、`memory_limit_enforced`）、`solver_version`、`solver_sha256`、`solver_options`、`c_driver_sha256`、`git_revision`、`schedule_seed`、`planned_jobs`、`mapping_sha256`、`base_body_sha256`、`cnf_sha256`、`nvars`、`nclauses`。
   - **CaDiCaL 執行器專屬欄位（P1）**：`solver_name="cadical"`、`solver_commit`、`solver_compiler`、`solver_build_flags`、`rss_source="cadical_stdout_mb"`、`python_version`（P2 V2 報表亦記錄 `python_version` 以支撐離線逐位元組重算；Kissat `run_followup.py` 路徑不增寫 CaDiCaL 專屬欄位以保 Round 1 結構相容）。
3. **逾時與統計收集**：wall-clock 以單筆 solver 執行時間計（不含 CNF 生成、解碼與 C 驗證）。到期送出 `SIGTERM` 允許求解器輸出統計後退出，逾 2 秒未結束才送 `SIGKILL`。逾時後結束的 `SAT` 另計為 `Late SAT`，不計入時限內成功。
4. **鎖定配置與嚴格批次隔離**：
   - 任何正式實驗開始前須鎖定全部求解器選項與控制變量，**嚴禁依據正式實驗結果事後調整配置**。
   - Round 2 所有數據與正式批次（seeds 101–200）及 Round 1 批次（seeds 201–300）**分開存放與報告**，不得合併統計。
   - 任何配對耗時比較（`before → after`）**僅在同一批次內進行**，不得跨批相減求解秒數，亦**嚴禁跨求解器按相同 seed 編號配對相減**。
   - 若多機分片（`--shard-seeds`），合併前須確認所有環境、並行度、版本與雜湊欄位一致。

### 3.4 評估指標、統計方法假設、決策規則與 S0 API 契約（定案 D6）

#### 3.4.1 指標定義與右設限等價性
1. **並列主要指標**：
   - **驗證成功率**：時限內（預設 $\tau = T = 300\text{ s}$）回傳 `SAT` 且通過獨立 C 驗證的比例。
   - **PAR2**：時限內成功記實際 solver wall-clock 秒數，其餘（`TIMEOUT`、`Late SAT`、`UNKNOWN`、`UNSAT`）記 $2\tau = 600\text{ s}$，再取平均。
2. **無罰分右設限輔助指標（RMST / Capped Time = PAR1）**：
   - 本研究僅在固定行政截斷點 $\tau = 300\text{ s}$ 發生右設限（$\tau$ 之前無失訪）。在此條件下，Kaplan–Meier 受限平均存活時間 **$\text{RMST}(\tau) = \int_0^\tau \hat{S}(t)\,dt$ 在代數上恆等於單筆截斷時間均值（PAR1）**：$\text{mean}(c_i)$，其中成功筆 $c_i = \min(t_i, \tau)$、失敗／逾時／Late SAT 筆 $c_i = \tau$。
   - 因此每筆 run 皆具備明確可配對之 $c_i$，RMST 差值可直接沿用完全相同的均值差檢定與 bootstrap 框架（並由 `stats_v2` 單元測試驗證 `kaplan_meier_rmst == mean(capped_time)` 誤差 $< 10^{-12}$）。
   - **尺度預先指定規則**：各專項之主要確認性 Holm 校正統一預先指定於 **PAR2 尺度**（延續本專案主指標口徑），同時在獨立敏感度表格中完整併報 **RMST / Capped Time（$\tau = 300\text{ s}$）尺度**（各自於同 family 執行獨立 Holm 校正），避免將兩尺度混為 $2m$ 或事後挑揀尺度。
3. **輔助描述指標**：成功時間分布（min / median / max）、狀態計數、`conflicts` / `decisions` / `propagations` 中位數（**純描述指標，不列入確認性假設檢定**；標明有效樣本數 $n$，缺失維持缺失不補零，並註明逾時截尾）、`max_rss_bytes` 峰值（僅作資源監測，不作跨求解器統計推論）、Table 1 完整符合率與逐格偏離分布、Group C 32 條逐條符合率。

#### 3.4.2 各統計方法之使用目的、適用假設、限制與替代方案

為確保**主檢定與目標估計量（均值差）完全對位**，本輪統一以 **studentized bootstrap-t（同批配對）** 與 **studentized permutation（跨求解器獨立兩樣本）** 作為均值差之主檢定，將 **sign-flip** 定位為交換性／對稱假設下之敏感度檢定，**精確 sign test** 定位為中位／符號機率之非參數補充描述：

| 方法（`scripts/stats_v2.py` 函式） | 角色與目標估計量 | 核心適用假設 | 關鍵限制與失效情境 | 配套診斷與退化處理 |
|---|---|---|---|---|
| **配對 studentized bootstrap-t**<br>（`paired_studentized_bootstrap_pvalue`，$R=10{,}000$，衍生子種子） | **同批內主檢定**：檢定配對均值差 $H_0: E[d_s] = 0$（與 CI、10% 門檻完全對位） | 跨 seed 獨立、有限變異數；**不要求** $d_s$ 對稱於 0（於 $n=100$ 下對偏態與異質變異具漸近二階精確性） | 極端重尾或單一離群值仍可能降低有限樣本近似精度；若某重抽樣樣本變異數為 0 須跳過或保護 | 併報 $d_s$ 偏態與設限率診斷（`difference_diagnostics`）；若原始樣本零變異數（如全為 0 或全 600 s 平手），確定性回傳 `pvalue=1.0, degenerate=True`。 |
| **配對 sign-flip 隨機化檢定**<br>（`paired_sign_flip_pvalue`，$B=100{,}000$，+1 平滑） | **同批內敏感度檢定**：檢定區塊內交換性／差值對稱虛無假設 $H_0: d_s \stackrel{d}{=} -d_s$ | 同區塊內成對觀測具交換性（$d_s$ 分布對稱於 0） | **共用相同 seed 編號不自動保證交換性或對稱性**：不同 CNF 使 CDCL PRNG 消耗立即分歧；若兩組均值相等但變異數、偏態或設限率不同，$d_s$ 不對稱可能導致 sign-flip 膨脹第一型錯誤（S0 單元測試以模擬驗證此現象） | 與主檢定各自於同 family 執行 Holm 校正，依 §3.4.3 合併規則標記 `robust` 或 `divergent`（證據分歧）。 |
| **配對精確符號檢定**<br>（`paired_sign_test_pvalue`） | **非參數位置補充**：檢定 $H_0: P(d_s > 0) = P(d_s < 0)$（對中位數與極端值穩健） | 僅需跨 seed 獨立，**無對稱假設** | 目標估計量為符號機率而非均值差；與均值差檢定分歧反映偏態／重尾，**不應**視為均值檢定失敗 | 僅作補充描述（亦用於雙端未設限子集），不觸發主檢定降級。 |
| **獨立兩樣本 studentized permutation 與獨立重抽樣**<br>（`studentized_permutation_pvalue`、`independent_two_sample_diff_ci`、`independent_ratio_diff_ci`） | **跨求解器主檢定與區間**（P1 Family P1-D）：檢定 $\theta_k^{(\text{CaDiCaL})} - \theta_k^{(\text{Kissat})} = 0$（以 Welch $t$ 統計量置換，$B=100{,}000$，+1 平滑） | 兩求解器為**各自獨立的樣本**（$n_1=n_2=100$），有限變異數；**不要求**兩求解器等變異數 | **嚴禁跨求解器按相同 seed 編號配對相減**；在 PAR2 加法尺度下，若觸及完全設限組（如 `001`）受 $2T$ 罰分影響，且可能混淆兩求解器整體速度倍數 | 同時提供 (a) 尺度無關之**相對比值敏感度**（各自除以自身參考基線之聯合獨立重抽樣）與 (b) **RMST / Capped Time（300 s）敏感度**。 |
| **Holm–Bonferroni 逐步校正**<br>（`holm_adjust`，$\alpha=0.05$） | 控制各預先指定 family 內之 FWER $\le 0.05$ | family 清單須於正式實驗前鎖定；不需檢定獨立性 | 僅控制單一 family 內 FWER，不跨獨立 family 控制全域錯誤率 | 每個 family 明文列明成員與 $m$ 值；主檢定與敏感度檢定各自獨立校正。 |
| **百分位 Bootstrap CI**<br>（`paired_bootstrap_ci` 與 `paired_relative_ci`，$R=10{,}000$；Round 1 相容測試可傳 `resamples=5000`） | 提供**未校正之 95% 效應大小區間**（絕對差與相對 `before` 百分比差） | 抽樣分布近似；聯合重抽樣 `(before_s, after_s)` 同時涵蓋分母 `before` 不確定性 | 屬未校正 95% 區間，**不得稱為「Holm 校正後 CI」**；與 Holm $p_{\text{adj}}$ 不完全一一對應 | 與 `p_adj_primary`、`p_adj_sensitivity` 並列呈現。 |
| **配對精確 McNemar 檢定**<br>（`mcnemar_exact_pvalue`） | 同批內二元路徑結構指標（如完整 Table 1 符合、無 `Δe4` 斜線、同時無 `ΔW4/5/7` 偏離） | 全體 100 seeds 上定義統一配對事件（「300 s 內成功且符合結構」）避免倖存者偏誤 | 僅用不一致對 $(b, c)$，天花板效應或低變異時 $b+c \approx 0$；將成功率與路徑結合成單一事件 | **強制併報**成功子集之條件比例與 Fisher 精確檢定（`fisher_exact_pvalue`），明確分離「求解速度」與「碰撞路徑結構」並註明選擇偏誤。 |

#### 3.4.3 統一決策規則、推論禁令與四層分析區分（定案 D6.2 & D6.5）

1. **未達統計顯著 $\neq$ 無效應或等效（嚴格禁止過度推論）**：
   - $p_{\text{adj}} \ge 0.05$ 僅表示當前設計與樣本數（$n=100$）下未能拒絕虛無假設，**嚴禁宣稱某約束不具必要性、無效或兩配置等效**。
2. **統一效應分類規則（由 `stats_v2.classify_effect` 集中計算，P1／P2 共用）**：
   - 基線定義：每一比較之相對變化 $\hat{\Delta}_{\text{rel}} = (\bar{y}_{\text{after}} - \bar{y}_{\text{before}}) / \bar{y}_{\text{before}}$ 一律以**該比較自身之 `before` 組**為分母，並以聯合配對重抽樣計算 95% 區間 $[L_{\text{rel}}, U_{\text{rel}}]$（預先指定實務門檻 $\delta = 10\%$）。
   - **主分類（`label`）**：
     - **`−`（顯著且達實務門檻之加速／降低）**：`p_adj_primary < 0.05` 且 $\hat{\Delta}_{\text{rel}} \le -10\%$；
     - **`+`（顯著且達實務門檻之減速／升高）**：`p_adj_primary < 0.05` 且 $\hat{\Delta}_{\text{rel}} \ge +10\%$；
     - **`0a`（統計顯著且實務幅度微小）**：`p_adj_primary < 0.05` 且 $|\hat{\Delta}_{\text{rel}}| < 10\%$ **且** $\max(|L_{\text{rel}}|, |U_{\text{rel}}|) < 10\%$；
     - **`0a*`（統計顯著但實務幅度未定）**：`p_adj_primary < 0.05` 且 $|\hat{\Delta}_{\text{rel}}| < 10\%$ 但 95% 相對 CI 跨越 $\pm 10\%$；
     - **`0b`（未達顯著，且 95% 相對 CI 完整落於 $\pm 10\%$ 內）**：本批在 95% 區間內不支持存在達 10% 實務門檻之效應（仍不等同精確零效應）；
     - **`0c`（未達顯著，且 95% 相對 CI 跨越 $\pm 10\%$）**：結果不確定／檢定力不足，無法排除實質效應。
   - **穩健性標記（`robustness`）**：
     - 若 `p_adj_primary < 0.05` 且 `p_adj_sensitivity < 0.05` 且方向一致 → `robust`（穩健）；
     - 若僅單側 `< 0.05`（主檢定與 sign-flip 檢定結論不同）→ `divergent`（**證據分歧**，報表強制標註並檢視偏態／設限診斷）；
     - 若兩者皆 $\ge 0.05$ → `consistent_null`（雙檢定皆未達顯著）；若任一檢定退化則標 `degenerate`。
3. **所有報表與論文段落嚴格區分四個分析層級**（對應期末報告 §1.4 五級證據用語）：
   - **統計顯著性（Statistical significance）**：僅由預先指定主要 family 之 Holm `p_adj_primary` 與 `robustness` 標記決定。
   - **實務效應大小（Practical effect size）**：點估計、相對 `before` 百分比差、未校正 95% CI 與 `−`/`+`/`0a`/`0a*`/`0b`/`0c` 分類。
   - **描述性觀察（Descriptive observations）**：原始分布（min/median/max）、衝突數中位數、偏離熱圖、存活曲線、凍結 W5 八位元規則重現計數。
   - **探索性分析（Exploratory analyses）**：未列入主確認性 family 之次要拆解、事後檢定（包含對已觀測 Kissat Formal 數據所作之回顧檢定）與事後分層，一律標記 `exploratory` 或 `post hoc`。

#### 3.4.4 共用統計模組 S0（`scripts/stats_v2.py`）API 契約

所有函式僅使用 Python 標準函式庫；為消除跨比較之 Monte Carlo 相關性，凡接受 `label: str` 之重抽樣／置換函式皆以 `derive_seed(base_seed, label)`（`SHA-256(f"{base_seed}:{label}")` 前 8 位元組）派生獨立子種子；浮點極端值比較一律套用 `FLOAT_TOL = 1e-12`（`|stat*| >= |stat_obs| - 1e-12`）：

| 函式名稱與簽名 | 回傳契約（Dict / Dataclass） | 備註 |
|---|---|---|
| `derive_seed(base_seed: int, label: str) -> int` | 64-bit 確定性整數種子 | 固定預設 `DEFAULT_SEED = 256` |
| `capped_times(rows, timeout: float) -> list[float]` | 每筆 `min(seconds, timeout)`（非成功一律為 `timeout`） | 對應 PAR1 / 固定截斷 RMST 單筆值 |
| `kaplan_meier_rmst(times, events, tau: float) -> dict` | `{"rmst": float, "survival_curve": list[tuple[float, float]], "censored_rate": float}` | 單元測試強制驗證固定截斷下 `rmst == mean(capped_times)` |
| `difference_diagnostics(diffs, *, censored_before=None, censored_after=None) -> dict` | `{"n": int, "mean": float, "sd": float, "skewness": float\|None, "zeros": int, "censored_rate_before": float\|None, "censored_rate_after": float\|None, "asymmetry_flag": bool}` | 診斷偏態與設限，支撐方法假設檢核 |
| `paired_bootstrap_ci(diffs, *, seed=256, resamples=10000, label=None) -> tuple[float, float]` | `(lo, hi)` 95% inclusive quantile 區間 | `label=None, resamples=5000` 時與 `summarize_followup.bootstrap_ci` 逐位元相等 |
| `paired_relative_ci(before, after, *, seed=256, resamples=10000, label="") -> dict` | `{"rel_delta": float\|None, "ci95": tuple\|None, "degenerate": bool}` | 聯合重抽樣 `(before_s, after_s)`，含分母不確定性 |
| `paired_studentized_bootstrap_pvalue(diffs, *, seed=256, resamples=10000, label="") -> dict` | `{"mean": float, "t_obs": float\|None, "pvalue": float, "degenerate": bool, "effective_resamples": int}` | 同批內均值差**主檢定**；零變異回傳 `pvalue=1.0, degenerate=True` |
| `paired_sign_flip_pvalue(diffs, *, seed=256, permutations=100000, label="") -> dict` | `{"mean": float, "pvalue": float, "degenerate": bool}` | 同批內交換性**敏感度檢定**（+1 平滑、`FLOAT_TOL`） |
| `paired_sign_test_pvalue(diffs) -> dict` | `{"n_pos": int, "n_neg": int, "n_tie": int, "pvalue": float, "degenerate": bool}` | 精確雙尾二項檢定（非參數補充） |
| `mcnemar_exact_pvalue(b: int, c: int) -> dict` | `{"b": int, "c": int, "pvalue": float, "degenerate": bool}` | 精確雙尾二項檢定；`b+c==0` 回 `pvalue=1.0, degenerate=True` |
| `fisher_exact_pvalue(a: int, b: int, c: int, d: int) -> float` | 雙尾超幾何精確 p 值 | 用於成功子集條件路徑比較輔助 |
| `factorial_seed_contrasts(runs_by_seed, configs, timeout: float, *, metric="par2") -> dict[str, list[float]]` | 9 鍵對應每 seed 線性對比向量 $Z_s^{(k)}$（7 項 $2^3$ 因子效應＋2 項 M2 反轉差中差） | 嚴格對齊 `summarize_experiment.factorial_effects` 權重與除數（4 / 2 / 1）；支援 `metric="par2"` 與 `"capped"` |
| `independent_two_sample_diff_ci(sample_a, sample_b, *, seed=256, resamples=10000, label="") -> dict` | `{"diff": float, "ci95": tuple[float, float], "degenerate": bool}` | 跨求解器獨立重抽樣（嚴禁按 seed 配對） |
| `independent_ratio_diff_ci(num_a, den_a, num_b, den_b, *, seed=256, resamples=10000, label="") -> dict` | `{"ratio_a": float\|None, "ratio_b": float\|None, "diff": float\|None, "ci95": tuple\|None, "degenerate": bool}` | 跨求解器尺度無關相對效應差（聯合求解器內重抽樣） |
| `studentized_permutation_pvalue(sample_a, sample_b, *, seed=256, permutations=100000, label="") -> dict` | `{"diff": float, "t_obs": float\|None, "pvalue": float, "degenerate": bool}` | 跨求解器 Welch $t$ 雙樣本置換檢定（+1 平滑、`FLOAT_TOL`） |
| `holm_adjust(pvalues: list[float]) -> list[float]` | 依原順序回傳 Holm–Bonferroni 調整後 p 值（上限 1.0） | 支援任意長度 $m \ge 1$ |
| `classify_effect(*, delta, rel_delta, rel_ci95, p_adj_primary, p_adj_sensitivity, degenerate=False, alpha=0.05, rel_threshold=0.10) -> dict` | `{"label": str, "robustness": str}` | 統一產出 `−`/`+`/`0a`/`0a*`/`0b`/`0c` 與 `robust`/`divergent`/`consistent_null`/`degenerate` |

---

## 4. 模組所有權、凍結介面與執行排程

### 4.1 開發實作階段：S0 先行與嚴格檔案所有權隔離

| 工作項 | 獨占擁有之新增／修改檔案 | 相依關係 | Round 1 相容性與凍結介面保證 | 獨立 commit 邊界 |
|---|---|---|---|---|
| **S0（前置共用）** | `scripts/stats_v2.py`、`tests/test_stats_v2.py`、`Makefile`（將 `test_stats_v2.py` 納入 `test-experiment-analysis`） | 零專案內部相依（僅 Python 標準函式庫） | 不修改任何 Round 1 檔案；`make test` 自動覆蓋 `test_stats_v2.py` 且全綠 | 獨立基礎 commit（須於 P1／P2 報表實作前合入） |
| **P1** | `scripts/run_cadical_experiment.py`、`scripts/summarize_cadical.py`、`tests/test_cadical_experiment.py`、`tests/test_cnf_cadical.py`、`Makefile`（僅新增 `test-cnf-cadical` target 與對應 `.PHONY`/`help` 行） | 唯讀匯入 `scripts/stats_v2.py`、`encoder/` 與下列凍結介面；Kissat Bridge 執行相依於 P2 於 `V2_PLANS` 註冊之 `"kissat-bridge"` | 不修改任何既有腳本 | 獨立實作 commit ＋ 獨立封存 commit |
| **P2** | `scripts/followup.py`（新增 `V2_PLANS`，含 `ablation-bc`、`ablation-ac` 與供 P1 使用之 `kissat-bridge`）、`scripts/run_followup.py`（支援 `V2_PLANS`、`default_seeds`、`source`）、`scripts/summarize_followup.py`（僅新增 `report_v2()` 並唯讀匯入 `scripts/stats_v2.py`）、`tests/test_followup.py` | 唯讀匯入 `scripts/stats_v2.py`；不依賴 P1、P3 | **保留 Round 1 `PLANS`、`bootstrap_ci()` 與預設 `report()` 逐位元組不變**，`tests/test_dashboard_data.py` 全綠；**凍結所有 P1 匯入之函式簽名**（見下方清單） | 獨立實作 commit ＋ 獨立封存 commit |
| **P3** | `scripts/check_level0.py`、`scripts/patches/kissat-4.0.4-level0-probe.patch`（建置於獨立目錄 `build/kissat-4.0.4-probe/`）、`tests/test_level0.py`、`Makefile`（僅新增 `build-kissat-probe`、`test-level0` target 與對應 `.PHONY`/`help` 行）；選配 D7 另含 CaDiCaL C++ wrapper | 唯讀匯入 `encoder/`、`scripts/followup.py`；**不依賴 S0、P1、P2，可與 S0 立即平行開發** | 嚴禁修改 `build/kissat-4.0.4/` 原始碼與既有二進位 | 獨立實作 commit ＋ 獨立封存 commit |

> **P2 凍結介面清單（P1 唯讀匯入，P2 嚴禁變更其簽名或語意）**：
> - `scripts/followup.py`：`validate_variants`、`write_variant_batch`、`verify_variant_batch`、`cnf_filename`、`ordered_atoms`、`parse_variant`、`table1`、`format_deviations`、`w5_table`、`format_w5_table`、`parse_deviations`。
> - `scripts/run_followup.py`：`verify_variant_pair`。
> - `scripts/summarize_followup.py`：`bootstrap_ci`、`deviation_counts`。
>
> **S0 必備單元測試項目（`tests/test_stats_v2.py`）**：
> 1. 與 `summarize_followup.bootstrap_ci` 在 Round 1 真實差值上逐位元相等核對；
> 2. 小 $n$ 精確枚舉對比 Monte Carlo 收斂性（`paired_sign_flip_pvalue`、`studentized_permutation_pvalue`）；
> 3. 非對稱差值模擬驗證：確認均值為 0 但嚴重偏態時 sign-flip 第一型錯誤膨脹、而 `paired_studentized_bootstrap_pvalue` 維持合理校準（直接支撐 D6.1 設計選擇）；
> 4. 固定行政截斷下 `kaplan_meier_rmst == mean(capped_times)` 精確等價核對（誤差 $<10^{-12}$）；
> 5. 退化資料（全 0、全 600 s 平手、$b+c=0$）安全回傳 `pvalue=1.0, degenerate=True`；
> 6. `factorial_seed_contrasts` 均值與 `summarize_experiment.factorial_effects` 在 Formal 數據上完全一致；
> 7. 跨求解器函式對打亂單側 seed 順序之完全不變性驗證。
>
> **平行開發紀律**：`S0` 與 `P3` 可立即平行啟動；`S0` 通過 `make test` 後 `P1` 與 `P2` 平行實作（僅 `Makefile` 的 `.PHONY`/`help` 行合併時各自獨立附加）。任何共用統計擴充一律透過 `scripts/stats_v2.py` 與單元測試演進，禁止複製貼上。

### 4.2 算力執行階段：單機必須循序互斥

為避免多批次同時競爭同一台主機（AMD Ryzen 5 3600，12 workers）的 CPU 快取與記憶體頻寬，**所有計時批次與 P3 Stage 3 追蹤均須互斥執行**（建議順序）：

| 順序 | 階段 | Runs | 預估牆鐘時間（12 workers） | Go / No-Go 閘門 |
|---:|---|---:|---|---|
| 1 | **P3**：人工合成對照驗證 + 9 組變體 Pure BCP / Preprocess 掃描 + 20 seeds 搜尋期追蹤 | 靜態 + 80 runs（4 變體 × 20 seeds） | **約 5–10 分鐘** | 人工合成 gadget（含 Kissat 計數器資格斷言）全過、原版零改動、同機零行為漂移通過（Probe 僅作機制分析不計入正式效能） |
| 2 | **P2**：`ablation-bc`（800）+ `ablation-ac`（400），seeds `301–400` | **1,200 runs** | **約 1–1.5 小時**（`ablation-bc` ~5 分鐘、`ablation-ac` ~55–65 分鐘） | 固定輸入全 SAT、0 ERROR、0 UNSAT、`make test` 全綠 |
| 3 | **P1 閘門 + Pilot**：CaDiCaL 固定輸入（18 SAT + 2 UNSAT）+ 預設配置 Pilot（9 組 × 5 seeds，60 s）＋ 固定衝突預算診斷 | 45 runs + 固定衝突診斷 | **約 5–10 分鐘** | 驗證 witness、`SIGTERM` 統計與 RSS 解析；觀測預設 `--seed` 變異（**依 D5：若變異不足須停下提出分析與建議並待使用者確認，不得自行調參進入 Formal**） |
| 4 | **P1 Formal + Kissat Bridge**：CaDiCaL 9 組 × 100 seeds（300 s）＋ Kissat Bridge 2 組 × 100 seeds（seeds `101–200`） | **900 + 200 runs** | **最壞 6.25 小時**（實跑估計 2–4 小時；Bridge ~1 分鐘） | 鎖定全數選項與控制變量、0 ERROR、0 UNSAT、完整覆蓋 |
| 5 | **P3 選配追加（D7）**：CaDiCaL `fixed()` 交叉核對 | 靜態診斷 | **< 5 分鐘** | 僅在 P1 建置完成後視需要執行，不阻塞 P3 驗收 |

---

## 5. 最終結果整合方式

### 5.1 封存目錄規劃

所有第二輪實驗產出獨立歸檔於 `docs/experiments/followups-v2/`，不覆寫既有 `formal/` 與 Round 1 `followups/`：

```text
docs/experiments/followups-v2/
├── cadical-pilot/          # P1 Pilot: manifest.json, runs.csv, report.md
├── cadical-formal/         # P1 Formal (900 runs): manifest.json, runs.csv, report.md, cross_solver_comparison.md
├── kissat-bridge-101-200/  # P1 Kissat Bridge (200 runs, D2): manifest.json, runs.csv, report.md
├── ablation-bc/            # P2-a (800 runs, D3): manifest.json, runs.csv, report.md
├── ablation-ac/            # P2-b (400 runs, D3): manifest.json, runs.csv, report.md
└── level0-propagation/     # P3: manifest.json, results.json, report.md
```

### 5.2 論文、報告與 Dashboard 整合路線

1. **英文預印本（`docs/arxiv/main.tex`）**：
   - **P1**：新增 *Cross-Solver Robustness (CaDiCaL)* 獨立小節，並列 Kissat 4.0.4 與 CaDiCaL 的 $2^3$ 條件效應、因子交互作用、**Solver × A/B/C 交互作用（PAR2 主尺度＋相對比值與 RMST 敏感度）**與 `B → B+Cs9+Cs10` 表現，並於 Related Work 精確對照 Feng & Gao（2026，ePrint `2026/1505`；投稿前須先閱讀全文）。
   - **P2**：於 Group C 消融段落補入 `B+C\Cs9+Cs10`（含 `Cs9`/`Cs10` 單步拆解與 `c3` 淨負荷）與 `A+C\Cs5` 的必要性結論與四層分級統計解讀。
   - **P3**：依實測結果，如實更新 Proposition 2 之「傳播捷徑工作假說」（無論結果為 Stage 1 固定、Stage 2 固定或均未固定，皆忠實保留實測與 effort 邊界）。
2. **中文期末報告與專案狀態**：更新 `docs/STATUS.md`；視期末時程將摘要收錄為 `docs/report/FINAL_REPORT.md` 附錄或獨立觀察報告，維持與正式八組之嚴格分流。
3. **Dashboard 整合（選配、不阻塞論文）**：本階段不修改 `dashboard/` 與 `prepare_followup_data.py`（維持 Round 1 既有 7,100 runs 與測試全綠）；若後續需視覺化展示 Round 2，另開獨立工作項。

---

## 6. 使用者決議總表（D1–D7 已鎖定）

| 編號 | 歸屬 | 決議狀態 | 定案規範 |
|---|---|---|---|
| **D1** | P1 | **同意** | 採用 CaDiCaL 穩定版（維持暫定 `rel-2.2.1`），鎖定完整 commit SHA，於 `manifest.json` 記錄編譯器版本、建置旗標與 binary SHA-256。 |
| **D2** | P1 | **同意** | CaDiCaL Formal 採 seeds `101–200`（900 runs），並執行同區段 Kissat Bridge 200 runs（透過 `V2_PLANS["kissat-bridge"]` 跑 `B` 與 `B+Cs9+Cs10`）對齊 M5 與 M6 比較。 |
| **D3** | P2 | **同意** | 採獨立登錄表 `V2_PLANS` 與完整 **1,200 runs** 消融（`ablation-bc` 含 `Cs9`/`Cs10` 單步加入與移除共 8 變體 800 runs + `ablation-ac` 4 變體 400 runs），使用全新 seeds `301–400`；暫不追加 `Cs5` 內部 W5 位元消融。 |
| **D4** | P3 | **同意** | 核准於 `build/kissat-4.0.4-probe/` 獨立建置唯讀偵測版 Kissat，嚴禁修改原版原始碼與二進位；所有修改集中於可審查 patch 並強制通過原版完整性與同機零行為漂移檢查。**Probe 僅用於機制分析，不得作為正式效能計時依據。** |
| **D5** | P1 | **修改定案** | **不採**「5 seeds 至少 4 個相異 `conflicts`」硬性門檻。Pilot 優先使用 CaDiCaL 預設配置與 `--seed`，搭配固定衝突預算診斷觀測 `conflicts`、`decisions`、`propagations` 與 `witness` 是否隨 seed 改變；若變異不足，先確認 `--seed` 與內建隨機化選項實機行為，提出固定配置與理由**待使用者確認**，不得自行調參進入 Formal。明文承認低隨機性本身可能是求解器特性，且相異衝突數不足以證明搜尋軌跡統計獨立；Formal 前鎖定所有選項且嚴禁事後調整。 |
| **D6** | 總計畫 / S0 / P1 / P2 | **修改定案** | 以 **studentized bootstrap-t / studentized permutation** 為均值差主檢定、**sign-flip** 為對稱／交換性敏感度檢定、**精確 sign test** 為中位／符號補充、**Capped Time / RMST(300 s)** 為無 $2T$ 罰分敏感度尺度，搭配 family 內 **Holm–Bonferroni** 與統一合併規則；嚴禁以不顯著宣稱無效或等效；補齊 P1 M1–M6（含 CaDiCaL 內 $2^3$ 因子與 M2 反轉差中差、跨求解器 Solver × A/B/C 獨立重抽樣與相對比值敏感度）與 P2 核心命題；明確區分統計顯著性、實務效應大小、描述性觀察與探索性分析。 |
| **D7** | P3 | **同意** | CaDiCaL `fixed()` 交叉核對列為選配延伸（Phase 2b），不阻塞 P3 主體驗收。 |
| **額外 1** | P3 | **納入定案** | **工具驗收與研究結果嚴格分離**：不得將預期研究結果（如 `none` 在預處理後不固定目標 literal）設為工具正確性驗收條件；工具須以通過 Kissat 計數器資格驗證之答案已知人工合成 CNF 建立陰／陽性與四態對照，任何與假說不符之實測結果一律如實保留。 |
| **額外 2** | S0 / P1 / P2 | **納入定案** | **集中共用統計模組**：P1、P2 共用統計函式（含 `factorial_seed_contrasts` 與統一 `classify_effect`）集中實作於 `scripts/stats_v2.py`（前置工作項 S0），明確劃分模組所有權、凍結介面與 `Makefile` 整合，維持 Round 1 報表與測試 100% 相容。 |
