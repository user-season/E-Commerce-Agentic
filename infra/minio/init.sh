#!/bin/sh
set -eu
export MC_CONFIG_DIR=/tmp/mc

attempt=0
until mc alias set storage http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1 && mc ready storage >/dev/null 2>&1; do
  attempt=$((attempt + 1))
  [ "$attempt" -lt 60 ] || exit 1
  sleep 2
done

mc mb --ignore-existing storage/mlflow-artifacts
mc version enable storage/mlflow-artifacts
mc anonymous set none storage/mlflow-artifacts

cat >/tmp/artifact-policy.json <<'JSON'
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":["s3:GetBucketLocation","s3:ListBucket","s3:ListBucketMultipartUploads"],"Resource":["arn:aws:s3:::mlflow-artifacts"]},{"Effect":"Allow","Action":["s3:GetObject","s3:PutObject","s3:AbortMultipartUpload","s3:ListMultipartUploadParts"],"Resource":["arn:aws:s3:::mlflow-artifacts/*"]}]}
JSON

mc admin policy create storage mlflow-artifacts /tmp/artifact-policy.json
mc admin user add storage "$MLFLOW_S3_ACCESS_KEY" "$MLFLOW_S3_SECRET_KEY" >/dev/null
mc admin policy attach storage mlflow-artifacts --user "$MLFLOW_S3_ACCESS_KEY"