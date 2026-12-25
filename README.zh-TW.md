# SHA-256 Differential SAT

[English](README.md) · **繁體中文**

**差分約束加得越多，SAT 碰撞搜尋就會越快嗎？**

我們在 Kissat 上針對 18 步 SHA-256 碰撞搜尋跑了一組控制變因的 2×2×2 全因子實驗，在同一份共用的 CNF 編碼上，獨立開關來自同一條文獻差分路徑的三組約束。加上內部狀態差分後，求解時間下降超過 95%。單獨加上輔助位元條件卻導致所有執行全數逾時——**100 次執行在 5 分鐘內無一完成；然而把完全相同的條件疊加在狀態差分上，求解時間反而砍半，而且在 Kissat 中，僅僅四條邏輯冗餘的單位子句在一個有效碰撞都沒刪掉的情況下，表現甚至比整組輔助條件更快。**

**[開啟互動儀表板 →](https://potato-yen.github.io/sha256-differential-sat/)** 直接探索 Kissat 與 CaDiCaL 合計 10,365 次封存實驗、配對效應、差分路徑追蹤與 level-0 傳播探查，不需要安裝任何東西。

## 實驗怎麼設計

碰撞模型採用標準 IV 下的 18 步 SHA-256 壓縮函數，使用逐位元 XOR 差分（`M ≠ M'` 且 `H18(M) == H18(M')`，不含填充）。所有約束都取自 [Sanadhya & Sarkar (2008)](docs/references/2008-142.pdf) 的同一條 18 步差分路徑，切分為三組可獨立開關的條件：

| 約束組 | 限制的對象 | 新增規模 |
|---|---|---|
| **A** · 訊息差分 | 訊息排程字 `ΔW0–ΔW17` 的 XOR 差分（`W16–W17` 由真實 SHA-256 排程推導） | 18 個字（1,152 條子句） |
| **B** · 內部狀態差分 | 工作暫存器 `Δa0–Δa17` 與 `Δe0–Δe17` 的 XOR 差分 | 36 個字（2,304 條子句） |
| **C** · 輔助位元條件 | 取自 Table 2、經兩組文獻碰撞對確認無歧義的每訊息 32 條位元條件（`Ch`、`Maj`、訊息位元） | 64 條條件（114 條子句） |

- **共用基礎 CNF**：直接雙運算元 ripple-carry 編碼，包含 23,033 個變數與 149,402 條基礎子句（[CNF 規格書](docs/encoding/cnf_encoding_spec.md)）。所有配置共用完全相同的基礎子句與變數映射，僅差在附加的約束子句。
- **規模**：每組配置使用 100 個配對隨機種子（seeds）、單次求解時限 300 秒、主求解器為 Kissat 4.0.4（全部封存合計 10,365 次執行：正式 800 次 + pilot 40 次、第一輪延伸 7,100 次、第二輪延伸 2,425 次，其中包含 CaDiCaL 2.2.1 的 945 次與 P3 機制探查的 80 次）。
- **獨立驗證**：每一次碰撞搜尋回傳的 SAT 指派都會解碼為兩份 512-bit 訊息區塊，交由獨立的 C11 SHA-256 參考實作（[sha256.h](include/sha256.h)、[sha256.c](src/sha256.c)）重新驗證。全部 8,974 筆碰撞搜尋 SAT 解均通過驗證，沒有任何 `UNSAT`、`UNKNOWN` 或驗證錯誤（P3 的 80 次探查也全數回傳 `SAT` 並與 DRAT 證明交叉核對）。

## 2×2×2 全因子正式實驗

正式批次在 Kissat 4.0.4 上以 100 個共用 seeds（`101–200`）測試全部八種 `ABC` 組合（`000` 到 `111`）。求解成本以 **PAR2** 衡量（驗證成功計實際秒數，逾時則計兩倍時限 = 600 秒）。

![正式 2×2×2 實驗：八組配置的平均 PAR2 與含 B 四組的 100 個 seed 求解時間分布](docs/images/formal-par2.png)

| ABC | 啟用約束 | 成功次數 | 平均 PAR2 (s) | 中位時間 (s) | 中位衝突數 | 完整符合 Table 1 |
|---|---|---:|---:|---:|---:|---:|
| `000` | 無 | 92/100 | 133.4 | 77.03 | 911,831 | 0/92 (0%) |
| `001` | `C` | **0/100** | **600.0** | — | 3,561,309 | — |
| `100` | `A` | 100/100 | 93.1 | 85.30 | 1,388,492 | 28/100 (28%) |
| `101` | `A+C` | 100/100 | 83.5 | 76.86 | 1,135,907 | 100/100 (100%) |
| `010` | `B` | 100/100 | 3.64 | 3.21 | 40,592 | 0/100 (0%) |
| `110` | `A+B` | 100/100 | **4.81** | 4.61 | 66,020 | 100/100 (100%) |
| `011` | `B+C` | 100/100 | **2.09** | 2.14 | 18,823 | 0/100 (0%) |
| `111` | `A+B+C` | 100/100 | **2.29** | 2.17 | 23,160 | 100/100 (100%) |

三個核心現象立刻浮現：

- **B 組主導加速，但在 B 之上疊加 A 反而變慢。** 開啟 `B` 讓平均 PAR2 從 133.4 秒降到 3.64 秒；但在 `B` 上再加 `A`（`010 → 110`），PAR2 反而上升 32%（4.81 秒），中位衝突數從 4.06 萬升到 6.60 萬。
- **C 組的效應方向隨背景完全反轉。** 單獨開啟（`001`）讓成功率從 92% 跌到 0%；但把完全相同的 64 條條件疊在 `B`（`011`）或 `A+B`（`111`）上，平均 PAR2 反而各自下降 43% 與 52%。
- **路徑符合度與求解速度並不綁定。** `010` 與 `011` 沒有任何一筆走完整條 Table 1 路徑（0/100），卻比 `100`（28/100）和 `101`（100/100）快上 25 到 40 倍。

[完整正式報告](docs/experiments/formal/report.md)

## 後續研究：為什麼這些約束會出現這種行為？

正式實驗留下的疑問推動了兩輪延伸研究——第一輪探索實驗（seeds `201–300`，共 7,100 次）與第二輪預先指定消融、跨求解器重現與機制探查（共 2,425 次，含 45 次 CaDiCaL pilot 與 80 次 P3 搜尋探查）。所有延伸批次皆與正式實驗分開統計與報告。

### 1 · 四條邏輯冗餘的單位子句，表現勝過完整的 Group C

在 `B` 約束下，第 0–2 步與第 12–17 步的狀態差分皆為零，強迫 `ΔW0 = ΔW1 = ΔW2 = 0` 與 `ΔW12 = … = ΔW17 = 0`。將這些等式代回 SHA-256 訊息排程與第 9、10 步，代數上必然蘊含每份訊息各兩條位元條件（`Cs9+Cs10`，兩份訊息共四條單位子句）：

```math
\Delta W_{16} = \Delta W_{17} = 0 \implies \Delta W_9 = \Delta W_{10} = 0 \implies e_8[31] = 1,\; e_9[31] = 1
```

這四條單位子句**沒有從 `B` 的解空間中刪掉任何一個有效碰撞**。但在全新 seeds 的預先指定消融實驗（`ablation-bc`，seeds `301–400`）中，它們幾乎獨力扛起 `B+C` 的加速，甚至比完整 `B+C` 更快。

![Group B 消融實驗：四條邏輯冗餘單位子句表現勝過完整的 Group C](docs/images/ablation-redundant.png)

- 移除 `Cs9+Cs10` 後剩下的 30 條 C 條件（`B + C \ {Cs9, Cs10}`）依然在 100/100 次碰撞中把 `ΔW4`、`ΔW5`、`ΔW7` 鎖死在 Table 1 上，但幾乎沒有帶來加速（4.30 秒 → 4.25 秒，−1.0%，Holm *p* = 0.89）。
- 只加這 4 條冗餘單位子句（`B + Cs9 + Cs10`）就讓平均 PAR2 下降 **61.3%**（4.30 秒 → 1.66 秒，Holm *p* = 0.0002），沒鎖住 `ΔW4`、`ΔW5` 或 `ΔW7`，卻比完整 `B+C`（2.06 秒）的平均 PAR2 再低約 **19%**。
- **為什麼 Kissat 需要我們把這四條寫出來？** 唯讀的 level-0 傳播探查（[P3](docs/experiments/followups-v2/level0-propagation/report.md)）顯示，純單元傳播（BCP）與 Kissat 預設預處理都**無法**在決策層級 0 推導出 `e8[31]=1` 或 `e9[31]=1`——即使直接給 `B+W9+W10` 或 `A+B` 也一樣。在 20 個預設搜尋的 `B` 樣本裡，Kissat 只有在 1/20 次於搜尋期固定 `e8[31]`（耗時 13.3 萬次衝突後），`e9[31]` 則是 0/20 次；唯有解除 sweeping 上限（`--sweepcomplete=1`）才能在搜尋前於 level 0 推出這四條單位子句。顯式給出它們，等於替求解器補上一條原本難以低成本走出的傳播捷徑。

### 2 · 隨便換成另一組相容的 32 條位元條件也有效嗎？

為了檢驗 Group C 的加速究竟來自一般的局部剪枝，還是與差分路徑耦合的結構，我們建立了五組匹配隨機對照（`R0–R4`）：沿用 Group C 每一條的條件形式與作用字，換到四份文獻碰撞訊息全都一致成立的其他位元位置，確保每組對照在所有背景下皆保證可行。

![真 Group C 與五組匹配隨機對照在 A、B、A+B 背景下的比較](docs/images/random-controls.png)

在沒有差分骨架（`none`）下，真 `C` 與五組對照全部 100/100 逾時。但只要疊上 `A`、`B` 或 `A+B`，**全部 15 組「背景＋隨機對照」平均 PAR2 全數變慢（+5% 至 +63%）**，反觀真 Group C 在三種背景下全部排名第一。其中 `B`（−46%）與 `A+B`（−53%）呈現明確加速；在 `A` 背景下，C 雖有 −8%（−7.4 秒）的平均點估計，但 95% 信賴區間跨越零（`[−17.9, +2.8]` 秒），不能與 `B`、`A+B` 的加速同等看待，不過仍與五組對照（+24% 至 +45%）明顯分開。甚至在 `A+R0..R4` 中，對照條件意外把 Table 1 完整符合率從 34% 拉高到 40%–78%，平均求解時間照樣變慢 24%–45%。

### 3 · 換一個 CDCL 求解器，結論還在嗎？

在 **CaDiCaL 2.2.1** 上重跑全部八組正式配置與 `B+Cs9+Cs10`（seeds `101–200`，同主機、300 秒時限，並以同批 seeds 補跑 Kissat 橋接組）顯示，主要的 `B` 與 `B` 上加 `C` 現象確實重現，但**並非所有現象都在兩套求解器上呈現相同方向**：

![Kissat 4.0.4 與 CaDiCaL 2.2.1 在九組配置下的跨求解器比較](docs/images/cross-solver.png)

- **跨求解器一致重現**：`B` 在所有背景下都大幅降低 PAR2；`C` 單獨開啟皆為 100/100 逾時，疊在 `B`（−91%）與 `A+B`（−66%）上皆大幅加速；在 `B` 上加 `A` 依然顯著變慢（+13.8%，Holm *p* = 0.024）；四條冗餘單位子句（`B+Cs9+Cs10`）在 CaDiCaL 降幅達 **77.9%**（7.48 秒 → 1.65 秒），在 Kissat 為 **53.5%**（3.62 秒 → 1.68 秒）。
- **求解器之間的分歧**：在 `A → A+C` 上，CaDiCaL 顯著變慢 **+33.6%**（43.3 秒 → 57.9 秒），與 Kissat 的點估計方向相反（93.1 秒 → 83.5 秒）；且在 CaDiCaL 上完整 `B+C`（0.67 秒）表現優於 `B+Cs9+Cs10`（1.65 秒）。須注意在 CaDiCaL 預設選項下，`B+C` 與 `B+Cs9+Cs10` 在首次 random walk 前即求解完畢，100 個 seeds 實際跑的是同一條搜尋軌跡（詳見 [seed 診斷報告](docs/followups/round2/FOLLOWUP_P1_SEED_DIAGNOSTIC.md)）。

### 其他延伸研究重點

| 研究子題 | 問題 | 主要觀察 |
|---|---|---|
| [B 拆解](docs/experiments/followups/b-decomposition/report.md) | `B` 的加速主要來自 `Δa` 還是 `Δe`？ | 在空白背景下，只給 `Δa`（`Ba`，4.16 秒）幾乎拿滿完整 `B`（3.90 秒）的加速；只給 `Δe`（`Be`，12.71 秒）儘管 100 筆樣本中 `Δa` 零偏離，中位衝突卻是 `Ba` 的 6.7 倍。 |
| [第 4 步進位](docs/experiments/formal/step4_carry.md) · [W5 保留驗證](docs/experiments/followups/w5-holdout/report.md) | 為什麼 72% 的 `A` 碰撞只偏離 `Δe4 → Δh7`？ | Bits 9、18、29 的進位延伸在第 5 步被模加法吸收；凍結的 W5 八位元規則在 100 筆保留樣本與 998 筆額外互異 `A` 碰撞上皆為 0 反例。 |
| [C 背景拆解](docs/experiments/followups/c-context/report.md) · [A+C 消融](docs/experiments/followups-v2/ablation-ac/report.md) | C 裡是哪些步驟控制了路徑偏離？ | 在 `B` 下 `Cs4`、`Cs5`、`Cs7` 各自鎖死 `ΔW4`、`ΔW5`、`ΔW7`；在 `A` 下從 `A+C` 移除 `Cs5` 會讓完整符合率從 100% 掉回 25%（Holm *p* = 1.6×10⁻²²）。 |
| [Level-0 探查 (P3)](docs/experiments/followups-v2/level0-propagation/report.md) | Kissat 在搜尋前能自己推出 `Cs9+Cs10` 嗎？ | 純 BCP 與預設預處理都推不出來；唯有開啟 `--sweepcomplete=1` 才會在 level 0 固定這 4 條單位子句。 |

## 自己重現

### 離線建置、測試與分析（不需要求解器）

需要 Linux 或 macOS、C11 編譯器（GCC 或 Clang）、Make 與 Python 3.9+（僅使用標準函式庫）。

```sh
git clone https://github.com/potato-yen/sha256-differential-sat.git
cd sha256-differential-sat

# 建置 C11 SHA-256 參考實作並執行全部離線測試
#（C 單元測試、文獻碰撞重現、hashlib 交叉驗證、CNF 與分析測試）
make
make test

# 從公開封存重跑離線分析與儀表板資料建置
python3 -m scripts.step4_carry docs/experiments/formal/collisions.jsonl
python3 -m scripts.make_random_controls --check
python3 -m scripts.prepare_dashboard_data
```

### 使用 Kissat 4.0.4 重跑 SAT 實驗

從專案根目錄建置鎖定版本的 Kissat（macOS 請以 `make` 取代 `make -j"$(nproc)"`）：

```sh
mkdir -p build
git clone --depth 1 --branch rel-4.0.4 https://github.com/arminbiere/kissat.git build/kissat-4.0.4
(cd build/kissat-4.0.4 && ./configure && make -j"$(nproc)")

KISSAT=build/kissat-4.0.4/build/kissat
make test-cnf-kissat KISSAT="$KISSAT"
```

所有執行腳本皆透過 `build/cnf_trace_driver` 獨立驗證每一次 SAT 結果，並支援在同一輸出目錄下斷點續跑：

```sh
# 產生八組 DIMACS CNF 與共用 mapping.json（供檢視）
python3 -m encoder build/cnf-18

# Pilot（seeds 1–5）與正式實驗（seeds 101–200）
python3 -m scripts.run_experiment build/pilot-18 \
  --phase pilot --seeds 1 2 3 4 5 --timeout 60 --workers 2 --kissat "$KISSAT"
python3 -m scripts.run_experiment build/formal-18 \
  --phase formal --seeds $(seq 101 200) --timeout 300 --workers 12 --kissat "$KISSAT"
python3 -m scripts.summarize_experiment build/formal-18/manifest.json build/formal-18/runs.csv

# 第一輪與第二輪延伸計畫（如 w5-holdout、b-decomposition、c-context、c-random、ablation-bc、ablation-ac）
python3 -m scripts.run_followup build/followup-w5 --plan w5-holdout \
  --timeout 300 --workers 12 --kissat "$KISSAT"
python3 -m scripts.summarize_followup build/followup-w5/manifest.json build/followup-w5/runs.csv
```

### 在本機啟動互動儀表板與重建圖表

靜態儀表板需要 Node.js 24 與 npm，啟動前先從封存產生離線 JSON：

```sh
python3 -m scripts.prepare_dashboard_data
cd dashboard
npm ci
npm run dev
```

| 想重現 | 說明 |
|---|---|
| CaDiCaL 2.2.1 跨求解器批次、消融與 P3 level-0 探查 | [Round 2 總覽](docs/followups/round2/README.md) · `make build-kissat-probe` · `make test-level0` |
| 儀表板資料格式、預覽建置與 Playwright 瀏覽器測試 | [dashboard/README.md](dashboard/README.md) |
| 本 README 的四張圖表 | `python3 -m scripts.make_readme_figures` |

## 限制

- **單一實例與步數**：全部實驗針對 Sanadhya & Sarkar (2008) 的單一條 18 步標準 IV SHA-256 差分路徑。本研究探討的是約束對 SAT 求解行為的影響，而非推進碰撞攻擊步數紀錄。
- **單一基礎 CNF 編碼**：採用直接雙運算元 ripple-carry 編碼；其他加法器編碼或 SMT 位元向量編碼可能呈現不同的傳播特性。
- **求解器特定效應**：僅測試 Kissat 4.0.4 與 CaDiCaL 2.2.1，且兩者在 `A → A+C` 與 `B+C vs. B+Cs9+Cs10` 上表現分歧。CaDiCaL 預設選項下，`B+C` 與 `B+Cs9+Cs10` 在各 seed 間具決定性（`Decision D5`）。
- **`001` 的右設限**：配置 `001`（單開 `C`）在兩套求解器上皆為 100/100 逾時，涉及 `001` 的聚合 PAR2 交互數值受 600 秒罰分上限影響；定量主張以無設限對比與 RMST／截尾時間敏感度分析為主。
- **探索與確認分流**：第一輪延伸批次（seeds `201–300`）為探索性質，採用未校正 bootstrap 區間；預先指定並經 Holm 校正的統計推論集中在第二輪（seeds `101–200` 與 `301–400`）。

## 深入閱讀

- [正式實驗設計](docs/design/EXPERIMENT_DESIGN.md) 與 [CNF 編碼規格](docs/encoding/cnf_encoding_spec.md)
- [Table 2 輔助條件稽核](docs/validation/table2_auxiliary_conditions.md) 與 [Alamgir et al. (2024) 驗證報告](docs/validation/alamgir2024.md)
- [第一輪延伸觀察報告](docs/followups/round1/FOLLOWUP_OBSERVATION_REPORT.md) 與 [第一輪設計文件](docs/followups/round1/FOLLOWUP_DESIGN.md)
- [第二輪延伸總覽與計畫（P1–P3）](docs/followups/round2/README.md)
- [公開原始 CSV、manifest、報告與已驗證碰撞封存](docs/experiments/)
- [專案進度狀態](docs/STATUS.md) 與 [原始研究企劃書](docs/proposal/Inforrmation_Security_Final_Proposal.pdf)

## 參考文獻

- Sanadhya & Sarkar (2008). *Attacking Reduced Round SHA-256* (ACNS 2008 / [IACR ePrint 2008/142](https://eprint.iacr.org/2008/142), final rev. 2008-05-15). 18 步差分路徑、Table 2 條件與基準碰撞對來源。
- Davydov, Pikhtovnikov, Kiryanova & Zaikin (2025). *Analysis of the Cryptographic Strength of the SHA-256 Hash Function Using the SAT Approach*. 以 Kissat 進行 SHA-256 碰撞搜尋之參考研究。
- Alamgir, Nejati & Bright (2024). *SHA-256 Collision Attack with Programmatic SAT* (SC² 2024). 差分約束結合 SAT 求解之參考研究。
- Biere et al. (2024). *CaDiCaL 2.0* (CAV 2024) 與 [Kissat 4.0.4](https://github.com/arminbiere/kissat/tree/rel-4.0.4). 本研究使用之兩套 SAT 求解器。
- Feng & Gao (2026). *Conditional-Affine Redundant Clauses for SHA-256 Differential SAT* ([IACR ePrint 2026/1505](https://eprint.iacr.org/2026/1505)). 閘層級冗餘子句與 Kissat／CaDiCaL 行為分歧。

## 生成式 AI 使用聲明

本研究由我們主導，並與生成式 AI 深度協作完成。

### 我們的貢獻

- 提出研究問題、2×2×2 差分約束全因子架構與整體實驗範圍。
- 從正式與第一輪結果中辨識關鍵異常現象（Group C 的方向反轉、`B+Cs9+Cs10` 冗餘子句加速、`Ba`/`Be` 不對稱與 `Δe4` 進位斜線），確立第一輪與第二輪延伸主軸。
- 主導約束納入範圍（Table 2 稽核）、實驗規範、求解器選項鎖定（`Decision D5`）與公開論述的最終決策。
- 主導互動儀表板的資訊架構、視覺化設計與雙語呈現。

### 生成式 AI 貢獻

- **研究與統計設計**：協助完善第一輪延伸流程、第二輪預先指定檢定家族（`stats_v2.py`）與匹配隨機對照設計。
- **文獻探索**：大範圍檢索、整理與交叉比對縮減輪數 SHA-256 差分密碼分析與 SAT 求解相關研究。
- **理論與代數分析**：協助推演第 4 步進位吸收、`B ⊨ Cs9+Cs10` 訊息排程蘊含關係，以及針對 P3 探查查核 Kissat 原始碼。
- **實驗實作**：C11 SHA-256 參考函式庫、DIMACS CNF 編碼器、實驗排程腳本、Kissat level-0 探查補丁、測試套件與離線資料驗證。
- **成果呈現**：實驗報告、圖表腳本、README 撰寫與互動儀表板技術實作。

### 交叉驗證與研究責任

我們使用不同生成式 AI 對實驗方案、程式碼與報告進行交叉審查，並搭配確定性 C11 密碼驗證與 DRAT 證明交叉核對。此流程不等同於外部同儕審查。

使用工具：GPT（OpenAI）、Claude（Anthropic）、Gemini（Google）。

我們保有最終研究決策權，並對研究方法、證據的採納、研究結論及最終公開內容承擔責任。
