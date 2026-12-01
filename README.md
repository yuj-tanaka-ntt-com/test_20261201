# Poirot 習熟チャット

CI/CD を試すためのチャットアプリです。画面からメッセージを送ると、Microsoft Foundry の Responses API へ問い合わせます。API キーは使わず、Entra ID のトークンで接続します。モデルは `gpt-6.2-astra` です。

このリポジトリの作業では Azure リソースを変更しません。Container Apps への反映は、後述の変数を有効にしてから GitHub Actions が行います。

## ローカル起動

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app\server.py
```

ブラウザで `http://127.0.0.1:8080/` を開きます。死活確認は `http://127.0.0.1:8080/health` です。

## 環境変数

| 変数 | 既定値 | 用途 |
| --- | --- | --- |
| `PORT` | `8080` | 待ち受けポート |
| `APP_ENV` | `learn` | 画面に出す環境名 |
| `DEVELOPER_NAME` | `yuj-tanaka` | 画面に出す開発者名 |
| `GIT_SHA` | `dev` | ビルドのリビジョン |
| `AZURE_OPENAI_ENDPOINT` | `https://ai-csuops3-shared.services.ai.azure.com/openai/v1` | Foundry のエンドポイント |
| `AZURE_OPENAI_DEPLOYMENT` | `gpt-6.2-astra` | Foundry のモデルデプロイ名 |

`AZURE_OPENAI_DEPLOYMENT` が空または `set-later` のときは `gpt-6.2-astra` を使います。トークンは Container Apps のシステム割り当て Managed Identity、またはローカルの Azure CLI ログインから取得します。スコープは `https://ai.azure.com/.default` です。

会話履歴はブラウザがリクエストのたびに送るだけで、サーバには保存しません。

## GitHub Actions

`main` への push と手動実行で、イメージを build して次の名前で GitHub Container Registry へ push します。

`ghcr.io/yuj-tanaka-ntt-com/test_20261201:<git-sha>`

Azure への更新ジョブは、リポジトリ変数 `AZURE_DEPLOY_ENABLED` が `true` のときだけ動きます。有効なときは `main` への push で `ca-poirot-yuj-tanaka-learn` のイメージだけを差し替えます。

ワークフローは GitHub Container Registry のパッケージ公開を試みます。公開できない場合は、その実行の GitHub トークンを Container Apps の pull 資格情報に設定してからイメージを差し替えます。

## Azure デプロイを後から有効にする

GitHub Actions は OIDC で Azure にログインします。Secret の値はこの README には書きません。

- Secret `AZURE_CLIENT_ID`
- Secret `AZURE_TENANT_ID`
- Secret `AZURE_SUBSCRIPTION_ID`
- Variable `AZURE_DEPLOY_ENABLED` = `true`

OIDC の対象は `repo:yuj-tanaka-ntt-com/test_20261201:ref:refs/heads/main` です。更新先は習熟環境の `ca-poirot-yuj-tanaka-learn`（リソースグループ `rg-csuops3-learn`）だけで、イメージの差し替えに留めます。
