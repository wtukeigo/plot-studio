# Plot Studio

[English](README.md)

ヒストグラムや CSV の表を、論文や発表の図に仕上げるアプリです。スタイルを選び、色・軸・ラベルを変えると、結果がすぐに見えます。PDF・SVG・PNG のほか、同じ図を描き直せる1つの Python スクリプトとして保存できます。すべて手元の Mac の中で、通信なしに動きます。

![誤差棒付きの2つのヒストグラムと比。右に設定](docs/screenshot-ja.png)

## 導入する

Mac と、Tk の使える Python 3.11 以降が必要です。[python.org](https://www.python.org/downloads/) の Python には Tk が入っています。Homebrew の場合は `python-tk` も入れてください。[最新の Release](https://github.com/wtukeigo/plot-studio/releases/latest) からソースをダウンロードして展開し、フォルダ内で次を実行します。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio.py
```

Spotlight・Finder・Dock から普通のアプリとして開くには、用意した Python を使う小さなアプリを作ります。Xcode Command Line Tools（`xcode-select --install`）が必要です。

```bash
bash macos/install.sh
```

`~/Applications/HEP Plot Studio.app` ができます。アプリはこの Python を使うので、フォルダを移動したときや Python を更新したときは、もう一度実行してください。`.venv` を使わない場合は `bash macos/install.sh /path/to/python` のように Python を指定します。

## 最初の操作

起動すると、観測と予測を模した作り物の例と、その比が表示されます。

1. 右上の **スタイル** を選びます。論文、白黒、発表 16:9 などがあり、寸法・書体・色・マーカーがまとめて変わります。
2. ⌘O で自分のデータを開きます。[ROOT Studio](https://github.com/wtukeigo/root-studio) のヒストグラムか CSV を使えます。CSV では X・Y・誤差の列を選びます。
3. ⌘L で系列を重ねます。7系列までです。
4. **軸** でラベルと範囲を変えます。ドル記号で囲むと数式になります。例：`エネルギー $E$ [MeV]`
5. ⌘E で図を保存します。

プレビューの比率・書体・線は、保存する図と同じです。使えない値は画面下に表示し、図は元のまま残ります。どの変更も ⌘Z で戻せます。表示言語は端末の設定に従い、「表示」メニューで変更できます。

## 保存する

| | 内容 |
|---|---|
| **図を保存** | PDF、SVG、300 dpi の PNG |
| **画像をコピー** | スライドに貼り付けられる PNG |
| **編集状態を保存**（⌘S） | データとすべての設定が入った JSON。続きから編集できます |
| **Python を書き出す** | データを含む1つのスクリプト。実行には NumPy と Matplotlib が必要で、同じ場所に PDF・SVG・PNG を作ります |

[Poppler](https://poppler.freedesktop.org/) があれば、保存した PDF の幅とフォントの埋め込みを検査します。投稿先の規定との一致は、ご自身で確認してください。

## 描いているもの

- ヒストグラムは Σw と誤差 √Σw² です。**ビン幅で割る** を選ぶと両方を割ります。範囲外の値は描かず、左に表示します。
- 比は、同じビンの2つのヒストグラムの重みの和から計算します。分母が 0 のビンは × です。誤差は **独立な試料** を選んだときだけ伝播します。2つが事象を共有しないときだけ選んでください。同じ試料の選別前後には使えません。相関のある誤差には対応しません。
- 対数軸に 0 は描けません。空のビンは描かずに残します。
- CSV の値はそのまま描きます。ビンへの集計や単位の変換はしません。

## CSV

UTF-8 で、1行目に重複しない列名を置きます。誤差は絶対値で、負にはできません。誤差がなければ列を空欄にします。

## 試験

```bash
bash tests/run.sh            # 描画と文言
bash tests/run.sh --window   # 実際のウィンドウも操作する
```

アプリの日本語の文言は `texts.py` にあります。図の中の日本語には、macOS の BIZ UD フォントかヒラギノを使います。Apple シリコンの Mac、Python 3.12、Tk 8.6 で確認しました。Intel Mac、Windows、Linux では未確認です。

素粒子物理の小さなアプリ集 [hep-tools](https://github.com/wtukeigo/hep-tools) のひとつです。

## ライセンス

[MIT License](LICENSE) です。Python とパッケージは別のプログラムで、同梱していません。[THIRD_PARTY.md](THIRD_PARTY.md) を見てください。
