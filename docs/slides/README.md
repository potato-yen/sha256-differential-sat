# Part 4–5 簡報

錄影第 4、5 部分的 Beamer 簡報，視覺風格與 `docs/report-figures/` 一致。

```sh
cd docs/slides
make        # 產生 build/part4-5.pdf
make clean
```

需要 XeLaTeX、latexmk（TeX Live 2025 已含 Beamer、xeCJK、Fira Math、STIX Two Math）與 Google Chrome。
Chrome 只用來把 `docs/report-figures/05-formal-results.svg` 轉成向量 PDF；路徑不同時以 `CHROME=... make` 指定。
中文字型用 PingFang TC（macOS 內建），沒有時改用 Noto Sans CJK TC。

每頁頁尾標出數字來源，數字取自 `docs/experiments/` 的封存結果。
