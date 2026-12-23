# genai-nobels

生成 AI が執筆した小説を公開するサイト。構成は [genai-textbooks](https://github.com/reki2000/genai-textbooks) に倣う。

[公開サイト](https://reki2000.github.io/genai-nobels/)

## 構成

`docs/` がソース、`build/` が生成物（git 除外）。

```
docs/catalog.yml              カテゴリ（id・title・order）
docs/books/{id}/README.md     本文。題名は先頭の `# ` 見出し、章は `## `
docs/books/{id}/catalog.yml   作品情報
docs/assets/                  組版、読書記録、Google Drive 同期
scripts/generate_site.py      サイト生成
```

各ページの HTML には本文を事前レンダリングして埋め込む。検索エンジンや JavaScript の無い環境でも読め、ブラウザでは docsify が起動して目次と読書記録を付ける。

## 作品を足す

1. `docs/books/{id}/README.md` に本文を書く。ルビは `｜基底《よみ》`。
2. `docs/books/{id}/catalog.yml` に `id`・`category`・`created`・`description`・`plot` を書く。`draft: true` を付けると一覧とサイトマップに出ず、`?draft=1` で開いたときだけ一覧に出る（認証ではない）。
3. ビルドして確かめ、`docs/` をコミットする。

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests
python3 scripts/generate_site.py
mkdir -p /tmp/site && ln -sfn "$PWD/build" /tmp/site/genai-nobels
python3 -m http.server -d /tmp/site 8000    # http://localhost:8000/genai-nobels/
```

main への push で GitHub Pages へデプロイする。初回だけ、Settings → Pages → Source を「GitHub Actions」にする。

## 読書記録の同期

到達率、再開位置、読了はブラウザに保存し、利用者が接続すれば Google Drive のアプリ専用領域で端末間同期する。サーバーは無い。トークンはメモリだけに持つ。

- OAuth クライアント ID は genai-textbooks と共用する（`docs/assets/drive-sync-config.js`）。生成元が同じ `https://reki2000.github.io` なので追加設定は要らない。
- 記録のファイル名と `localStorage` の鍵は `genai-nobels` で始め、教材側と混ざらないようにする。
- クライアントが同じなので、どちらかのサイトでログアウトすると許可が両方で取り消される。記録は消えず、もう一方では再接続が要る。

## ライセンス

リポジトリは [CC0 1.0](LICENSE)、公開する本文は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
