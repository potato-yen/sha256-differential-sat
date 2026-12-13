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

**試跑建議**是每組 5 個共用 seeds、每次 60 秒，共 40 次，單工求解時間上限 40 分鐘。每個 seed 跑全八組，用固定且獨立於 solver seed 的亂數種子打散同一區塊內的執行順序，保存實際順序。確認 Kissat 接受 seed 設定，並觀察不同 seeds 的搜尋統計是否有變化。試跑用來檢查資源上限、輸出解析與兩個主要指標的辨識力。試跑前須通過上述驗證。

正式實驗前固定 Kissat 版本或執行檔雜湊、選項、CPU／OS、併行度、timeout、記憶體上限、配置順序的亂數種子與正式 seeds 清單。沿用提案的每組約 30–100 seeds 規模，依試跑和總預算決定；使用與試跑分開的 seeds。以每組 30 個 seeds、每次 300 秒為例，求解階段的單工上限是 `8 × 30 × 300 秒 = 20 小時`。例中的數值供排程估算，正式上限留待試跑決定。

按 `(config, seed)` 保留一筆紀錄，包含 Git revision、CNF 與映射雜湊、變數／子句數、CNF 生成時間、Kissat 選項、資源上限、執行順序、solver wall-clock 時間及驗證時間。分別記錄 `SAT`、`UNSAT`、`UNKNOWN` 和 `TIMEOUT`，另外保留程序或驗證錯誤。若可取得，保留 conflicts、decisions、propagations 和最大的記憶體用量。計時與 timeout 共用同一個 solver wall-clock 口徑，CNF 生成、解碼及 C 驗證另行計時。

## 結果分析

- **成功率**為時限內取得且通過 C 驗證的碰撞次數，除以該組的量測次數。**PAR2** 對成功筆使用實際求解秒數，其餘筆使用兩倍 timeout，再取平均。另呈現各組的結果狀態計數與時間分布。完整 Table 1 及選定 C 的符合率以驗證成功的碰撞為分母，零成功時標為不適用。
- **主效應與交互作用**以共用 seed 做配對。估計 A 的主效應時，在每個 seed 內比較 `100−000`、`101−001`、`110−010`、`111−011`，再取平均。估計 A×B 時，比較 B 開啟與關閉時 A 的效應，並在 C 的兩種狀態下取平均。成功率用百分點、PAR2 用秒呈現。若採用 bootstrap 區間，以 seed 為重抽樣單位，保留每個 seed 的八組觀測。分析方法在正式量測前固定。
- **解讀範圍**限於固定的 18-step 模型、編碼與資源。共用 timeout 下全部或多數配置都逾時，表示該預算下測得的辨識力有限。若啟用提案的 `000 → 010 → 110 → 111` 四組備案，僅報告沿此順序加入條件時的探索性差異。［[提案的八組設計與縮減備案](proposal/Inforrmation_Security_Final_Proposal.tex#L179)］
