# ベースイメージの指定
FROM python:3.11-slim

# 作業ディレクトリの設定
WORKDIR /app

# 依存関係のインストール（ビルド時間を短縮するため先にコピー）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションソースのコピー
COPY requirements.txt requirements.txt

# Streamlitのデフォルトポート
EXPOSE 8501

# 起動コマンド
CMD ["streamlit", "run", "main.py", "--server.port=8501", "--server.address=0.0.0.0"]