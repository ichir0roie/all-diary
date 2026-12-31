# 日記の API(gui/api、FastAPI)を AWS Lambda で動かすコンテナ。
# Lambda Web Adapter(拡張として /opt/extensions に置く)が Lambda のイベントを HTTP に直して uvicorn へ流すので、
# アプリは普段どおり uvicorn で起こすだけでよい。ビルドはリポジトリのルートを文脈にする:
# https://github.com/aws/aws-lambda-web-adapter
#   docker build --platform linux/arm64 --provenance=false -f infra/lambda/Dockerfile -t diary-api .
#
# 使い方・環境変数は `.docs/aws-deploy.md`。
FROM public.ecr.aws/docker/library/python:3.14-slim

COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.1 /lambda-adapter /opt/extensions/lambda-adapter

# db は DIARY_DATABASE_URL(CDK が置く)
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080 \
    AWS_LWA_READINESS_CHECK_PATH=/api/ping \
    PYTHONPATH=/var/task

# db のサーバー証明書を確かめるための、RDS の CA の束。どのリージョンに建てても使えるよう全リージョンの分を入れる。
# 置き場所は infra/lib/api-stack.ts の sslrootcert と同じにする。ADD で取った物は root しか読めないので、Lambda の実行ユーザーにも読めるようにする(--chmod は新しく出来るフォルダにも掛かって中に入れなくなるので、元からあるフォルダに置く)
ADD --chmod=644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /etc/ssl/certs/rds-global-bundle.pem

WORKDIR /var/task

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY data_access_logic data_access_logic
COPY db db
COPY gui/__init__.py gui/__init__.py
COPY gui/api gui/api

CMD ["python", "-m", "uvicorn", "gui.api.app:app", "--host", "0.0.0.0", "--port", "8080"]
