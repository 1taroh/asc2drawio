# asc2drawio
LTSpice の UI を使って回路図を作成し，drawio にコンバートする．

## 使い方

Python 3.10 以上。実行時の外部依存はありません。

```powershell
python -m asc2drawio example/RLC.asc -o example/RLC.drawio
```

生成したファイルを diagrams.net / draw.io で開いてください。部品は編集可能な線と文字のグループとして出力します。

部品形状は LTspice の `.asy` ファイルから読み取ります。Windows の標準的な配置を自動検索します。別の場所にある場合は、`res.asy` などがある `sym` ディレクトリを指定してください。

```powershell
python -m asc2drawio example/RLC.asc --symbol-dir "C:\path\to\lib\sym"
```

`--symbol-dir` は複数指定できます。先に指定した場所を優先します。部品定義が見つからない場合は警告と部品名のプレースホルダーを出力します。

## 現在の対応範囲

- 配線、GND、ネット名、部品名・値
- 部品の回転・反転、ラベル位置の WINDOW 指定
- `.asy` の LINE / RECTANGLE / CIRCLE / ARC（曲線は折れ線に近似）
- UTF-8 / UTF-16 BOM / CP932 の入力

初期実装です。配線は座標に基づく独立した線として出力するため、部品を移動したときの配線追従には未対応です。接続点のドット、TEXT、バス、階層回路、文字の厳密な整列・サイズの再現は今後の対応項目です。未対応のレコードは標準エラーに警告します。元の `.asc` を残して利用してください。

## 検証

```powershell
python -m unittest discover -s tests -v
```

今後は drawio 上での表示確認、接続点・ラベル配置の改善、実回路での対応範囲拡大を進めます。
