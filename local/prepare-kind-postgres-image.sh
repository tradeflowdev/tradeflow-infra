#!/usr/bin/env bash
# GitOps의 PostgreSQL Chart가 사용할 로컬 이미지를 준비합니다.
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

# 로컬 DB의 이미지 정의를 사용합니다. 원본은 PostgreSQL 공식 이미지입니다.
docker build -t tradeflow-postgres:16 "$script_dir/postgres"
kind load docker-image tradeflow-postgres:16 --name tradeflow-local
