# Table 2 輔助條件驗證報告

本報告調查 Sanadhya & Sarkar（2008）*Attacking Reduced Round SHA-256* 的 Table 2 與 §6.1。使用 Tables 3、4 的兩組已知訊息對，分別求值每一條輔助條件；**不把輔助條件失敗當成碰撞失敗，也不據此修訂原文或定案 C 組**。

來源：[原始論文](../references/2008-142.pdf)（Table 2：PDF p. 7；§6.1：pp. 7–8；碰撞向量：p. 9）、[既有碰撞測試](../../tests/test_literature_collisions.c)。原文取反線、上下標與位元索引均已對照 PDF 頁面。

## 1. 結果摘要

兩組訊息仍通過標準 IV 下的 18-step working-state 與 feed-forward output collision 檢查；既有 Table 1 完整路徑測試亦通過。**部分輔助條件失敗，沒有使這兩組碰撞失效。**

| 重點 | 實際結果 | 可支持的解釋 |
|---|---|---|
| Step 4 的明確數學式、Step 5 全部明確條件 | 四份訊息均成立 | 已知向量符合這些特定值條件 |
| Step 6 的 bit-index 歧義 | 字面 MSB 條件有兩份失敗；替代的 bits 9、18、29 四份均成立 | 索引替代值得查證，仍不是已確認勘誤 |
| Step 6 的 W5 下標 | W5 字面版本與 W6 替代版本，都沒有任一份訊息滿足全部六個 bits | 單改 W 下標不足以使整列符合已知向量 |
| Step 6、8 的原文 NOT／AND 式 | 每式各有兩份訊息失敗；依真實 IF 推導的 XOR 候選則四份均成立 | 原式並非這些已知碰撞所必須滿足的關係；候選仍需保留推導前提 |
| Step 8 的 W8 條件 | bits 6、9、18 四份均成立；bits 20、25、29 四份均失敗 | 不能把整列描述為「向量已通過」 |
| Step 4 的 carry | 明確 R4 分組下，P 位 carry-in 為 0、1、1，且各自等於 R4 bit | 可以有進位，同時保留預期差分；原文文字仍不能唯一形式化 |
| 原文共用 rest 的等式 | 四欄均無法重建真實 e4；逐訊息 rest 替代亦均失敗 | 單改成每份訊息各算一個 rest 仍不足以解決定義問題 |
| §6.1 末尾 6 條 W4 自由位元條件 | 原項因依賴 rest 定義記為 AMBIGUOUS；共用／逐訊息 rest_printed 版於 bits 10–17 全失敗（bits 26–28 於 Table 4 失敗）；以明確 R4 代入則四份訊息全部 13 個 bits 均成立 | 已知碰撞符合依完整非 W4 加總設定自由位元的啟發式，仍不視同原文 rest 的已確認勘誤 |

原文分類的計數為 **132 SATISFIED、16 VIOLATED、24 AMBIGUOUS**。這是展開位元後、逐訊息計算的表格欄位數；24 個歧義欄位來自六個原文項目（Table 2 三項與 §6.1 三組自由位元條件）乘四份訊息。此計數不能當作成功率、信心程度或條件重要性的評分。字面探查、替代解讀與觀察的計數另列於程式輸出，不合併為「Table 2 符合率」。

## 2. 驗證方式與結果分類

驗證程式為 [test_auxiliary_conditions.c](../../tests/test_auxiliary_conditions.c)，使用現有 `sha256_compress` 與 `sha256_trace`，不修改 SHA-256 核心。兩組訊息皆以 big-endian words 組成原始 512-bit blocks，使用共用標準 IV、18 steps、不加 padding。W16、W17 由真實 message schedule 計算。

每個條件分別對 Table 3 M1、Table 3 M2、Table 4 M1、Table 4 M2 求值；有多個 bit indices 的條件展開為逐 bit 結果。所有 `+` 保留模 2^32 加法；`NOT` 是單一 bit 取反，原表 `*` 為 AND。

| 分類 | 含義 |
|---|---|
| SATISFIED | 明確命名的條件／探查式在該訊息上成立 |
| VIOLATED | 該條件／探查式不成立；輸出左右兩側實際值，不視為執行錯誤 |
| AMBIGUOUS | 原文未給出唯一可執行語意；字面式與替代式另列，保留原項的此分類 |

「原文」「字面探查」「替代解讀」「觀察到的路徑行為」「carry 探查」是不同證據類型。替代式即使在四份訊息都成立，也不自動升格成作者定義或正式 C。

涉及 XOR differences 的項目屬**訊息對**的觀察；表格在同組 M1、M2 欄重複顯示同一 pair-level 結果，不代表有兩次獨立驗證。Steps 0–3、11–17 在原表沒有額外條件，不因此略過真實 SHA-256 運算。

程式只有在壓縮呼叫失敗、trace／碰撞前提不符、內部診斷不一致、參數或輸出錯誤時回傳非零；文獻條件的 VIOLATED、AMBIGUOUS 均允許正常結束。因此 `make test` 通過代表驗證程序正常，**不代表 Table 2 全部成立**。

## 3. Step 6：位元索引與 W5 下標

### 3.1 `e5[31]=1` 與後接的 `i=9,18,29`

原表同時印出 MSB 索引 31 與另一組索引 9、18、29，故原項保留為 AMBIGUOUS。程式另外列出：

- **字面探查：** `e5[31]=1`。
- **替代解讀：** `e5[j]=1`，逐一檢查 j=9、18、29。

不能用「後者在已知向量成立」證明作者一定想寫後者；它只能支持這是一個值得進一步查證的候選解讀。

### 3.2 Step 6／a 欄的 W5

原式為 `NOT W5[j] = (Sigma1(e5)+f5)[j]`，j=6、9、18、20、25、29。保留原下標 W5 作字面求值，另外以明確標籤驗證把 W5 改為 W6 的候選解讀。兩者都使用真實 32-bit 模加結果，不以 XOR 代替。

這個實驗可以區分「原式不符合向量」與「單改 W 下標是否足以使整列符合」；即使候選 W6 仍有失敗，也不能據此排除所有其他可能解讀。

## 4. 布林條件：字面矛盾與有理由的替代探查

### 4.1 同一份訊息上的字面條件不相容

Table 2 印出的三項為：

$$
e_4^{31}=1,\qquad e_5^{31}=1,\qquad
 e_4^{31}=(\neg e_5^{31})\land e_3^{31}.
$$

若把它們都施加於同一份訊息，第二項使第三項右側固定為 0，與第一項矛盾。這是簡單布林代入的結論，不是 SAT Solver 的搜尋結果，也不需要假設兩組特定碰撞向量。

但前提是把 Step 6 那個有索引歧義的印刷項讀成 MSB 條件。**這不等於證明作者原意中的條件集合無解。** 實際向量的 e3、e4、e5 值與各式求值均保留在逐條輸出中。

### 4.2 從真實 IF 定義推得的 XOR 候選式

這裡的替代探查有明確數學理由，而不是為了通過向量便任意換運算符號。對單一 bit，令 selector 為 x、中間輸入為 y、第三輸入為 z，則：

$$
IF(x,y,z)\oplus IF(\neg x,y,\neg z)=x\oplus y\oplus z.
$$

在 Table 1 的 Step 6、8 MSB 輸入模式中，selector 與第三輸入同時翻轉，中間輸入不變；若要求 IF 的 MSB 輸出差分為 0，就得到 `y = x XOR z`。代入 register shifts，可形成：

- Step 6：`e4[31] = e5[31] XOR e3[31]`。
- Step 8：`e6[31] = e7[31] XOR e5[31]`。

程式將這兩式列為**依 Table 1 輸入模式推導的替代條件**，並另外檢查實際 IF 輸出的 pair-level MSB 差分。它們與原文 NOT／AND 乘積式分開記錄；即使候選式成立，也不能宣稱已取得原文勘誤，更不能在 A/B 關閉時不檢查前提就沿用上述推導。

## 5. Step 4：實際差分與 carry 語意必須分開

### 5.1 原表的文字敘述仍為 AMBIGUOUS

Table 2 的 e 欄要求 bits 9、18、29 的 message differences 傳入 e4，卻沒有直接給出完整 carry 方程式。因此原敘述仍記為 AMBIGUOUS；程式另列 `Delta e4` 的實際 mask 與相關 bits，作為已知訊息對遵循 Table 1 的觀察，不能把此觀察視為完整 carry 規格。

### 5.2 明確定義用來探查的加法分組

依真實 SHA-256 定義，對每份訊息各自定義：

$$
R_4=d_3+\Sigma_1(e_3)+IF(e_3,f_3,g_3)+h_3+K_4,
\qquad e_4=R_4+W_4 \pmod{2^{32}}.
$$

R4 是**本驗證程式明示的分組**，不是把它當成原文 `rest` 已獲確認的本意。程式確認重建的總和等於 trace 的 e4，再依這個二輸入加法逐 bit 計算 carry-in、carry-out。Carry 是此分組的診斷值，不宣稱等於任何 encoder 未來選用的所有中間 adder carries。

對 R4+W4 的 bit j，若 `carry_in[j] = R4[j]`，該 bit 的 carry-out 就不受 W4[j] 值影響。這可以用來探查作者談的「差分不繼續往高位擴散」；它允許 carry 為 1，並非要求所有 carry 都為 0。

程式分別探查：

- P={9,18,29}：Table 1 中 e4 的目標差分位置。
- Q={6,20,25}：§6.1 某段文字提及、但與前後目標位置不一致的另一組位置。

兩組候選式與實際 carry 值分開輸出。它們只對這個已定義的 R4 分組有意義，不直接解決原文 `rest` 的歧義。

### 5.3 原文 rest 的字面式也單獨檢查

§6.1 的印刷式為：

$$
rest_{printed}=\Sigma_1(e_3)+IF(e_3,f_3,g_3)+h_4+K_4.
$$

它與真實 e4 的分組相較，省略 d3，且使用 h4 而非 h3。原文把同一個未加 prime 的 rest 用在兩份訊息的等式，所以字面探查使用各組 M1 的 rest_printed，同時去算 `rest_printed+W4` 與 `rest_printed+W′4`。四欄的結果分別為 `516ae38b`、`6f76e14b`、`ac36a1eb`、`ce4aa42b`，皆與各自真實 e4 不同。

另外將「每份訊息各算自己的 rest_printed」列為替代解讀；四欄的和為 `516ae38b`、`7166e18b`、`ac36a1eb`、`cc3aa3eb`，也都失敗。這兩種解讀不能混標，尤其 M2 的實際值不同，即使 SATISFIED／VIOLATED 統計一樣，也必須分開保留。不因為這些式子無法重建 e4，就修改 SHA-256 核心或偷偷修正原式。

### 5.4 §6.1 末尾的 6 條 $W_4$ 自由位元條件

PDF p. 8 末尾另列出 6 條編號條件（依目標位元為 0 或 1 成對給出），用以提高進位符合預期的機率：

1. (1–2) `W4[i] = rest[9]`，`i = 7, 8`；
2. (3–4) `W4[i] = rest[18]`，`i = 10, 11, ..., 17`；
3. (5–6) `W4[i] = rest[29]`，`i = 26, 27, 28`。

正文前言同時提及設定 $W_4$ 與 $W'_4$ 的自由位元，而編號式本身印出未加 prime 的 $W_4$ 與 `rest`（在兩組已知碰撞向量上，這 13 個位置均滿足 $\Delta W_4^i = 0$）。由於條件直接依賴定義不一致的 `rest`，這三組原項在「原文」分類中記為 AMBIGUOUS，並於後續分類分開以三種 `rest` 來源逐 bit 探查（每種 13 bits × 4 份訊息 = 52 欄）：

- **字面探查（共用未加 prime 的 `shared_rest_printed`）：** 使用各組 M1 的 `rest_printed`。bits 7–8 四份成立；bits 10–17 四份均失敗；bits 26–28 在 Table 3 成立、在 Table 4 失敗（14 SATISFIED、38 VIOLATED）。
- **替代解讀（逐訊息 `per_msg_rest_printed`）：** 每份訊息各取自己的 `rest_printed`。在兩組已知向量上，M1 與 M2 的 `rest_printed` 於 bits 9、18、29 恰好同值，因此結果同為 14 SATISFIED、38 VIOLATED，仍與共用版分開列示。
- **替代解讀（明確定義的 `R4`）：** 以每份訊息的完整非 $W_4$ 加總 `R4` 代入，四份訊息在全部 13 個 bits 上皆成立（`R4[9]=0` 對應 `W4[7..8]=00`；`R4[18]=1` 對應 `W4[10..17]=11111111`；`R4[29]=1` 對應 `W4[26..28]=111`；52 SATISFIED、0 VIOLATED）。

此對比顯示兩組已知碰撞完全符合以完整非 $W_4$ 加總計算的自由位元啟發式，但這仍屬替代解讀的實證觀察，不代表已確認原文勘誤或已決定將這 6 條納入正式 C 組。

## 6. 可重現方式與研究邊界

在 repository root 執行：

```sh
make test
make run-test_auxiliary_conditions
./build/test_auxiliary_conditions --report > build/table2_auxiliary_conditions.md
```

第一個命令包含既有 SHA-256、文獻碰撞及 hashlib 交叉檢查；第二個只執行本調查；第三個重建下方的程式輸出。此文件的前半部是人工整理的語意與解釋，後半部為程式產生的逐條證據。

本調查沒有產生新碰撞、沒有進行 CNF 編碼，也沒有決定 C 要套用於 M、M′ 或兩者。原文條件不符合這些向量，可能反映條件較強、原文符號問題或語意未明；不能只靠一次失敗判定是哪一種原因。

## 7. 實際執行與獨立核對

本次已編譯並執行驗證，結果如下：

| 檢查 | 結果 |
|---|---|
| `make test` | 通過：既有 SHA-256 C tests、兩組已知 collision／Table 1 路徑、新診斷程式、hashlib 206 個訊息交叉檢查（seed=256） |
| 預設診斷與 `--report` | 皆以 exit 0 正常完成，即使報告中存在 VIOLATED／AMBIGUOUS |
| `--unknown` | exit 1，印出 usage |
| stdout 不可寫的錯誤路徑 | exit 1，印出輸出失敗診斷 |
| 獨立算術交叉核對 | 以另外取得的 reference trace 及 Python 整數／bit 運算，核對全部 436 個已求值欄位（其中 24 個 carry 欄位、156 個 §6.1 自由位元探查欄位）的左右值與狀態；另核對 24 個原文歧義分類欄位 |
| 程式與原頁審查 | 獨立交叉審查核對取反、索引、模加、§6.1 編號條件與來源分類；共用 rest、逐訊息代入與 R4 替代均已分開 |

上述交叉核對共用同一份 SHA-256 參考實作產生 trace，所以不是另一套完全獨立的 SHA-256 實作。它主要檢查新診斷程式是否取錯 step、bit、運算或狀態標籤；完整 hash 的既有交叉檢查另由 hashlib 提供。

未驗證的範圍包括作者真正意圖的勘誤、其他碰撞向量、條件對所有訊息的充分／必要性與 C 組可行性。以下輸出只針對兩組已知向量；不以「候選式通過」替代來源確認。

## 8. 逐條、逐 bit 的程式輸出

以下內容由 `build/test_auxiliary_conditions --report` 產生，保留實際值及原文／字面／替代／觀察四個分類。原文有歧義的多-bit 項目先保留原項分類，其可執行字面版本在下一分類逐 bit 展開。

<!-- BEGIN GENERATED AUXILIARY OUTPUT -->
Source: Sanadhya & Sarkar (2008), docs/references/2008-142.pdf, Table 2 (p.7) and section 6.1 (pp.7-8); vectors from Tables 3/4 (p.9). No condition has been silently corrected. No final Group C definition or CNF encoding is selected.

Reproduce: `make build/test_auxiliary_conditions` then `build/test_auxiliary_conditions --report`. Default invocation prints only counts for make test.

### Original Table 2 and section 6.1 conditions

| Step | 原文條件／明確標示之探針 | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 | 備註 |
|---|---|---|---|---|---|---|
| 4 | b3[i] = c3[i]; i=31 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Table 2 MAJ |
| 4 | f3[i] = g3[i]; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 4 | NOT W4[i] = Sigma0(a3)[i]; i=9 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | NOT W4[i] = Sigma0(a3)[i]; i=18 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | NOT W4[i] = Sigma0(a3)[i]; i=29 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | NOT W4[i] = Sigma1(e3)[i]; i=6 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | NOT W4[i] = Sigma1(e3)[i]; i=20 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | NOT W4[i] = Sigma1(e3)[i]; i=25 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 4 | bit differences Delta W4[i], i=9,18,29 propagate into e4 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | Table 2 e is prose; no unique carry predicate. Pair probes below. |
| 4 | sec 6.1 (1-2): W4[i] = rest[9]; i=7,8 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below. |
| 4 | sec 6.1 (3-4): W4[i] = rest[18]; i=10..17 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below. |
| 4 | sec 6.1 (5-6): W4[i] = rest[29]; i=26,27,28 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below. |
| 5 | a4[i] = NOT c4[i]; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 MAJ |
| 5 | e4[i] = 1; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 5 | e3[i] = f3[i]; i=9 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Table 2 IF; printed step-3 indices retained |
| 5 | e3[i] = f3[i]; i=18 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF; printed step-3 indices retained |
| 5 | e3[i] = f3[i]; i=29 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF; printed step-3 indices retained |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=3 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=4 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=7 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=12 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=16 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=18 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=23 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=25 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 5 | NOT W5[i] = Sigma1(e4)[i]; i=30 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Table 2 a |
| 6 | a5[i] = b5[i]; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 MAJ |
| 6 | e5[31] = 1; followed by i=9,18,29 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | Conflicting bit indices; literal MSB and alternative P probes below. |
| 6 | e4[31] = (NOT e5[31]) AND e3[31]; i=31 | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | SATISFIED (1=1) | Literal printed product; actual e3/e4/e5 words below |
| 6 | NOT W5[i] = (Sigma1(e5)+f5)[i]; i=6,9,18,20,25,29 | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | AMBIGUOUS | W5 is printed in step 6; literal W5 and alternative W6 probes below. |
| 7 | e6[i] = 1; i=9 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 7 | e6[i] = 1; i=18 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 7 | e6[i] = 1; i=29 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 7 | e6[i] = 1; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 8 | e6[31] = (NOT e7[31]) AND e5[31]; i=31 | VIOLATED (1=0) | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | Literal printed product; actual e5/e6/e7 words below |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=6 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (0=0) | Addition is modulo 2^32, then bit extraction |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=9 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (1=1) | Addition is modulo 2^32, then bit extraction |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=18 | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (1=1) | Addition is modulo 2^32, then bit extraction |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=20 | VIOLATED (1=0) | VIOLATED (0=1) | VIOLATED (0=1) | VIOLATED (1=0) | Addition is modulo 2^32, then bit extraction |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=25 | VIOLATED (0=1) | VIOLATED (1=0) | VIOLATED (0=1) | VIOLATED (1=0) | Addition is modulo 2^32, then bit extraction |
| 8 | NOT W8[i] = (Sigma1(e7)+h7)[i]; i=29 | VIOLATED (0=1) | VIOLATED (1=0) | VIOLATED (0=1) | VIOLATED (1=0) | Addition is modulo 2^32, then bit extraction |
| 9 | e8[i] = 1; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |
| 10 | e9[i] = 1; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Table 2 IF |

Steps 0-3 and 11-17 have no additional conditions in Table 2. Their SHA-256 rounds are still executed.

### Literal probes of ambiguous entries

| Step | 原文條件／明確標示之探針 | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 | 備註 |
|---|---|---|---|---|---|---|
| 6 | LITERAL: e5[31] = 1; i=31 | VIOLATED (0=1) | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (0=1) | Does not resolve the trailing i list |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=6 | SATISFIED (0=0) | VIOLATED (0=1) | VIOLATED (1=0) | SATISFIED (1=1) | Printed W5 retained, not silently corrected |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=9 | SATISFIED (0=0) | VIOLATED (0=1) | VIOLATED (0=1) | SATISFIED (0=0) | Printed W5 retained, not silently corrected |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=18 | VIOLATED (0=1) | VIOLATED (1=0) | VIOLATED (0=1) | VIOLATED (1=0) | Printed W5 retained, not silently corrected |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=20 | VIOLATED (1=0) | SATISFIED (1=1) | SATISFIED (0=0) | VIOLATED (0=1) | Printed W5 retained, not silently corrected |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=25 | SATISFIED (0=0) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (0=1) | Printed W5 retained, not silently corrected |
| 6 | LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]; i=29 | VIOLATED (1=0) | SATISFIED (1=1) | VIOLATED (0=1) | SATISFIED (0=0) | Printed W5 retained, not silently corrected |
| 4 | LITERAL p.8: shared unprimed rest+W4(or W4') = e4(or e4') | VIOLATED (516ae38b=988c6681) | VIOLATED (6f76e14b=b8886481) | VIOLATED (ac36a1eb=90ab14eb) | VIOLATED (ce4aa42b=b0af16eb) | The printed identities share M1's rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4 for both messages |
| 4 | LITERAL sec 6.1 (1-2): W4[i] = shared_rest_printed[9]; i=7 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (1-2): W4[i] = shared_rest_printed[9]; i=8 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=10 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=11 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=12 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=13 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=14 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=15 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=16 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (3-4): W4[i] = shared_rest_printed[18]; i=17 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (5-6): W4[i] = shared_rest_printed[29]; i=26 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (5-6): W4[i] = shared_rest_printed[29]; i=27 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |
| 4 | LITERAL sec 6.1 (5-6): W4[i] = shared_rest_printed[29]; i=28 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message |

### Alternative interpretations (not corrections)

| Step | 原文條件／明確標示之探針 | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 | 備註 |
|---|---|---|---|---|---|---|
| 4 | ALTERNATIVE p.8: each message's own rest expression+W4 = e4 | VIOLATED (516ae38b=988c6681) | VIOLATED (7166e18b=b8886481) | VIOLATED (ac36a1eb=90ab14eb) | VIOLATED (cc3aa3eb=b0af16eb) | Per-message substitution; differs from the printed shared-unprimed-rest identities; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (1-2): W4[i] = per_msg_rest_printed[9]; i=7 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (1-2): W4[i] = per_msg_rest_printed[9]; i=8 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=10 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=11 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=12 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=13 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=14 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=15 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=16 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = per_msg_rest_printed[18]; i=17 | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = per_msg_rest_printed[29]; i=26 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = per_msg_rest_printed[29]; i=27 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = per_msg_rest_printed[29]; i=28 | SATISFIED (1=1) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (1=0) | Per-message printed rest substitution; no d3 term restored |
| 4 | ALTERNATIVE sec 6.1 (1-2): W4[i] = R4[9]; i=7 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (1-2): W4[i] = R4[9]; i=8 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=10 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=11 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=12 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=13 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=14 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=15 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=16 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (3-4): W4[i] = R4[18]; i=17 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = R4[29]; i=26 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = R4[29]; i=27 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 4 | ALTERNATIVE sec 6.1 (5-6): W4[i] = R4[29]; i=28 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest |
| 6 | ALTERNATIVE: e5[i] = 1; i=9 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Use the printed i list in place of superscript 31; not author-confirmed |
| 6 | ALTERNATIVE: e5[i] = 1; i=18 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Use the printed i list in place of superscript 31; not author-confirmed |
| 6 | ALTERNATIVE: e5[i] = 1; i=29 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Use the printed i list in place of superscript 31; not author-confirmed |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=6 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | Change only W5 to W6; not an adopted correction |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=9 | VIOLATED (1=0) | VIOLATED (0=1) | VIOLATED (0=1) | VIOLATED (1=0) | Change only W5 to W6; not an adopted correction |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=18 | SATISFIED (1=1) | SATISFIED (0=0) | VIOLATED (0=1) | VIOLATED (1=0) | Change only W5 to W6; not an adopted correction |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=20 | SATISFIED (0=0) | SATISFIED (1=1) | VIOLATED (1=0) | VIOLATED (0=1) | Change only W5 to W6; not an adopted correction |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=25 | SATISFIED (0=0) | SATISFIED (1=1) | SATISFIED (0=0) | SATISFIED (1=1) | Change only W5 to W6; not an adopted correction |
| 6 | ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]; i=29 | SATISFIED (0=0) | SATISFIED (1=1) | VIOLATED (0=1) | VIOLATED (1=0) | Change only W5 to W6; not an adopted correction |
| 6 | DERIVED ALTERNATIVE: e4[i] = e5[i] XOR e3[i]; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Under Table 1 MSB toggles of Ch first/third inputs: zero output difference iff y=x XOR z |
| 8 | DERIVED ALTERNATIVE: e6[i] = e7[i] XOR e5[i]; i=31 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Path-conditioned derivation only, not a replacement for the printed product |

### Observed path and carry probes

| Step | 原文條件／明確標示之探針 | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 | 備註 |
|---|---|---|---|---|---|---|
| 4 | OBSERVED: Delta e4[i] = Delta W4[i]; i=9 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Pair-level observation repeated in each pair's two columns; not a carry interpretation |
| 4 | OBSERVED: Delta e4[i] = Delta W4[i]; i=18 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Pair-level observation repeated in each pair's two columns; not a carry interpretation |
| 4 | OBSERVED: Delta e4[i] = Delta W4[i]; i=29 | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | SATISFIED (1=1) | Pair-level observation repeated in each pair's two columns; not a carry interpretation |
| 4 | OBSERVED: full Delta e4 = 0x20040200 | SATISFIED (Delta=20040200) | SATISFIED (Delta=20040200) | SATISFIED (Delta=20040200) | SATISFIED (Delta=20040200) | Table 1 mask, not a formalization of Table 2 prose |
| 4 | PROBE: carry_in(R4+W4,9) = R4[9] | SATISFIED (cin=0,Rbit=0,cout=0) | SATISFIED (cin=0,Rbit=0,cout=0) | SATISFIED (cin=0,Rbit=0,cout=0) | SATISFIED (cin=0,Rbit=0,cout=0) | P positions from surrounding explanation; R4 is explicitly defined below, not original rest |
| 4 | PROBE: carry_in(R4+W4,18) = R4[18] | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | P positions from surrounding explanation; R4 is explicitly defined below, not original rest |
| 4 | PROBE: carry_in(R4+W4,29) = R4[29] | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | P positions from surrounding explanation; R4 is explicitly defined below, not original rest |
| 4 | PROBE: carry_in(R4+W4,6) = R4[6] | VIOLATED (cin=1,Rbit=0,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | VIOLATED (cin=1,Rbit=0,cout=0) | SATISFIED (cin=1,Rbit=1,cout=1) | Q positions printed in one p.8 sentence; separate probe, not a correction |
| 4 | PROBE: carry_in(R4+W4,20) = R4[20] | SATISFIED (cin=0,Rbit=0,cout=0) | VIOLATED (cin=0,Rbit=1,cout=1) | SATISFIED (cin=0,Rbit=0,cout=0) | VIOLATED (cin=0,Rbit=1,cout=1) | Q positions printed in one p.8 sentence; separate probe, not a correction |
| 4 | PROBE: carry_in(R4+W4,25) = R4[25] | VIOLATED (cin=1,Rbit=0,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | SATISFIED (cin=1,Rbit=1,cout=1) | VIOLATED (cin=1,Rbit=0,cout=1) | Q positions printed in one p.8 sentence; separate probe, not a correction |
| 6 | OBSERVED: Ch input-pair output XOR at MSB = 0; i=31 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Pair-level actual Ch observation, not the printed product relation |
| 8 | OBSERVED: Ch input-pair output XOR at MSB = 0; i=31 | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | SATISFIED (0=0) | Pair-level actual Ch observation, not the printed product relation |
| 6 | LITERAL CONJUNCTION: e4[31]=1 AND e5[31]=1 AND printed step-6 product; i=31 | VIOLATED (0=1) | VIOLATED (0=1) | VIOLATED (0=1) | VIOLATED (0=1) | False is investigation data, not a regression failure; e5[31] source remains ambiguous |

### Intermediate values and scope

All words below are eight-digit hexadecimal, computed from the real trace. Step i denotes state after step i; NOT is bit negation; + is addition modulo 2^32.

| Quantity | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 |
|---|---|---|---|---|
| e3 | `e7fcb4a6` | `67fcb4a6` | `24259460` | `a4259460` |
| e4 | `988c6681` | `b8886481` | `90ab14eb` | `b0af16eb` |
| e5 | `762defb9` | `f62defb9` | `bc3cba20` | `3c3cba20` |
| e6 | `abfcd212` | `abfcd212` | `a43d9f76` | `a43d9f76` |
| e7 | `86476380` | `06476380` | `6b45de31` | `eb45de31` |
| W4 | `5ee7fe4d` | `7cf3fc0d` | `1da3fc3d` | `3fb7fe7d` |
| W5 | `53c5b764` | `1140a7fc` | `a11f7a02` | `e39a6a9a` |
| W6 | `2bf20d44` | `09e60f04` | `bb463b64` | `99523924` |
| W8 | `63a07869` | `41b47a29` | `323ecf28` | `102acd68` |
| Sigma1(e5)+f5 | `9c8e1539` | `be9a1379` | `69657a0c` | `8b597c4c` |
| Sigma1(e7)+h7 | `ea447ba2` | `0c3079e2` | `321a7c61` | `542e7e21` |
| R4 (full non-W4 sum) | `39a46834` | `3b946874` | `730718ae` | `70f7186e` |
| Printed rest expression evaluated per message (alternative substitution) | `f282e53e` | `f472e57e` | `8e92a5ae` | `8c82a56e` |
| Shared unprimed rest in literal p.8 identities | `f282e53e` | `f282e53e` | `8e92a5ae` | `8e92a5ae` |
| Ch(e,f,g) output used in step 6 | `91dc7687` | `b1d87487` | `90291460` | `b02d1660` |
| Ch(e,f,g) output used in step 8 | `f26cce39` | `f26cce39` | `b43dbe30` | `b43dbe30` |

R4 := d3 + Sigma1(e3) + Ch(e3,f3,g3) + h3 + K4, with K4=0x3956c25b. The program checks e4=R4+W4 for each message. Carry probes use only this explicit grouping. The printed p.8 rest omits d3, uses h4, and is reused between messages despite differing Sigma1(e3); the literal identity probe uses the shared M1/unprimed value. The per-message substitution is a separate alternative. We do not identify either expression with R4 or adopt a repair.

SATISFIED/VIOLATED cells show actual (lhs=rhs) bits. AMBIGUOUS is a source classification, not an unknown execution result. Ambiguous originals stay ambiguous even when a literal probe can run. A pair-level result is intentionally repeated in M1/M2 columns. The program evaluates every value condition separately for each message without deciding which copy a future C group should constrain.

Exhaustive three-bit check of the literal conjunction: 0 of 8 assignments satisfy it. This does not determine the author's intended correction.

### Counts

Counts are per-message evaluations, including each expanded bit; categories must not be merged into a conformity score.

- Original Table 2 and section 6.1 conditions: SATISFIED=132, VIOLATED=16, AMBIGUOUS=24.
- Literal probes of ambiguous entries: SATISFIED=26, VIOLATED=58, AMBIGUOUS=0.
- Alternative interpretations (not corrections): SATISFIED=100, VIOLATED=52, AMBIGUOUS=0.
- Observed path and carry probes: SATISFIED=42, VIOLATED=10, AMBIGUOUS=0.

Both distinct standard-IV 18-step working/output collision prerequisites passed. Auxiliary violations and ambiguities do not invalidate those collisions.

<!-- END GENERATED AUXILIARY OUTPUT -->
