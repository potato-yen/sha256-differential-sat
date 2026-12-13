# Alamgir 等人（2024）公開結果驗證

本次獨立驗證了論文附錄已發表的 38-step semi-free-start 碰撞，並以 Table 3 的公開計數重算成功率。驗證用的兩個區塊與共同 chaining value 都來自論文。成功率來自作者的量測，求解時間與新碰撞搜尋未重跑。［[原文 §6.2](https://arxiv.org/html/2406.20072v1#S6.SS2)、[論文 PDF](../references/paper5.pdf)］

## 已發表的 38 步碰撞

Table 4 的 `h0` 後半段印為 `6f4c0d98 897dd98c 592ba6ad 2aa5e80`，其中最後一欄只有七個十六進位數字。直接將這四欄各自讀成 32-bit word 時，兩個區塊的輸出不同。Table 5 將初始狀態 `E[-1]` 至 `E[-4]` 逐一列成 32-bit 值，可確認前導零位於後半段的開頭。依 Table 5 的字界，`h0` 的後四個字是 `06f4c0d9 8897dd98 c592ba6a d2aa5e80`。［[Table 4 與 Table 5](../references/paper5.pdf#page=17)、[C 驗證程式](../../tests/test_alamgir2024.c)］

用這個共同 chaining value，對 Table 4 兩個相異的原始區塊各執行 38 步 `sha256_compress`，兩個工作狀態相等，feed-forward 輸出也都等於 Table 4 的 `h1`。

```text
d0e019f7 408269d3 24296a7b 30df8e7f 95d2bff8 34e2bca6 6c50a294 ddb4254a
```

另以一次性 trace 比對，核對了 Table 5 的 38 步、每步 `A`、`E`、`W` 三個字，共 3,648 組 bit pair，全部符合公開表格。C 回歸測試的對照組保留三個輸出相異的情況，分別採用 Table 4 字面初始值、38 步標準 IV，以及 Table 5 初始值下的 64 步壓縮。

## Table 3 成功率

原實驗在每個步數與 solver 設定上執行 10 次，每次上限 500,000 秒。下表合計 20–38 步共 19 個設定，每個 solver 各 190 次。各步數及起點的難度不同，合計值是這批公開結果的描述統計。［[論文 §6.2](https://arxiv.org/html/2406.20072v1#S6.SS2)、[重算程式](../../scripts/summarize_alamgir2024.py)］

| Solver 設定 | 成功次數 | 合計成功率 | 38 步成功次數 |
| --- | ---: | ---: | ---: |
| 原版 CaDiCaL | 80/190 | 42.1% | 0/10 |
| 加入 propagation | 137/190 | 72.1% | 3/10 |
| 加入 propagation 與 inconsistency blocking | 133/190 | 70.0% | 4/10 |

在 propagation 基礎上加入 blocking，19 個步數中有 2 個的成功次數增加、4 個減少、13 個相同。例如 30 步的成功次數由 9/10 降至 7/10，Figure 3 中最快一次的時間卻縮短。Table 3 提供成功計數，Figure 3 提供成功樣本的最短時間，缺少逐 seed 的時間與結果，無法用這兩份資料精確重算 PAR2 或逐 seed 的配對效果。［[Table 3 與 Figure 3](../references/paper5.pdf#page=13)］

## 重現本次 repo 檢查

```sh
make run-test_alamgir2024
python3 scripts/summarize_alamgir2024.py
make test
```
