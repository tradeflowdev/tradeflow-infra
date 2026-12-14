#!/usr/bin/env bash
# .env·PEM·로컬 마스터 키 파일을 기준으로 kind의 Secret을 생성·갱신합니다.
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
tools_venv="$script_dir/../.venv"

# 앱 개발 환경과 분리된 infra 도구용 가상환경을 최초 한 번 준비합니다.
if [[ ! -x "$tools_venv/bin/python" ]]; then
  python3 -m venv "$tools_venv"
fi
if ! "$tools_venv/bin/python" -c 'from importlib.metadata import version; assert version("python-dotenv") == "1.2.4"' 2>/dev/null; then
  "$tools_venv/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -r "$script_dir/requirements.txt"
fi

# 경로를 스크립트 기준으로 계산하므로 어느 디렉터리에서도 실행할 수 있습니다.
exec "$tools_venv/bin/python" "$script_dir/prepare-kind-secrets.py" "$@"
