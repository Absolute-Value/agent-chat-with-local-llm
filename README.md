# gemma4

vLLMでGemma 4を動かし、チャットとエージェントを別々のアプリとして使います。

## 準備

`.env.example` を `.env` にコピーして、値を設定します。

- `HF_TOKEN`: Hugging Faceのアクセストークン
- `AGENT_TOKEN`: エージェントの画面に入るためのトークン。`openssl rand -hex 32` などで作ります

## 起動

```bash
# チャット (http://サーバー名:8080)
docker compose -f compose.yaml -f compose.chat.yaml up -d

# エージェント (http://サーバー名:8081)
docker compose -f compose.yaml -f compose.agent.yaml up -d --build

# 両方
docker compose -f compose.yaml -f compose.chat.yaml -f compose.agent.yaml up -d --build
```

## 注意

- エージェントはコンテナ内で任意のコマンドを実行できます。信頼できるネットワークでだけ使ってください。
- 通信はHTTPで暗号化されないため、トークンは盗聴される可能性があります。
- vLLMのAPI(ポート10001)には認証がありません。
- チャットの利用者登録が済んだら、`ENABLE_SIGNUP=False` にしてください。
