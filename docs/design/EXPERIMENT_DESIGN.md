# 18-step SHA-256 差分約束實驗設計

本實驗比較 A、B、C 三類靜態差分約束對 Kissat 求解的影響。各組共用相同的碰撞模型，兩個相異的 512-bit 原始區塊從相同的標準 IV 開始，經 18 步 SHA-256 壓縮後，八個工作暫存器相等。區塊直接交給 `sha256_compress`，省略 padding。模型與評估指標沿用[研究提案](../proposal/Inforrmation_Security_Final_Proposal.tex)。

## 如何採用論文的方法

Alamgir 等人在 20–38 步的 semi-free-start 模型上，比較原版 CaDiCaL、加入 programmatic propagation，以及同時加入 propagation 與 inconsistency blocking。每個設定共用 10 個 seeds，每次上限 500,000 秒。本文採用其中的共用 seeds 與一致時間上限來比較八組靜態約束。本專題使用固定 IV 和 Kissat，論文的執行時間只作為原實驗的背景。［[原文 §6.2](https://arxiv.org/html/2406.20072v1#S6.SS2)、[文獻驗證報告](../validation/alamgir2024.md)］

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

- **A** 使用 Table 1 的 `W[0..17]` XOR 差分。`W16`、`W17` 由實際排程計算。判斷差分條件是否冗餘，須驗證其能由既有條件推出。這條路徑的前 16 字條件要求 `W16`、`W17` 各自的所有排程輸入在兩份訊息間相同，因此兩個擴展字的零差分已被隱含。主實驗仍保留這兩項，以符合提案的 A 組定義。［[提案的約束分組](../proposal/Inforrmation_Security_Final_Proposal.tex#L160)、[Table 1 的測試資料](../../tests/test_literature_collisions.c#L15)、[Sanadhya & Sarkar 原文](../references/2008-142.pdf)］
- **B** 使用 Table 1 每步更新後的 `a`、`e` XOR 差分。其餘暫存器的差分可由移位更新關係推出，驗證階段仍比對完整 Table 1。［[trace 介面](../../include/sha256.h#L29)、[文獻碰撞測試](../../tests/test_literature_collisions.c)］
- **C** 使用 Table 2 中經核准的 32 條位元條件，對兩份訊息各套用同一份清單。兩組已知碰撞均符合 C。所選條件、來源與索引見編碼規格。原文的歧義、未通過條件與替代解讀見驗證報告。［[C 組規格](../encoding/cnf_encoding_spec.md#c-組來源)、[Table 2 驗證報告](../validation/table2_auxiliary_conditions.md)］

## 實作介面與驗收

1. **採用現有的 DIMACS 編碼。** 各組已使用相同基底子句、共用輔助變數定義與變數映射，依 `A`、`B`、`C` 的固定順序附加啟用的條件子句。正式量測前，用基底與映射的雜湊值及附加子句數核對每組輸入。［[CNF 編碼規格](../encoding/cnf_encoding_spec.md)］
2. **重用 C 參考實作做正確性檢查。** 既有固定輸入測試以兩組已知碰撞核對八組設定的解碼與 trace，並檢查輸入相同或末態不同的反例。C 組的子句也已逐條比對。這些固定輸入測試單獨執行，正式量測使用未固定訊息的設定。［[C API](../../include/sha256.h#L24)、[CNF 測試](../../tests/test_cnf.py)］
3. **用 Python 編排，用 C 驗證。** 未固定輸入執行器於批次初始化時核對共用 `mapping.json`、基底子句雜湊，以及各組 CNF 的附加子句內容與順序是否完全符合啟用的 `A`、`B`、`C` 條件，再按配置與 seed 啟動 Kissat 並保存原始日誌。每筆 `SAT` 依 `mapping.json` 還原兩份 512-bit 訊息區塊 `M1`、`M2`，交由 `build/cnf_trace_driver --verify-pair` 獨立驗證 `M1 != M2`、18 步 `working` 與 `output` 相等及啟用約束無誤，同時記錄完整 Table 1（162 字）與選定 C（64 條位元條件）的符合結果。若無法解碼或 C 驗證失敗，該筆標為 `ERROR` 並保留錯誤訊息；若已知見證所屬的配置回傳 `UNSAT`，保留紀錄並於報表提示先排除編碼與工具問題。

## 試跑與正式量測

**試跑（Pilot）**以共用 seeds `1–5`、每次 60 秒為初始建議設定（八組共 40 次，單工上限 40 分鐘）。每個 seed 跑齊設定的組別，用固定且獨立於 solver seed 的亂數種子打散同一區塊內的執行順序，保存實際順序。確認 Kissat 接受 seed 設定，並觀察不同 seeds 的搜尋統計是否有變化。試跑用來檢查資源上限、輸出解析與主要指標的辨識力。試跑前須通過上述驗證。

**正式量測（Formal）**使用 30–100 個共用 seeds（如 `101` 起連續編排），確切 seed 數與共同時限依試跑結果、辨識力及運算資源預算決定。正式量測開始前須固定並將 `seeds`、`timeout_seconds`、`configs`、`workers`、`environment`（`cpu`、`os`、`memory_limit_bytes`、`memory_limit_enforced`）、`solver_options`、`git_revision`、`schedule_seed`、Kissat 版本與執行檔雜湊、`c_driver_sha256` 及 CNF／mapping 雜湊寫入 `manifest.json`。試跑和正式資料分開報告。

正式量測以 manifest 為準，記錄上述參數與環境設定；單批執行即須完整填寫，不同硬體環境、並行度或 solver 設定的數據不得合併為同一份效能報表。若因多機執行而拆分 seeds，合併前須確認這些設定完全一致。執行器同時記錄 `git_revision`、變數／子句數、批次 CNF 生成時間、單筆解碼與 C 驗證時間、完整 Table 1 與 C 的符合情況，以及 Kissat 輸出的 `conflicts`、`decisions`、`propagations` 與 `max_rss_bytes`（逾時改送 `SIGTERM` 讓 Kissat 輸出統計後退出，未響應才改送 `SIGKILL`）。計時與時限使用 solver wall-clock，CNF 生成、解碼及 C 驗證時間另計。

## 結果分析

- **成功率**為時限內取得且通過 C 驗證的碰撞次數，除以該組的量測次數。**PAR2** 對成功筆使用實際求解秒數，其餘筆使用兩倍 timeout，再取平均。超時後正常結束的 SAT 另計為 `Late SAT`，保留供診斷並扣除於時限內成功數。報表呈現各組的結果狀態計數與成功時間分布；當來源 CSV 包含驗證欄位時，另以時限內驗證成功的碰撞為分母輸出 `output`、完整 Table 1 與選定 C 的符合率（零成功時標為 `—`），並彙整各組 `conflicts`、`decisions`、`propagations` 中位數與最大記憶體用量，各自標明有效樣本數 `n`（缺失值維持缺失，不以 `0` 補值）。
- **主效應與交互作用**在完整八組設計下以共用 seed 做配對。估計 A 的主效應時，在每個 seed 內比較 `100−000`、`101−001`、`110−010`、`111−011`，再取平均。估計 A×B 時，比較 B 開啟與關閉時 A 的效應，並在 C 的兩種狀態下取平均。成功率用百分點、PAR2 用秒呈現。若採用 bootstrap 區間，以 seed 為重抽樣單位，保留每個 seed 的各組觀測。分析方法在正式量測前固定。
- **解讀範圍**限於固定的 18-step 模型、編碼與資源。共用 timeout 下全部或多數配置都逾時，表示該預算下測得的辨識力有限。若啟用提案的 `000 → 010 → 110 → 111` 四組縮減備案，報表不計算完整因子效應，僅輸出探索性循序對比（exploratory sequential contrasts：`000 → 010`、`010 → 110`、`110 → 111`），且不可解讀為獨立主效應或交互作用。［[提案的八組設計與縮減備案](../proposal/Inforrmation_Security_Final_Proposal.tex#L179)］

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

- `--workers` 是 `--jobs` 的別名，兩者都指定同時執行的 Kissat 數量。省略 `--configs` 時涵蓋八組。新批次以 `--schedule-seed`（預設 `0`）重現每個 solver seed 內的組別亂序，manifest 保存預定順序。
- 每個 `<config>/<seed>/attempt-*` 保留原始 `stdout.log`、`stderr.log` 及完成時的 `result.json`。`runs.csv` 按實際開始時間彙整每項工作的最新結果。`input_mapping_sha256` 僅對固定輸入的位元映射計算。正式資料的 `mapping_sha256` 對完整的 `mapping.json` bytes 計算。驗收 CSV 標記 `mode=fixed_input`。
- 中斷後使用同一輸出目錄與參數重跑，固定輸入驗收可以調整 worker 數。已完成且沒有執行錯誤的工作會跳過，包含逾時結果。正常退出的結果會保留原始狀態及時間。重試保留先前的 attempt 日誌。若要修改時限、向量、配置或 seed 清單，使用新目錄。

## 批次執行未固定輸入實驗

使用 [未固定輸入執行器](../../scripts/run_experiment.py) 執行試跑（`pilot`）或正式量測（`formal`）。程式會在輸出目錄下產生並核對 `cnf/`（`mapping.json` 與 `abc-000.cnf`–`abc-111.cnf`）、正式環境 `manifest.json`、逐次原始日誌與 `runs.csv`。

```sh
make build/cnf_trace_driver
python3 -m scripts.run_experiment build/pilot-18 \
  --phase pilot --seeds 1 2 3 4 5 --timeout 60 --workers 2 \
  --kissat build/kissat-4.0.4/build/kissat
```

- 省略 `--configs` 時涵蓋完整八組；`--phase pilot` 接受任意非空、無重複的合法 ABC 配置子集，`--phase formal` 僅接受完整八組或縮減四組（`000`、`010`、`110`、`111`）。省略 `--seeds` 時依階段預設為 `1–5` 或 `101–130`。
- `manifest.json` 自動記錄 `phase`、`configs`、`seeds`、`shard_seeds`、`timeout_seconds`、`workers`、`environment`（`cpu`、`os`、`memory_limit_bytes`、`memory_limit_enforced`）、`solver_options`、`git_revision`、`schedule_seed`、`planned_jobs`、變數／子句數、CNF 生成秒數與各執行檔／CNF／mapping 的 SHA-256。於 Linux 指定 `--memory-limit-bytes` 時，會透過 `util-linux` 的 `prlimit --as=<bytes> --` 包裝 solver 命令，在 Kissat 啟動前即套用 `RLIMIT_AS`；若無法套用限制則直接拒絕啟動，不會在 `manifest.json` 宣稱限制已生效。未指定記憶體限制時不增加額外依賴，並依環境實際軟限制狀態如實記錄 `memory_limit_enforced`。
- 跨同質機器拆分時，各批傳入相同的完整 `--seeds` 與環境／並行參數，並以 `--shard-seeds` 指定該機器負責的子集，完成後即可用 `summarize_experiment.py --shard` 合併。
- 中斷後以完全相同的參數與環境重跑同一目錄即可續跑；若變更 `--workers`、`--timeout`、組別、seeds 或程式碼版本，執行器會拒絕覆寫並要求改用新目錄。

## 從逐次資料重算報告

使用 [報表工具](../../scripts/summarize_experiment.py) 讀取同一階段的 JSON manifest 與 CSV。工具讀取已有的量測紀錄，由來源資料提供 SAT 的獨立驗證結果。

```sh
python3 scripts/summarize_experiment.py manifest.json runs.csv
```

- JSON 必填 `phase`（`pilot` 或 `formal`）、正數 `timeout_seconds`、`solver_version`（`4.0.4`）、`solver_sha256`、`mapping_sha256` 以及 `cnf_sha256`；有提供 `c_driver_sha256` 時驗證其小寫 SHA-256 格式。`configs` 未提供時預設為完整八組（`000`–`111`）；`formal` 僅接受完整八組或縮減四組（`000`、`010`、`110`、`111`），`pilot` 可讀取任何非空、無重複的合法 ABC 配置子集。新量測須提供 `seeds` 作為完整的共同 seed 清單（舊資料省略時沿用預設 `1–5` 或 `101–130`）。`cnf_sha256` 須與 `configs` 一致，包含小寫十六進位雜湊。
- 當 `phase == "formal"` 時，無論單批或合併，JSON 皆必填 `workers`、`environment`（`cpu`、`os`、`memory_limit_bytes`）、`solver_options`、`git_revision`、`schedule_seed` 及 `c_driver_sha256`；帶有新版執行器欄位（如 `shard_seeds`、`planned_jobs`、`nvars`、`nclauses`、`cnf_generation_seconds` 或 `memory_limit_enforced`）的 `pilot` manifest 亦須具備 `c_driver_sha256`，僅不具這些欄位的舊版 legacy `pilot` manifest 仍可單獨讀取或與同類舊版資料合併。
- 合併時可加上 `--shard other-manifest.json other-runs.csv`，可重複指定。各 manifest 須記錄相同的 `configs`、`seeds`、`timeout_seconds`、`workers`、`solver_options`、`environment`、`git_revision`、`schedule_seed` 與執行檔（包含 `c_driver_sha256`）／CNF／mapping 雜湊；不同硬體環境、並行度、組別設計、C 驗證器雜湊或 solver 設定的資料不可合併，也不得將缺少 `c_driver_sha256` 的 legacy manifest 與新版資料混合。合併後每個 `(config, seed)` 只應出現一次，且須涵蓋 manifest 指定的所有 `(config, seed)` 組合。
- CSV 必填 `config,seed,status,solver_seconds,verified,cnf_sha256,mapping_sha256`。`config` 保留三位數與前導零。正式實驗或 manifest 宣告 `workers` 時，CSV 每列皆須包含 `workers` 且與 manifest 一致。`SAT` 僅接受已獨立驗證且 `verified=yes` 的紀錄，其他狀態的 `verified` 留空。程序錯誤與驗證失敗須在來源紀錄中標明，修正前不列入正式摘要。
- 摘要產生前核對資料完整性、時限、啟用約束與 CNF／mapping 來源。標為 `fixed_input` 的驗收資料會被拒絕。輸出包含各組狀態計數、成功率、PAR2、成功樣本的最小／中位／最大時間；八組完整設計附帶以 seed 配對的主效應與交互作用，四組縮減設計僅輸出探索性循序對比（`000 → 010`、`010 → 110`、`110 → 111`），其他 `pilot` 配置子集則只輸出各組描述統計、符合率與搜尋統計，不計算因子效應或循序對比。當 CSV 含獨立驗證與 Kissat 統計欄位時，一併輸出 Table 1／Group C 符合率與搜尋統計摘要（分別顯示 `conflicts`、`decisions`、`propagations` 與 `max_rss_bytes` 各自的有效樣本數 `n`，缺失值維持 `—` 不補零）。`make test-experiment-analysis` 用合成資料與假 solver 檢查批次編排、分片續跑與報表錯誤處理。

## 從原始批次匯出碰撞

從專案根目錄指定含有 `manifest.json` 和 `runs.csv` 的批次目錄。預設寫入 `docs/experiments/<phase>/collisions.jsonl`，可用 `--output-dir DIR` 改指定輸出目錄。

```sh
make build/cnf_trace_driver
python3 -m scripts.export_collisions build/pilot-18/pilot-18
python3 -m scripts.export_collisions build/formal-18
python3 -m unittest discover -s tests -p test_export_collisions.py
```

工具要求兩份來源檔與已發布版本逐位元組相同，逐列核對 CSV 指定的 `<config>/<seed>/<attempt>/result.json`。只匯出時限內驗證成功的 SAT，並用 C 重算碰撞、工作狀態、壓縮輸出、A／B／C 和完整 Table 1 符合情況。全部核對成功後才替換 JSONL，按 config 和數值 seed 排序，每次成功各保留一行。來源有 ERROR 或未驗證的 SAT 時，沿用報表工具的規則中止匯出。
