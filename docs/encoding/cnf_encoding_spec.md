# 18-step SHA-256 CNF 編碼規格

## 產生檔案

在專案根目錄使用 Python 3.9 以上版本執行。

```sh
python3 -m encoder build/cnf-18
make test
make test-cnf-kissat KISSAT=/path/to/kissat
```

第一個命令建立指定的新目錄，輸出 `abc-000.cnf` 至 `abc-111.cnf` 與一份共用的 `mapping.json`。若輸出路徑已存在，命令回傳非零，並保留該路徑的內容。命令成功退出後即可讀取整批檔案。相同編碼版本的重複產出逐位元組一致。

## 模型與子句配置

兩份獨立的 512-bit 原始區塊各使用同一標準 IV，執行 SHA-256 壓縮 steps 0–17。初始狀態的步號為 −1，`after_step[t]` 為第 `t` 步執行後的狀態。基礎 CNF 以一個 OR 要求原始區塊至少一位不同，並要求步後狀態 17 的 256 位元相等。在固定 IV 下，工作狀態相等與 feed-forward 相等互為充要條件。此模型使用單區塊壓縮，無 padding。 [FIPS 180-4 §6.2.2](https://doi.org/10.6028/NIST.FIPS.180-4) · [C 參考介面](../../include/sha256.h)

編碼以雙向布林關係描述 gates，位元重排以 literal 別名表示，32-bit 模加使用串接的二輸入 ripple-carry，捨棄最高位 carry-out。排程由 `W0..W15` 計算 `W16/W17`。每一步 `T1` 先計算 `h[t-1] + Sigma1(e[t-1])` 的模加，再依序加上 Ch、`K[t]`、`W[t]`，第 8 步的第一個部分和也直接供 C 組引用。 [壓縮電路](../../encoder/compression.py)

| 區段 | 條件 | 子句數 |
|---|---|---:|
| 基礎 | 兩份壓縮運算、原始區塊不等及最終工作狀態相等 | 149,402 |
| A | Table 1 所有步的 `ΔW`，含 W16/W17 | 1,152 |
| B | Table 1 所有步的步後 `Δa`、`Δe`。其餘暫存器的差分由移位關係推出 | 2,304 |
| C | 下列 32 條原文位元條件各施加於 M1 與 M2，含每份 7 條 unit、25 條二元關係 | 114 |

檔名三位元由左至右對應 A、B、C，`1` 表示附加。所有檔案皆有 **23,033 個變數**，clauses 依基礎、A、B、C 的順序寫入，保留相同的基礎前綴與原始編號。固定 XOR 差分以兩條二元 clauses 表示，C 的等式與不等式同樣使用二元 clauses，固定位元用 unit clause。保留完整 A/B 條件，包括可由其他條件推出的限制。 [Table 1](../references/2008-142.pdf#page=6) · [約束實作](../../encoder/collision.py)

### C 組來源

每列為原文 Table 2 所列歸屬。等式中的暫存器下標使用步後值。每個多位元條件依索引展開，對兩份訊息各套用一次。 [原文 Table 2](../references/2008-142.pdf#page=7) · [逐位元查核與排除依據](../validation/table2_auxiliary_conditions.md)

| Table 2 Step | 位元條件 |
|---|---|
| 4 | `b3[31] = c3[31]`、`f3[31] = g3[31]`；`¬W4[i] = Sigma0(a3)[i]`（9、18、29）；`¬W4[i] = Sigma1(e3)[i]`（6、20、25）。 |
| 5 | `a4[31] = ¬c4[31]`、`e4[31] = 1`；`e3[i] = f3[i]`（9、18、29）；`¬W5[i] = Sigma1(e4)[i]`（3、4、7、12、16、18、23、25、30）。 |
| 6 | `a5[31] = b5[31]`。 |
| 7 | `e6[i] = 1`（9、18、29、31）。 |
| 8 | `¬W8[i] = (Sigma1(e7) + h7)[i]`（6、9、18），先取 32-bit 模加，再取 bit。 |
| 9、10 | `e8[31] = 1`、`e9[31] = 1`。 |

## DIMACS 與 mapping 契約

檔案使用 ASCII 與 LF。每份 CNF 以 `c abc <mask>`、`c mapping_sha256 <hex>` 兩行註解開頭，再寫 `p cnf N K` 和恰好 `K` 行以 `0` 結尾的 clauses。註解中的雜湊是 `mapping.json` 完整檔案 bytes 的 SHA-256。mapping 內的 `base_body_sha256` 則是 `abc-000.cnf` 去掉兩行註解與 header 後的 SHA-256，包含最後一個 LF。

| JSON 欄位 | 值與用途 |
|---|---|
| `schema_version`、`encoding_version` | 都是整數 `1`。前者對應 mapping 結構，後者對應變數配置、基礎子句與附加組。 |
| `steps`、`iv` | `18`、`"sha256-standard"`。 |
| `word_bit_order`、`block_byte_order` | `"lsb0"`、`"big-endian"`。 |
| `nvars`、`true_literal` | DIMACS 變數上限 `23033`，以及基礎 CNF 固定為真的變數 `1`。`-1` 代表常數假。 |
| `messages.M1`、`messages.M2` | 兩份訊息各有下列觀測點。 |
| `W[t][j]` | 排程 word `t = 0..17` 的 bit `j`。前 16 words 的 512 個 literal 都是正向、獨立的輸入變數。 |
| `after_step[t].<register>[j]` | 執行第 `t = 0..17` 步後的 `a` 至 `h` 各暫存器。 |
| `Sigma0[t][j]`、`Sigma1[t][j]` | 第 `t = 0..17` 步以步前的 `a`、`e` 分別求出的 Σ 值。 |
| `step8_h_plus_sigma1[j]` | 第 8 步的 `(h7 + Sigma1(e7)) mod 2^32`。 |

32-bit 陣列的索引 `j = 0..31` 對應由低到高的位元。元素為有號 DIMACS literal。多個語意位置可共用同一個 literal，例如因為暫存器移位。整合程式應依 mapping 查 ID，並用版本與雜湊配對 CNF。

## Kissat 串接與驗證

1. 將所選 CNF 交給 Kissat。辨識 solver 的 SAT、UNSAT、UNKNOWN 與外部 timeout。取得 SAT witness 時，讀取所有 `v` 行的有號整數，`0` 作結尾，依變數 ID 儲存賦值。
2. 分別遍歷 M1、M2 的 `W[0..15]`，由 literal 的絕對值查賦值，再套用正負極性。每個 word 以 `sum(bit[j] * 2^j)` 還原，每字輸出 4 bytes big-endian，得到兩個 64-byte blocks。缺少必要賦值、同一變數有衝突賦值或 mapping 不符時，回報輸入或 witness 錯誤。
3. 將兩份區塊交給 C 的 `sha256_compress`，以 `{18, NULL}` 選擇標準 IV 和 18 steps。驗證區塊確實不同，八字 working state 與八字 feed-forward 輸出均相等，再以 trace 核對啟用的約束。

`make test` 包含 C 參考測試、基本閘真值表、模加、DIMACS/mapping 一致性、A/B/C 每條子句與來源的比對，以及兩組文獻向量的完整 witness 檢查。`make test-cnf-kissat` 加跑兩個已知碰撞對 × 八種配置（預期 16 次 SAT）、相同區塊與已知末態不同區塊（預期 UNSAT），以及獨立電路的 trace 比對和反例查詢。這些都是固定輸入的正確性測試。 [Kissat 4.0.4](https://github.com/arminbiere/kissat/releases/tag/rel-4.0.4) · [測試程式](../../tests/test_cnf.py)
