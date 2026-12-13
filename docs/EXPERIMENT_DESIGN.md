# 18-step SHA-256 差分約束實驗設計

本實驗比較 A、B、C 三類靜態差分約束對 Kissat 求解的影響。各組共用相同的碰撞模型，兩個相異的 512-bit 原始區塊從相同的標準 IV 開始，經 18 步 SHA-256 壓縮後，八個工作暫存器相等。區塊直接交給 `sha256_compress`，省略 padding。模型與評估指標沿用[研究提案](proposal/Inforrmation_Security_Final_Proposal.tex)。

## 如何採用論文的方法

Alamgir 等人在 20–38 步的 semi-free-start 模型上，比較原版 CaDiCaL、加入 programmatic propagation，以及同時加入 propagation 與 inconsistency blocking。每個設定共用 10 個 seeds，每次上限 500,000 秒。本文採用其中的共用 seeds 與一致時間上限來比較八組靜態約束。本專題使用固定 IV 和 Kissat，論文的執行時間只作為原實驗的背景。［[原文 §6.2](https://arxiv.org/html/2406.20072v1#S6.SS2)、[Notion 閱讀筆記](https://app.notion.com/p/428821324f4a80fbad7ee12000141c2b)］

## 八組設定

| 組別 | A 訊息差分 | B 狀態差分 | C 輔助條件 |
| --- | --- | --- | --- |
| `000` | 關 | 關 | 關 |
| `001` | 關 | 關 | 開 |
| `010` | 關 | 開 | 關 |
| `011` | 關 | 開 | 開 |
| `100` | 開 | 關 | 關 |
| `101` | 開 | 關 | 開 |
| `110` | 開 | 開 | 關 |
| `111` | 開 | 開 | 開 |

- **A** 使用 Table 1 的 `W[0..17]` XOR 差分。`W16`、`W17` 由實際排程計算。判斷差分條件是否冗餘，須驗證其能由既有條件推出。這條路徑的前 16 字條件要求 `W16`、`W17` 各自的所有排程輸入在兩份訊息間相同，因此兩個擴展字的零差分已被隱含。主實驗仍保留這兩項，以符合提案的 A 組定義。［[提案的約束分組](proposal/Inforrmation_Security_Final_Proposal.tex#L160)、[Table 1 的測試資料](../tests/test_literature_collisions.c#L15)、[Sanadhya & Sarkar 原文](references/2008-142.pdf)］
- **B** 使用 Table 1 每步更新後的 `a`、`e` XOR 差分。其餘暫存器的差分可由移位更新關係推出，驗證階段仍比對完整 Table 1。［[trace 介面](../include/sha256.h#L29)、[文獻碰撞測試](../tests/test_literature_collisions.c)］
- **C** 使用 Table 2 中經核准的 32 條位元條件，對兩份訊息各套用同一份清單。兩組已知碰撞均符合 C。所選條件、來源與索引見編碼規格。原文的歧義、未通過條件與替代解讀見驗證報告。［[C 組規格](cnf_encoding_spec.md#c-組來源)、[Table 2 驗證報告](validation/table2_auxiliary_conditions.md)］

## 實作介面與驗收

1. **採用現有的 DIMACS 編碼。** 各組已使用相同基底子句、共用輔助變數定義與變數映射，依 `A`、`B`、`C` 的固定順序附加啟用的條件子句。正式量測前，用基底與映射的雜湊值及附加子句數核對每組輸入。［[CNF 編碼規格](cnf_encoding_spec.md)］
2. **重用 C 參考實作做正確性檢查。** 既有固定輸入測試以兩組已知碰撞核對八組設定的解碼與 trace，並檢查輸入相同或末態不同的反例。C 組的子句也已逐條比對。這些固定輸入測試單獨執行，正式量測使用未固定訊息的設定。［[C API](../include/sha256.h#L24)、[CNF 測試](../tests/test_cnf.py)］
3. **用 Python 編排，用 C 驗證。** 由 Python 依配置和 seed 啟動一個新的 Kissat 程序，保存原始輸出。每筆 `SAT` 作業經變數映射解碼後，交給獨立的 C 驗證入口重算碰撞及差分。以 `working` 比對八個暫存器，另記 `output`、完整 Table 1 和選定 C 的符合結果。若無法解碼、C 驗證失敗或已知見證所屬的配置回傳 `UNSAT`，保留紀錄並先排除編碼、資料與工具問題，再解讀效能結果。

## 試跑與正式量測

**試跑**使用共用 seeds `1–5`、每次 60 秒，共 40 次，單工求解時間上限 40 分鐘。每個 seed 跑全八組，用固定且獨立於 solver seed 的亂數種子打散同一區塊內的執行順序，保存實際順序。確認 Kissat 接受 seed 設定，並觀察不同 seeds 的搜尋統計是否有變化。試跑用來檢查資源上限、輸出解析與兩個主要指標的辨識力。試跑前須通過上述驗證。

**正式量測**使用共用 seeds `101–130`。若試跑出現逾時，共同時限為 300 秒，其餘情況採 60 秒。求解階段的單工上限分別為 20 小時和 4 小時。正式量測前固定並記錄 Kissat 版本與執行檔雜湊、選項、CPU／OS、併行度、記憶體上限及配置順序的亂數種子。試跑和正式資料分開報告。

按 `(config, seed)` 保留一筆紀錄，包含 Git revision、CNF 與映射雜湊、變數／子句數、CNF 生成時間、Kissat 選項、資源上限、執行順序、solver wall-clock 時間及驗證時間。分別記錄 `SAT`、`UNSAT`、`UNKNOWN` 和 `TIMEOUT`，另外保留程序或驗證錯誤。若可取得，保留 conflicts、decisions、propagations 和最大的記憶體用量。計時與 timeout 共用同一個 solver wall-clock 口徑，CNF 生成、解碼及 C 驗證另行計時。

## 結果分析

- **成功率**為時限內取得且通過 C 驗證的碰撞次數，除以該組的量測次數。**PAR2** 對成功筆使用實際求解秒數，其餘筆使用兩倍 timeout，再取平均。另呈現各組的結果狀態計數與時間分布。完整 Table 1 及選定 C 的符合率以驗證成功的碰撞為分母，零成功時標為不適用。
- **主效應與交互作用**以共用 seed 做配對。估計 A 的主效應時，在每個 seed 內比較 `100−000`、`101−001`、`110−010`、`111−011`，再取平均。估計 A×B 時，比較 B 開啟與關閉時 A 的效應，並在 C 的兩種狀態下取平均。成功率用百分點、PAR2 用秒呈現。若採用 bootstrap 區間，以 seed 為重抽樣單位，保留每個 seed 的八組觀測。分析方法在正式量測前固定。
- **解讀範圍**限於固定的 18-step 模型、編碼與資源。共用 timeout 下全部或多數配置都逾時，表示該預算下測得的辨識力有限。若啟用提案的 `000 → 010 → 110 → 111` 四組備案，僅報告沿此順序加入條件時的探索性差異。［[提案的八組設計與縮減備案](proposal/Inforrmation_Security_Final_Proposal.tex#L179)］

## 固定輸入驗收紀錄

使用 Kissat 4.0.4（`8af8e56f174b778aef3aa45af9f739b2a5f492c2`），由 GCC 16.2.1 編譯。此本機執行檔的 SHA-256 為 `e69c4eb02172d1eda9a4d1ca7ca406979334db2f7de470a524a290a876f75038`。`make test-cnf-kissat KISSAT=build/kissat-4.0.4/build/kissat` 的 8 個測試全部通過，包含兩個文獻碰撞對在八組配置的固定輸入驗證、兩個 `UNSAT` 反例，以及固定輸入電路的 trace 和反例檢查。

## 批次執行已知向量驗收

驗收執行器使用 Sanadhya & Sarkar 的已發表向量，預設選 Table 3，`--pair 4` 選 Table 4。每個工作固定兩份訊息的全部輸入位元後執行 Kissat。SAT 回傳的訊息必須與所選向量一致，且由 C 重算的最終工作狀態和壓縮輸出必須各自相等。

```sh
make build/cnf_trace_driver
python3 -m scripts.run_fixed_input_checks build/fixed-input-checks \
  --configs 000 111 --seeds 1 2 --timeout 60 --jobs 2 \
  --kissat build/kissat-4.0.4/build/kissat
```

- `--workers` 是 `--jobs` 的別名，兩者都指定同時執行的 Kissat 數量。省略 `--configs` 時涵蓋八組。
- 每個 `<config>/<seed>/attempt-*` 保留原始 `stdout.log`、`stderr.log` 及完成時的 `result.json`。批次的 `manifest.json` 固定參數與檔案雜湊，`runs.csv` 彙整最新的逐次結果。CSV 標記 `mode=fixed_input`，屬於驗收資料。
- 中斷後使用同一輸出目錄與參數重跑，可以調整 worker 數。已完成且沒有執行錯誤的工作會跳過，包含逾時結果。重試保留先前的 attempt 日誌。若要修改時限、向量、配置或 seed 清單，使用新目錄。

## 從逐次資料重算報告

使用 [報表工具](../scripts/summarize_experiment.py) 讀取同一階段的 JSON manifest 與 CSV。工具讀取已有的量測紀錄，由來源資料提供 SAT 的獨立驗證結果。

```sh
python3 scripts/summarize_experiment.py manifest.json runs.csv
```

- JSON 必填 `phase`（`pilot` 或 `formal`）、`timeout_seconds`、`solver_version`（`4.0.4`）、`solver_sha256`、`mapping_sha256` 以及 `cnf_sha256`。`cnf_sha256` 為配置到雜湊的對照物件，包含 `000` 到 `111`。雜湊使用小寫十六進位。其餘實驗環境與版本欄位可與 manifest 一併保存。
- CSV 必填 `config,seed,status,solver_seconds,verified,cnf_sha256,mapping_sha256`。`config` 保留三位數與前導零。每列按實際執行順序保存。`SAT` 僅接受已獨立驗證且 `verified=yes` 的紀錄，其他狀態的 `verified` 留空。程序錯誤與驗證失敗須在來源紀錄中標明，修正前不列入正式摘要。
- 摘要產生前核對資料完整性、時限與 CNF／mapping 來源。標為 `fixed_input` 的驗收資料會被拒絕。輸出包含各組狀態計數、成功率、PAR2、成功樣本的最小／中位／最大時間，以及以 seed 配對的主效應與交互作用。`make test-experiment-analysis` 用合成資料檢查計算與錯誤處理。
