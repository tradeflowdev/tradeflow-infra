# TradeFlow Infra

kind 개발 환경·로컬 이미지/Secret 준비·port-forward/Vite 실행 도구를 관리합니다. 전역 요구사항·서비스 책임·정책·현황은 [tradeflow-docs](https://github.com/tradeflowdev/tradeflow-docs)를 기준으로 합니다. 앱/Worker 배포 선언과 직접 Helm 명령은 [GitOps](https://github.com/tradeflowdev/tradeflow-gitops/blob/main/README.md), 인증/쿠키 구현은 [Identity](https://github.com/tradeflowdev/tradeflow-identity/blob/main/README.md)를 따릅니다.

상위 TradeFlow는 작업 공간이고 각 하위 폴더는 독립 저장소입니다. docs는 기준 문서, Common은 공유 라이브러리, Infra는 준비 도구, GitOps는 배포 선언을 소유합니다. AWS는 Console 우선이며 현재 Terraform을 도입하지 않습니다.

## 로컬 PostgreSQL·Identity 실행

로컬 실행은 kind 클러스터 `tradeflow-local`과 `tradeflow` namespace를 사용합니다. 같은 상위 폴더에 Identity·Infra·GitOps 저장소를 둡니다. 실제 비밀번호는 infra의 `local/.env`, PEM은 Identity의 `.secrets/`에 유지합니다.

### 새 개발 환경 준비

최초 설정에서만 infra 저장소의 `local/.env.example`을 `local/.env`로 복사하고 비밀번호를 채웁니다. 기존 환경의 파일은 덮어쓰지 않습니다. 아래 kind Secret 준비와 GitOps 배포 절차를 순서대로 진행합니다.

필요 도구는 Docker Desktop, kind, kubectl, Helm, Python 3.12, Node.js 26입니다. Docker Desktop을 실행하고, 기존 클러스터가 없을 때만 `kind create cluster --name tradeflow-local`을 실행합니다. 기존 클러스터를 삭제·재생성하면 로컬 DB 데이터가 사라질 수 있습니다.

```bash
# Infra 저장소에서 실행합니다. 기존 환경 파일은 보존합니다.
test -e local/.env || cp local/.env.example local/.env
chmod 600 local/.env
python3 -m venv .venv
.venv/bin/python -m pip install -r local/requirements.txt
```

`local/.env`의 DB 비밀번호를 채우고, LocalStack 계정에서 발급받은 Personal Auth Token을 `LOCALSTACK_AUTH_TOKEN=발급받은_값`으로 입력합니다. 토큰 원문은 Git·Helm values·이미지에 넣지 않습니다. LocalStack 계정 인증 토큰과 boto3가 로컬 API에 사용하는 테스트용 AWS 자격증명은 서로 다른 값입니다.

기존 환경을 이전하는 경우 안전하게 전달받은 JWT 파일 두 개를 `tradeflow-identity/.secrets/jwt-private.pem`, `jwt-public.pem`에 함께 배치합니다. 개인키는 `chmod 600`으로 제한하고 일치하는 키 쌍을 사용합니다. 완전히 새 환경이면 Secret 준비 스크립트가 두 파일이 모두 없을 때만 생성합니다. 한 파일만 있거나 키 쌍이 다르면 중단합니다.

기존 DB의 Upbit 암호문을 유지한다면 같은 `.secrets/upbit-master.key`와 원래 DB 비밀번호도 복원해야 합니다. 새 마스터 키로 기존 암호문을 복호화할 수 없습니다. 신규 DB 환경에서만 아래 생성 명령을 사용합니다.

```bash
python3 ../tradeflow-identity/scripts/generate-local-master-key.py
bash local/prepare-kind-postgres-image.sh
```

이후 아래 **kind Secret 준비** 절에 따라 PostgreSQL release·namespace와 Secret을 준비합니다. DB 시작 후 [GitOps 배포 절차](https://github.com/tradeflowdev/tradeflow-gitops/blob/main/README.md)에 따라 앱 API·Strategy Worker·LocalStack을 설치합니다. 프런트 저장소에서 `npm ci` 후 Infra에서 `make dev`를 실행하면 브라우저로 접속할 수 있습니다. `make dev`는 최초 배포 명령을 대신하지 않습니다.

### 서비스 DB와 모의·실전 분리

PostgreSQL 서버 하나에 서비스 DB 8개를 두며, DB마다 동일한 이름의 전용 계정을 사용합니다. 모든 테이블은 해당 DB의 기본 `public` 스키마에 둡니다.

| 서비스 | DB명 = 계정명 |
|---|---|
| Identity | `tradeflow_identity` |
| Strategy 모의 | `tradeflow_strategy_paper` |
| Strategy 실전 | `tradeflow_strategy_live` |
| Trading 모의 | `tradeflow_trading_paper` |
| Trading 실전 | `tradeflow_trading_live` |
| Asset 모의 | `tradeflow_asset_paper` |
| Asset 실전 | `tradeflow_asset_live` |
| Notification | `tradeflow_notification` |

`local/.env`에 DB별 비밀번호 8개를 설정합니다. `tradeflow-gitops/charts/postgres/files/init-databases.sh`가 빈 데이터 디렉터리의 최초 시작 때 계정·DB를 만들고 `PUBLIC` 권한을 회수합니다. 이후 Helm 재배포는 기존 DB를 초기화하거나 계정 비밀번호를 덮어쓰지 않습니다. 이미 사용 중인 볼륨의 DB 구성 변경은 별도 관리 작업이 필요합니다.

Strategy·Trading·Asset은 코드와 마이그레이션을 공유하되 실행 설정은 분리합니다.

- `.env.example` → `.env`: paper DB·계정, 기본 모드
- `.env.live.example` → `.env.live`: live DB·계정
- 실제 비밀번호는 각 예제에 적힌 Infra의 해당 변수와 맞춥니다. 두 환경 파일은 Git에 포함하지 않습니다.
- 실행 모드와 DB·계정 이름이 다르면 설정 오류로 거절합니다. 파일 선택을 바꾼 뒤에는 실행 프로세스를 다시 시작합니다.

```bash
# 예: Strategy 저장소에서 모의 DB의 마이그레이션 상태를 확인합니다.
.venv/bin/alembic current

# 실전 설정 파일은 명시적으로 선택합니다. 다른 두 서비스도 각자의 접두사를 사용합니다.
TRADEFLOW_STRATEGY_ENV_FILE=.env.live .venv/bin/alembic current
TRADEFLOW_TRADING_ENV_FILE=.env.live .venv/bin/alembic current
TRADEFLOW_ASSET_ENV_FILE=.env.live .venv/bin/alembic current
```

컨테이너에서는 해당 환경의 `MODE`와 `DATABASE_URL`만 전달합니다. 현재 kind는 PostgreSQL·Identity·실전 Trading/Asset·Strategy API/수집 Worker·LocalStack을 실행합니다. 서비스 DB가 분리되어 있어도 PostgreSQL 서버의 장애·자원은 공유합니다.

모의 Asset DB에는 `tradeflow-asset/alembic/versions/0001_create_accounts_and_cash_transfers.py`로 `accounts`와 `cash_transfers`를 적용했습니다. 실제 회원 계좌·입출금 처리는 이후 API에서 연결하며, 실전 Asset DB에도 0003까지 적용해 기반 계좌/입출금·메시징·자금 배정/예약 테이블이 있습니다. 테이블 존재가 사용자 입출금 API 구현 완료를 뜻하지 않습니다.

DB 접속 URL은 Secret 준비 스크립트가 비밀번호를 퍼센트 인코딩해 구성합니다. 기존 JWT 키는 유지하며, 파일이 모두 없을 때만 준비 스크립트가 생성합니다. 이후 GitOps README의 이미지 빌드·로드·Helm 배포 명령을 사용합니다.

## kind Secret 준비

로컬 비밀번호의 원본은 `local/.env` 한 곳입니다. `.env.example`에는 변수 이름과 형식만 공유하며 실제 `.env`는 Git에서 제외합니다. `POSTGRES_USER=postgres`, `POSTGRES_DB=postgres`와 관리자·서비스 계정의 비밀번호를 채웁니다. 공백·`$` 등 특수문자가 있는 비밀번호는 작은따옴표로 감싸 작성합니다. kind 준비 시 변수 참조로 치환하지 않고 원문을 읽습니다.

`tradeflow` namespace를 준비한 뒤 infra 저장소에서 다음 명령 하나로 Secret을 생성하거나 갱신합니다.

```bash
bash local/prepare-kind-secrets.sh
```

이 명령은 최초 실행에 Python 3으로 infra 전용 `.venv`와 `.env` 파서를 설치합니다. 이후 실행에는 재사용하며, 앱의 Python 가상환경에는 의존하지 않습니다. `kubectl`·`openssl`과 같은 상위 폴더의 `tradeflow-identity` 저장소가 필요합니다. 대상 context는 `kind-tradeflow-local`, namespace는 `tradeflow`로 고정하여 EKS나 다른 프로젝트에 잘못 적용하지 않게 합니다.

| Secret | 원본과 내용 |
| --- | --- |
| `postgres-env-secret` | `local/.env`에서 관리자 이름·기본 DB·비밀번호 9개만 선택 |
| `identity-env-secret` | 같은 `.env`의 Identity DB 접속 URL과 Trading 전용 내부 인증값. 다른 계정 비밀번호는 전달하지 않음 |
| `identity-jwt-secret` | `tradeflow-identity/.secrets/`의 개인키·공개키 PEM 파일 |
| `identity-encryption-secret` | `tradeflow-identity/.secrets/upbit-master.key`의 로컬 마스터 키 |
| `trading-live-env-secret` | 같은 `.env`의 실전 Trading DB 접속 URL·Identity 호출용·Asset 요청 검증용·자금 예약 호출용 인증값. 마스터 키·JWT 개인키는 전달하지 않음 |
| `asset-live-env-secret` | 같은 `.env`의 실전 Asset DB 접속 URL·Trading 조회 호출용·Strategy 배정/Trading 예약 검증용 인증값. Identity 호출용 인증값·Upbit 키는 제외 |
| `strategy-live-env-secret` / `strategy-market-live-env-secret` | 실전 Strategy DB 접속 URL만 공급 |
| `localstack-auth-secret` | `local/.env`의 `LOCALSTACK_AUTH_TOKEN`만 선택 |
| `asset-live-jwt-secret` | Identity 원본 PEM에서 공개키 한 파일만 선택. 개인키는 Asset에 전달하지 않음 |

내부 인증값 `TRADEFLOW_TRADING_IDENTITY_SERVICE_TOKEN`은 준비 스크립트가 `local/.env`에 처음 한 번 생성하고 이후 재사용합니다. 기존 비밀번호·주석은 보존하며 파일 권한을 `600`으로 설정합니다. 기존 인증값이 비어 있거나 형식이 잘못되면 자동 교체하지 않고 중단합니다. 이 값은 Identity에는 `TRADEFLOW_IDENTITY_TRADING_SERVICE_TOKEN`으로 공급하며 실전 Trading과 Identity에만 전달합니다. 모의 Trading·Asset·Strategy에는 공급하지 않습니다. 원본은 클러스터 Secret이 아닌 로컬 `.env`이며 원문은 Git·명령 인자·로그에 넣지 않습니다.

Asset → Trading 인증값은 별도 `TRADEFLOW_ASSET_TRADING_SERVICE_TOKEN`으로 처음 한 번 생성·보존합니다. Trading에는 `TRADEFLOW_TRADING_ASSET_SERVICE_TOKEN`으로 공급하며 두 호출 경계의 값이 같으면 중단합니다. Asset에는 자신의 DB 계정과 Trading 조회 호출 인증 및 자금 API 검증 토큰을 공급하고 실전 Trading의 DB·Identity 호출 권한은 주지 않습니다. 이 Secret을 생성해도 앱 배포나 Pod 재시작은 수행하지 않습니다.

최초 한 번 `python3 ../tradeflow-identity/scripts/generate-local-master-key.py`로 로컬 마스터 키를 생성한 뒤 Secret 준비 명령을 실행합니다. 기존 키는 덮어쓰지 않습니다. Secret 준비 스크립트는 마스터 키가 없거나 길이가 잘못되면 중단하며 자동 재생성하지 않습니다. 키를 잃거나 교체하면 기존 Upbit 암호문을 복원할 수 없습니다.

Identity의 로컬 Helm values는 `identity-jwt-secret`과 `identity-encryption-secret` 파일을 projected 볼륨 하나로 모아 `/app/.secrets`에 읽기 전용으로 연결합니다. 파일 이름은 서로 중복되지 않아야 합니다. `TRADEFLOW_IDENTITY_LOCAL_MASTER_KEY_PATH`에는 원문 대신 파일 경로만 전달합니다. 이 방식은 로컬 전용이며 운영은 KMS를 사용합니다.

JWT 두 파일이 모두 없으면 기존 키 생성 스크립트로 한 번 생성합니다. 기존 파일은 덮어쓰지 않으며, 한 파일만 있거나 키 쌍이 다르면 중단합니다. Secret의 값은 명령 인자·임시 YAML·로그에 출력하지 않고 `kubectl`의 표준 입력으로 전달합니다. 값이 같으면 Kubernetes 리소스도 변경하지 않습니다. Helm Chart는 이 Secret의 이름만 참조합니다.

새 클러스터에서는 namespace가 필요합니다. 먼저 GitOps 저장소에서 다음 명령으로 DB Chart를 설치하면 namespace가 만들어집니다. Secret이 준비되기 전까지 DB Pod가 실행을 기다리는 것은 정상이며, 이 단계에서는 `--wait`를 붙이지 않습니다.

```bash
helm upgrade --install postgres ./charts/postgres \
  --kube-context kind-tradeflow-local --namespace tradeflow --create-namespace
```

이어서 위 Secret 준비 명령을 실행하고 `kubectl --context kind-tradeflow-local -n tradeflow rollout status statefulset/postgres`로 시작 완료를 확인합니다. 기존 환경은 Secret 준비 명령만 다시 실행하면 됩니다.

`.env` 변경 후 다시 실행하면 Secret 값은 갱신되지만 **이미 생성된 DB 계정의 비밀번호는 변경되지 않습니다.** 비밀번호 변경은 DB에서 별도로 수행해야 합니다. 환경변수로 읽는 Secret은 실행 중인 Pod에 자동 반영되지 않으므로 필요한 Pod 재시작도 별도 작업입니다. JWT 교체 역시 기존 토큰에 영향을 주므로 의도적으로 진행해야 합니다. 이 스크립트는 DB·PVC 삭제, DB 비밀번호 변경, Pod 재시작을 수행하지 않습니다.

자동 검증은 infra 저장소에서 실행합니다.

```bash
.venv/bin/python -m unittest discover -s local/tests
```

## 로컬 SQS 환경

LocalStack은 Python 앱 안에서 실행하는 라이브러리가 아니라 AWS API를 제공하는 별도 로컬 서버입니다. 앱/검증 도구는 boto3로 요청합니다. 사용자가 제공한 Personal Auth Token을 사용하는 공식 `2026.11.3` 이미지에 프로젝트 이름을 붙여 사용합니다. 토큰은 `local/.env` → Secret 준비 스크립트 → `localstack-auth-secret`으로 공급합니다. 이미지 빌드 전에 환경 파일을 준비하고 `bash local/prepare-kind-secrets.sh`를 실행합니다.

Infra 저장소에서 아래 스크립트로 이미지를 준비하고 [GitOps](https://github.com/tradeflowdev/tradeflow-gitops/blob/main/README.md)의 LocalStack 독립 Chart 배포를 진행합니다. 이후 port-forward는 별도 터미널에서 유지합니다.

```bash
bash local/prepare-kind-localstack-image.sh
```

```bash
kubectl --context kind-tradeflow-local -n tradeflow port-forward service/localstack 4566:4566
```

사용자와 결정한 구성은 Pod 1개·ClusterIP/컨테이너 포트 4566·전용 `localstack-data-pvc` 1Gi·CPU/메모리 requests/limits 미지정입니다. Docker 소켓과 실제 AWS 자격증명은 연결하지 않고 SQS만 실행합니다.

**무료 로컬 환경은 LocalStack 프로세스/Pod 재시작 시 큐와 미처리 메시지가 초기화됩니다.** PVC는 기존 데이터를 삭제하지 않고 인증 캐시 등에 유지하지만 메시지 보존을 보장하지 않습니다. `PERSISTENCE=0`을 명시하고 공식 ready.d 시작 훅으로 아래 검증용 큐 4개를 매번 생성합니다. 같은 실행에서 훅을 다시 실행해도 기존 큐를 삭제하거나 메시지를 발행하지 않습니다.

| 종류 | 검증 큐 | DLQ |
| --- | --- | --- |
| Standard | `tf10-check-standard` | `tf10-check-standard-dlq` |
| FIFO | `tf10-check-fifo.fifo` | `tf10-check-fifo-dlq.fifo` |

이 큐는 실제 주문/정산용이 아닙니다. Visibility Timeout 2초·최대 수신 횟수 3회는 기존 TF-10 검증용 값입니다. 시작 훅이 모든 큐를 생성해야 readiness가 성공하며, 훅 변경 시 체크섬으로 Pod를 교체합니다. 별도 생성 명령 없이 Helm 배포·재시작만으로 검증 큐가 준비됩니다. 실제 업무 큐 이름·모드 분리·재시도 수치는 메시지 계약 구현 단계에서 결정합니다.

현재 사용 중인 무료 라이선스에서는 Persistence를 사용하지 않습니다. Personal Auth Token 발급과 메시지 영속성 지원을 같은 것으로 보지 않습니다. 현재 무료 라이선스에서 Standard/FIFO 송수신·삭제·재전달·DLQ 이동을 검증했습니다. 시작 훅 반복 시 기존 메시지가 유지되고, 실제 Pod 재시작 후에는 4개 큐가 자동 생성·기존 메시지가 초기화되며 1/1 Ready로 복귀하는 것을 확인했습니다. 이 구성은 AWS의 IAM·가용성·메시지 내구성 검증을 대신하지 않습니다.

후속 Outbox 작업에서는 로컬 메시지 초기화를 고려한 복구를 별도로 검증합니다. **이미 SQS 발행 성공으로 기록된 이벤트는 큐가 초기화됐다고 자동 재발행되지 않습니다.** 소비 완료 확인·재조정 또는 명시적 재발행이 필요한지 해당 업무 계약에서 정해야 하며, Outbox 도입만으로 발행 후 로컬 유실까지 복구된다고 가정하지 않습니다.

위 port-forward를 실행한 상태에서 Infra 저장소의 검증 도구를 사용합니다. `.venv`는 `python3 -m venv .venv`와 `.venv/bin/python -m pip install -r local/requirements.txt`로 준비합니다.

```bash
.venv/bin/python local/check-sqs.py --endpoint-url http://127.0.0.1:4566 --queue-type standard --deadline-seconds 30
.venv/bin/python local/check-sqs.py --endpoint-url http://127.0.0.1:4566 --queue-type fifo --deadline-seconds 30
```

이 도구는 고유 이름의 임시 Queue·DLQ만 생성해 발행/수신/삭제·미삭제 메시지 재전달·DLQ 이동을 검증하고 정리합니다. 임시 Queue의 Visibility Timeout 2초·최대 수신 횟수 3회는 검증 전용 값이며 실제 업무 Queue 설정이 아닙니다. 실제 AWS 주소와 URL 내 인증정보를 거절하고 테스트용 자격증명을 명시합니다. `local/local_sqs.py`는 이 검증 도구용이며 서비스 공유 메시징 SDK와 Outbox/Inbox는 [Common](https://github.com/tradeflowdev/tradeflow-common/blob/main/README.md)에서 관리합니다.

실제 주문 Worker/업무 큐는 아직 연결하지 않았습니다. SNS는 초기 범위에서 제외하고 필요 시 재검토합니다. `make dev/clean`의 기존 Identity·Asset·Vite 범위는 유지하며 LocalStack port-forward는 위 명령으로 별도 실행합니다.

## 앱 배포와 개발 서버

이미지 빌드·kind 로드·서비스별 Migration Job/Helm 명령은 [GitOps 배포 안내](https://github.com/tradeflowdev/tradeflow-gitops/blob/main/README.md)에 모았습니다. 앱·Service 기본 포트는 8000이며 호스트 전달 포트만 구분합니다. 현재 이미지/values에 맞지 않는 옛 TF-8/17 명령을 재사용하지 않습니다.

프런트 저장소에서 npm ci 후 Infra 저장소에서 아래 명령을 실행합니다.

    make dev
    make clean

make dev는 Identity8000·Asset8001 port-forward와 Vite5173을 백그라운드로 실행합니다. make clean은 이 개발 프로세스만 종료하고 DB·Pod·PVC·클러스터는 삭제하지 않습니다. Helm으로 Pod가 교체되어 연결이 끊기면 make clean 후 make dev로 다시 연결합니다. LocalStack4566 전달은 위와 같이 별도 실행합니다.

PR CI는 실제 .env·PEM·Upbit 키·AWS 인증 없이 Runner 전용 자원으로 실행합니다. Infra는 local/tests, 서비스 테스트/프런트 빌드/Helm 검사는 각 저장소 workflow가 소유합니다. 일반 push에는 실행하지 않고 main 대상 PR에서 실행하며 이미지 빌드/ECR/CD는 미구축입니다. 전역 완료 범위는 docs 구현 현황을 봅니다.

## 추가 서비스 Secret

### 자금 API 서비스 인증

Secret 준비 스크립트는 local/.env에 TRADEFLOW_ASSET_FUNDING_STRATEGY_TOKEN과 TRADEFLOW_ASSET_FUNDING_TRADING_TOKEN을 최초 한 번 생성·보존합니다. 두 값은 기존 서비스 토큰과 달라야 하며 .env는 Git 제외·권한600을 유지합니다. 배정용 토큰은 현재 Asset 검증용으로만 공급하고 Strategy 실행/배포는 아직 연결하지 않습니다. 예약용은 Asset 검증용과 Trading 호출용 TRADEFLOW_TRADING_FUNDING_SERVICE_TOKEN으로 각각 공급합니다. 사용자 JWT나 조회용 토큰에 쓰기 권한을 추가하지 않습니다.

기존 local/prepare-kind-secrets.sh 명령을 재실행한 뒤 새 앱 이미지와 values로 배포해야 실행 Pod에 반영됩니다. 토큰 원문은 문서·PR·터미널에 출력하지 않습니다. 이 토큰은 애플리케이션 서비스 인증이며 LocalStack Personal Auth Token과 무관합니다.

### Strategy 공개 시세 수집

기존 local/.env의 TRADEFLOW_STRATEGY_LIVE_DB_PASSWORD를 사용해 준비 스크립트가 strategy-live-env-secret과 strategy-market-live-env-secret을 생성합니다. 두 Secret은 같은 서비스 DB의 연결 정보만 포함하며 Identity·Upbit 키·LocalStack 토큰·다른 서비스 호출 토큰을 공급하지 않습니다. API와 Worker가 별도 release라 Secret 이름도 release별로 관리합니다.

기존 prepare-kind-secrets.sh를 실행한 뒤 Strategy 이미지를 빌드·kind 로드하고 GitOps의 strategy-live(API/migration)를 먼저, strategy-market-live(수집 Worker)를 다음에 배포합니다. 추가 호스트 port-forward는 없고 make dev/clean 범위도 바꾸지 않습니다. 조회 UI와 사용자 전략별 구독 API는 아직 연결하지 않았습니다.
