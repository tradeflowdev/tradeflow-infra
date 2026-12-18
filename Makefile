# 전체 배포가 아니라 로컬 접속용 port-forward와 Vite만 관리합니다.
.PHONY: dev clean

# make -C로 실행해도 스크립트 위치를 올바르게 찾습니다.
INFRA_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

# Identity·Asset·Strategy의 port-forward와 Vite를 백그라운드로 실행합니다. 로그·PID는 .local-run에 저장합니다.
dev:
	@bash "$(INFRA_DIR)local/dev.sh" start

# 이 스크립트가 실행한 프로세스만 종료합니다. DB·Pod·클러스터는 삭제하지 않습니다.
clean:
	@bash "$(INFRA_DIR)local/dev.sh" stop
