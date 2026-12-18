#!/usr/bin/env bash
# 로컬 브라우저 접속에 필요한 Identity·Asset·Strategy port-forward와 Vite만 켜고 끕니다.
set -euo pipefail
umask 077

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
run_dir="$script_dir/../.local-run"
frontend_dir="$(cd -- "$script_dir/../../tradeflow-frontend" && pwd)"
mkdir -p "$run_dir"

# PID 재사용으로 관계없는 프로세스를 종료하지 않도록 실행 명령도 확인합니다.
running() {
  local name="$1" pid command
  [[ -f "$run_dir/$name.pid" ]] || return 1
  read -r pid < "$run_dir/$name.pid"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  command="$(ps -p "$pid" -o command=)" || return 1
  case "$name" in
    api) [[ "$command" == *"kubectl --context kind-tradeflow-local -n tradeflow port-forward service/identity 8000:8000"* ]] ;;
    asset) [[ "$command" == *"kubectl --context kind-tradeflow-local -n tradeflow port-forward service/asset-live 8001:8000"* ]] ;;
    strategy) [[ "$command" == *"kubectl --context kind-tradeflow-local -n tradeflow port-forward service/strategy-live 8002:8000"* ]] ;;
    vite) [[ "$command" == *"$frontend_dir/node_modules/vite/bin/vite.js"* ]] ;;
  esac
}

stop_process() {
  local name="$1" pid
  if running "$name"; then
    read -r pid < "$run_dir/$name.pid"
    kill "$pid"
    # 포트를 반환할 때까지 기다려 바로 make dev를 다시 실행할 수 있게 합니다.
    for _ in {1..30}; do
      running "$name" || break
      sleep 0.1
    done
    if running "$name"; then
      printf '%s\n' "$name 종료를 기다리고 있습니다. make clean을 다시 실행해 주세요." >&2
      return 1
    fi
  fi
  rm -f "$run_dir/$name.pid"
}

case "${1:-}" in
  start)
    # 직접 실행 중인 서버가 있으면 종료하지 않고 안내합니다.
    for entry in api:8000 asset:8001 strategy:8002 vite:5173; do
      name="${entry%:*}"
      port="${entry#*:}"
      if ! running "$name" && lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
        printf '%s\n' "$port 포트가 사용 중입니다. 직접 실행한 port-forward 또는 Vite를 Ctrl+C로 종료한 뒤 다시 실행해 주세요." >&2
        exit 1
      fi
    done
    [[ -f "$frontend_dir/node_modules/vite/bin/vite.js" ]] || {
      printf '%s\n' '프런트 디렉터리에서 npm install을 먼저 실행해 주세요.' >&2
      exit 1
    }
    if ! running api; then
      # nohup은 터미널 종료 후에도 실행을 유지하고, &는 백그라운드로 실행합니다.
      nohup kubectl --context kind-tradeflow-local -n tradeflow port-forward service/identity 8000:8000 \
        > "$run_dir/api.log" 2>&1 < /dev/null &
      echo "$!" > "$run_dir/api.pid"
    fi
    if ! running asset; then
      # 사용자가 정한 로컬 8001 포트로 실전 Asset만 연결합니다. Trading 내부 API는 노출하지 않습니다.
      nohup kubectl --context kind-tradeflow-local -n tradeflow port-forward service/asset-live 8001:8000 \
        > "$run_dir/asset.log" 2>&1 < /dev/null &
      echo "$!" > "$run_dir/asset.pid"
    fi
    if ! running strategy; then
      # 공개 시장/신호 API만 Vite가 프록시하며 내부 서비스 키를 전달하지 않습니다.
      nohup kubectl --context kind-tradeflow-local -n tradeflow port-forward service/strategy-live 8002:8000 \
        > "$run_dir/strategy.log" 2>&1 < /dev/null &
      echo "$!" > "$run_dir/strategy.pid"
    fi
    if ! running vite; then
      # npm run dev와 같은 Vite 서버입니다. 실제 서버 PID를 직접 관리합니다.
      cd "$frontend_dir"
      nohup node "$frontend_dir/node_modules/vite/bin/vite.js" --host 127.0.0.1 --port 5173 --strictPort \
        > "$run_dir/vite.log" 2>&1 < /dev/null &
      echo "$!" > "$run_dir/vite.pid"
    fi
    # 세 API와 Vite가 응답하는지 확인한 뒤 성공을 표시합니다.
    for _ in {1..50}; do
      if curl --max-time 1 -fsS http://127.0.0.1:8000/health/live >/dev/null 2>&1 && \
         curl --max-time 1 -fsS http://127.0.0.1:8001/health/live >/dev/null 2>&1 && \
         curl --max-time 1 -fsS http://127.0.0.1:8002/health/live >/dev/null 2>&1 && \
         curl --max-time 1 -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then
        printf '%s\n' '실행 완료: http://localhost:5173 (종료: make clean)'
        exit 0
      fi
      sleep 0.2
    done
    printf '%s\n' '실행에 실패했습니다. tradeflow-infra/.local-run/*.log를 확인해 주세요.' >&2
    stop_process vite
    stop_process strategy
    stop_process asset
    stop_process api
    exit 1
    ;;
  stop)
    stop_process vite
    stop_process strategy
    stop_process asset
    stop_process api
    printf '%s\n' 'Vite·port-forward 종료 완료. kind·Pod·DB는 유지합니다.'
    ;;
  *) exit 1 ;;
esac
