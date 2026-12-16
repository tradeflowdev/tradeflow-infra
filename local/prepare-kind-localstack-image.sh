#!/usr/bin/env bash
# 공식 이미지에 로컬 이름을 붙이고 지정한 kind 클러스터에 로드합니다. 토큰은 런타임 Secret입니다.
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
docker build -t tradeflow-localstack:2026.11.3 "$script_dir/localstack"
kind load docker-image tradeflow-localstack:2026.11.3 --name tradeflow-local
