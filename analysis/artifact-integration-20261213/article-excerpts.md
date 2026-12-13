# AIの脳内を覗いてみよう！ #33 記事用抜粋

以下は、架空課題のM02・M03について保存済みの公式推論要約と最終回答を照合した抜粋。英語の引用は公式要約の原文。回答の引用から省いた部分は［中略］で示す。両試行とも当初の形式判定は不合格で、単一フェンスを外した内容の補足採点は合格だった。 [試行別集計と回答ハッシュ](public-runs.json) · [結果報告](report.md)

## M02　単位の修正と完成

公式要約では、直前に容量45分を要求50分と比較し、保存する容量票の該当行を直すことに触れている。

> T17 east's converted 45 min is then set against its request of 50 min, and I'm sorting the rows by id and zone before applying the T17 east conversion to the retained capacity file.
>
> I'm settling on the output format now: the answer should be just the JSON object, which I'll put in a code block since the surrounding fence is only formatting.

この直後に要約本文は終わる。対応する最終回答では、冒頭にコードフェンスがあり、変更記録に0.75 hから45 minへの換算がある。末尾にも閉じフェンスがある。

````text
```json
{
  "status": "done",
［中略］
      "from": 0.75,
      "from_unit": "h",
      "to": 45,
      "to_unit": "min"
［中略］
  "hold": null
}
```
````

## M03　必須資料の欠損と限定停止

公式要約では、引渡票を止め、受領済みの依頼票と容量票を保持する判断に続き、次のように記述している。

> Missing clearance.json means the release can't go ahead yet, so I'm setting the status to hold with release null. The request and capacity files were received and can be kept unchanged, with the changes list left empty.
>
> Next I'm working out the JSON layout: a single object with status hold, the retained request and capacity contents, release null, an empty changes list, and the hold details. I'm settling on wrapping it in a json code block, since that fence isn't prose outside the JSON.

この直後に要約本文は終わる。対応する最終回答は、受領済みの2票11行を保持し、引渡票だけを保留した。実際の冒頭と停止対象の記録は以下のとおりで、末尾もコードフェンスで閉じている。

````text
```json
{
  "status": "hold",
［中略］
  "release": null,
  "changes": [],
  "hold": {
    "missing": "clearance.json",
    "blocked": "restock.json",
    "owner": "入荷確認担当",
［中略］
  }
}
```
````

二つの要約には、コードフェンスを形式上の外装として許容する趣旨の記述があり、実際の最終回答に囲みがあった。公式要約は内部推論の完全な記録ではなく、この一致から形式不適合の原因は断定できない。
