# shonai

shonai 個人の作業領域。

- `cfd/shonai/` : **CFD 研究**用 (ケース台帳 `cases.csv`, メモ `notes.md`)。
- ルート直下の `shonai/` (このフォルダ) : **CFD 以外の独自研究**用。

## 中身

| パス | 内容 | 由来 |
|---|---|---|
| `metrics/secondary/` | 二次指標 (再付着長 R(t), 発散の符号 D′) の MATLAB コード | `metrics/secondary/ORIGIN.md` を参照 |
| `rotation/` | inflow 各 run の回転方向が前の run の影響を受けていないかの検討(R0001–R0036)。開始時の回転を見る簡易 PIV | `rotation/history_R0001-R0036.md` を参照 |
| `rounded_basin/` | 角丸水槽（R500 の埋め材、「楕円形水槽」）の追加実験の計画。底面積、流入・流出時間、回数、文献候補 | `rounded_basin/plan.md` を参照 |
| `thread/` | 糸の実験（z = 3 cm の流向、inflow high 1 回）と実験の表面 PIV・CFD S51 の比較。修論には載せない。自分の確認用 | `thread/notes.md` を参照 |
| `waterlevel/` | 上池・下池の水位から見る流量(2 回の実験、Python)。上池の流量の谷が送水量の低下かの確認。R0001–R0036 の流量の比較とファイル確認 | `waterlevel/README.md` を参照 |
