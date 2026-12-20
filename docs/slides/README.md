# Part 4–5 簡報

錄影第 4、5 部分的 Beamer 簡報，視覺風格與 `docs/report-figures/` 一致。

```sh
cd docs/slides
make        # 產生 build/part4-5.pdf
make clean
```

需要 XeLaTeX 與 latexmk（TeX Live 2025 已含 Beamer、xeCJK、Fira Math、STIX Two Math）。
中文字型用 PingFang TC（macOS 內建），沒有時改用 Noto Sans CJK TC。

每頁頁尾標出數字來源，數字取自 `docs/experiments/` 的封存結果。
