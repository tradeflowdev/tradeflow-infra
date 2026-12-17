# TradeFlow

암호화폐 자동매매 서비스를 소재로, MSA 웹서비스의 개발·테스트·배포·운영을 처음부터 직접 구축하고 이해하는 프로젝트입니다.

이 README는 TradeFlow 전체 구성과 개발 환경의 진입 문서입니다. 현재는 초안이며, 구현하면서 결정한 내용과 실행 방법을 계속 반영합니다. 개별 서비스의 상세 설명과 실행 방법은 각 저장소의 README에 작성합니다.

## 프로젝트 방향

- 기존 SignalTrade의 서비스 구성과 개발·배포·모니터링 구성을 기준으로 삼습니다.
- TradeFlow는 처음부터 MSA를 전제로 설계하고 구현합니다. 기존 코드는 참고 자료로 활용합니다.
- 주요 목표는 전략 수익성 최적화보다 서비스 개발부터 인프라 구축·배포·운영까지 전체 과정을 직접 경험하는 것입니다.
- 작은 단위로 구성을 확인하고, 구현 → 수정 → 검증을 반복합니다.
- 서비스별 세부 책임과 기술 설정은 개발하면서 조정합니다.

## 저장소 구성

GitHub Organization은 `tradeflowdev`를 사용합니다. 프런트엔드 1개, 백엔드 5개, 공통 코드·Infra·GitOps를 합쳐 저장소 9개로 구성합니다. 로컬 실행 도구는 `tradeflow-infra`, Kubernetes 배포 선언은 `tradeflow-gitops`에서 관리합니다.

아래 역할은 초기 구분이며, 각 저장소에 들어갈 상세 기능을 확정한 명세는 아닙니다.

| 저장소 | 구분 | 대략적인 용도 |
|---|---|---|
| `tradeflow-frontend` | 프런트엔드 | React·TypeScript·Vite 웹 화면 |
| `tradeflow-identity` | 백엔드 | 사용자 계정·인증·사용자 설정 |
| `tradeflow-strategy` | 백엔드 | 시세 수집·전략 설정·평가·신호 생성 |
| `tradeflow-trading` | 백엔드 | 실전·모의 주문 처리와 체결 기록 |
| `tradeflow-asset` | 백엔드 | 자산·포지션·잔고·손익 조회 |
| `tradeflow-notification` | 백엔드 | 사용자 알림 처리와 외부 알림 채널 연동 |
| `tradeflow-common` | 공통 코드 | 공통 로깅·요청 ID·메시지 형식 등 작은 기술 모듈 |
| `tradeflow-infra` | 기반 환경 | AWS 기반 자원·로컬 kind 실행 도구·Argo CD 최초 설치·전체 안내 문서 |
| `tradeflow-gitops` | 배포 선언 | Helm Chart·환경별 values·이미지 버전·Argo CD Application·모니터링 배포 선언 |

### Common·Infra 구분

기존 SignalTrade의 `core`에 모여 있던 책임을 다음과 같이 나눕니다.

- **Common:** 여러 서비스에서 사용하는 작은 기술 모듈을 관리합니다. 공통 업무 로직이나 서비스별 DB 모델을 모으는 용도로 사용하지 않습니다.
- **Infra:** AWS 기반 자원·로컬 개발 도구·kind 설정·Argo CD 최초 설치와 연결 절차를 관리합니다. AWS 구성 시 Console과 Terraform의 적용 범위를 확인합니다.
- **GitOps:** 클러스터에 배포할 앱·부가 기능의 선언과 환경별 설정을 관리합니다.
- **각 서비스:** 자신이 소유하는 DB 모델과 마이그레이션을 관리합니다.

Terraform과 Argo CD가 동일한 자원을 중복 관리하지 않도록 구현 시 소유권을 구분합니다.

별도의 Messaging 서비스는 두지 않습니다. 비동기 통신은 각 서비스에서 메시지를 발행·소비하는 방향으로 구성하고, Outbox가 필요하면 해당 서비스의 DB와 Worker에서 관리합니다.

## 기본 기술 방향

| 영역 | 기술 |
|---|---|
| 프런트엔드 | React, TypeScript, Vite |
| 백엔드 | Python, FastAPI, Uvicorn |
| 데이터베이스 | PostgreSQL, 서비스별 DB 소유권 분리 |
| 서비스 간 통신 | 내부 HTTP API와 비동기 메시지 |
| 컨테이너·로컬 Kubernetes | Docker, kind |
| AWS 배포 환경 | EKS |
| AWS 인프라 구성 | SRS v0.2는 Console 우선. Terraform 적용 범위는 인프라 작업 시 확인 |
| CI | GitHub Actions |
| CD | Argo CD |
| 부하 테스트 | k6 |

비동기 메시징과 로그·메트릭·대시보드·알림 등 나머지 구성은 SignalTrade를 기준으로 삼습니다. 상세 버전, 패키지 관리 도구와 구체적인 환경 설정은 적용할 단계에 확인하고 기록합니다.

## 로컬 디렉터리

작업 경로는 `/Users/mac/Dev/TradeFlow`입니다. 상위 `TradeFlow` 폴더는 작업 공간이고, 하위 폴더 각각이 독립된 Git 저장소입니다.

```text
TradeFlow/
├── tradeflow-frontend/
├── tradeflow-identity/
├── tradeflow-strategy/
├── tradeflow-trading/
├── tradeflow-asset/
├── tradeflow-notification/
├── tradeflow-common/
├── tradeflow-gitops/
└── tradeflow-infra/
    └── README.md          # 전체 구성과 개발 환경·배포 안내
```

## 로컬 PostgreSQL·Identity 실행

로컬 실행은 kind 클러스터 `tradeflow-local`과 `tradeflow` namespace를 사용합니다. 같은 상위 폴더에 Identity·Infra·GitOps 저장소를 둡니다. 실제 비밀번호는 infra의 `local/.env`, PEM은 Identity의 `.secrets/`에 유지합니다.

### 새 개발 환경 준비

최초 설정에서만 infra 저장소의 `local/.env.example`을 `local/.env`로 복사하고 비밀번호를 채웁니다. 기존 환경의 파일은 덮어쓰지 않습니다. 아래의 kind Secret 준비와 직접 배포 절을 순서대로 진행합니다.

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

이후 아래의 **kind Secret 준비** 절에 따라 GitOps에서 PostgreSQL release·namespace를 만들고 Infra의 `bash local/prepare-kind-secrets.sh`를 실행합니다. DB 시작을 확인한 다음 Identity, Trading·Asset, LocalStack의 이미지 준비·Helm 배포 절을 순서대로 진행합니다. 프런트 저장소에서 `npm ci` 후 Infra에서 `make dev`를 실행하면 브라우저로 접속할 수 있습니다. `make dev`는 최초 배포 명령을 대신하지 않습니다.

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

컨테이너에서는 해당 환경의 `MODE`와 `DATABASE_URL`만 전달합니다. 현재 kind는 PostgreSQL·Identity·실전 Trading·실전 Asset을 실행하며, 추가 API와 Worker 배포는 각 기능을 구현할 때 추가합니다. 서비스 DB가 분리되어 있어도 PostgreSQL 서버의 장애·자원은 공유합니다.

모의 Asset DB에는 `tradeflow-asset/alembic/versions/0001_create_accounts_and_cash_transfers.py`로 `accounts`와 `cash_transfers`를 적용했습니다. 실제 회원 계좌·입출금 처리는 이후 API에서 연결하며, 실전 Asset DB에는 아직 적용하지 않았습니다.

DB 접속 URL은 Secret 준비 스크립트가 비밀번호를 퍼센트 인코딩해 구성합니다. 기존 JWT 키는 유지하며, 파일이 모두 없을 때만 준비 스크립트가 생성합니다. 이후 kind 직접 배포 절의 이미지 빌드·로드·Helm 배포 명령을 사용합니다.

### 로그인 쿠키와 환경 설정

`POST /auth/login`은 Access Token을 JSON 응답에, Refresh Token을 `tradeflow_refresh` HttpOnly 쿠키에 전달합니다. 쿠키는 `SameSite=Lax`, `Path=/auth`, 호스트 전용이며, 만료는 DB에 저장한 최초 로그인 시점부터 7일입니다. Rotation에서도 새 쿠키에 기존 만료 시각을 사용하며 수명을 다시 7일로 늘리지 않습니다.

로컬 Helm values는 `TRADEFLOW_IDENTITY_ENVIRONMENT=local`로 HTTP를 허용합니다. 호스트에서 Python으로 실행할 때도 Identity `.env`에 같은 설정을 둡니다. 운영 배포에서는 다음처럼 지정하며, HTTPS 허용 출처를 누락하거나 HTTP 출처를 지정하면 시작 시 거절합니다. 운영 쿠키는 항상 `Secure`입니다.

```dotenv
# 실제 배포 도메인이 정해지면 해당 HTTPS 출처로 교체합니다.
TRADEFLOW_IDENTITY_ENVIRONMENT=production
TRADEFLOW_IDENTITY_TRUSTED_ORIGINS=["https://tradeflow.example.com"]
```

출처는 스킴·호스트·포트가 모두 일치해야 하며 경로나 와일드카드는 넣지 않습니다. 로컬 기본값은 `localhost`와 `127.0.0.1`의 5173·8000 포트입니다. 포트를 변경하면 GitOps 로컬 Identity values의 `env`에 `TRADEFLOW_IDENTITY_TRUSTED_ORIGINS`도 지정합니다. 프런트 요청에는 `credentials: "include"`가 필요하고, 브라우저 주소와 API의 호스트 표기도 통일합니다. 현재 `Lax` 정책은 프런트와 API가 같은 사이트인 구성을 전제로 합니다.

로그인은 `Origin`을 먼저 검사하고 없으면 `Referer` 출처를 검사하며 둘 다 없으면 403을 반환합니다. Swagger는 API 주소의 `/docs`에서 사용할 수 있습니다. curl에서는 허용된 `Origin` 헤더를 직접 지정합니다.

```bash
# 응답 토큰을 출력하지 않고 생존 상태와 마이그레이션을 확인합니다.
kubectl --context kind-tradeflow-local -n tradeflow exec deployment/identity -- alembic current
curl http://127.0.0.1:8000/health/live
```

`POST /auth/refresh`에는 `Depends(require_refresh_csrf)`를 연결했습니다. 이 검증은 허용 출처와 `X-CSRF-Protection: 1` 헤더를 모두 요구합니다. 전용 헤더는 비밀 토큰이 아니라 교차 출처 요청의 사전 검증을 요구하는 장치입니다. CORS는 정확한 허용 출처에만 credentials와 해당 헤더를 허용하며, 단순 HTML 폼·허용되지 않은 출처·출처 또는 전용 헤더가 없는 Refresh 요청은 거절합니다.

갱신은 쿠키의 토큰 해시로 기존 행을 `SELECT ... FOR UPDATE`로 잠근 후 만료·폐기 상태를 확인합니다. 새 행 INSERT, 기존 행 폐기와 교체 ID 기록을 한 트랜잭션으로 확정하므로 같은 토큰의 동시 요청은 하나만 성공합니다. 성공 응답은 새 Access Token과 교체 쿠키를 전달하고, 이미 사용한 토큰은 401로 거절합니다. 실패 응답은 성공한 동시 요청의 새 쿠키를 지우지 않도록 쿠키를 변경하지 않습니다.

`POST /auth/logout`도 같은 출처·CSRF 검증을 사용합니다. 현재 로그인에서 이어진 Refresh Token을 DB에서 폐기한 뒤 동일한 이름·Path·호스트 범위의 쿠키를 삭제하고, 본문 없는 204를 반환합니다. 쿠키 누락·알 수 없는 토큰·반복 요청도 204이며, DB 폐기 실패 시에는 쿠키를 지우지 않습니다. 갱신과 겹쳐 이미 교체됐다면 `replaced_by_id`를 따라 새 토큰까지 잠그고 폐기합니다. 같은 회원의 다른 로그인은 유지합니다.

Access Token은 DB 조회 없이 검증하는 JWT이므로 이미 발급된 토큰 자체는 만료까지 유효합니다(기본 최대 15분). 이후 프런트 연결 단계에서는 로그아웃 시 메모리의 Access Token도 지우고, 로그아웃 전에 시작한 갱신 응답을 다시 반영하지 않도록 처리합니다.

Swagger에서는 먼저 로그인한 뒤 `/auth/refresh` 또는 `/auth/logout`의 `X-CSRF-Protection`에 `1`을 입력합니다. Refresh Token은 브라우저가 저장한 쿠키로 전송하며 본문에 넣지 않습니다. 로그아웃 뒤 갱신을 요청하면 401을 반환합니다.

`GET /auth/me`는 프런트에서 현재 회원의 아이디·닉네임 등을 표시할 때 사용합니다. 요청 본문 없이 `Authorization: Bearer <Access Token>` 헤더를 보내면 `id`, `username`, `nickname`, `created_at`만 반환합니다. 토큰 누락·만료·변조 또는 회원이 없는 경우 401입니다. 이 조회는 Refresh 쿠키를 인증 수단으로 사용하지 않으며 CSRF 헤더도 요구하지 않습니다.

Swagger에서는 로그인 응답의 `access_token` 값을 복사한 뒤 상단 **Authorize**에 토큰 문자열만 입력합니다. 이후 `/auth/me`를 실행하면 Swagger가 Bearer 헤더를 붙입니다. `/auth/me`는 다른 서비스에 인증 완료 표시를 보내는 API가 아니며, 향후 다른 서비스는 공개키로 Access Token을 검증하도록 구성합니다.

```bash
# Identity 저장소에서 실행합니다. 통합 테스트는 전용 데이터를 만든 뒤 정리합니다.
TRADEFLOW_IDENTITY_TEST_POSTGRES=1 .venv/bin/python -m pytest -q
```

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
| `trading-live-env-secret` | 같은 `.env`의 실전 Trading DB 접속 URL·Identity 호출용 인증값·Asset 요청 검증용 인증값. 마스터 키·JWT 개인키는 전달하지 않음 |
| `asset-live-env-secret` | 같은 `.env`의 실전 Asset DB 접속 URL·Trading 호출용 인증값만 전달. Identity 호출용 인증값·Upbit 키는 제외 |
| `localstack-auth-secret` | `local/.env`의 `LOCALSTACK_AUTH_TOKEN`만 선택 |
| `asset-live-jwt-secret` | Identity 원본 PEM에서 공개키 한 파일만 선택. 개인키는 Asset에 전달하지 않음 |

내부 인증값 `TRADEFLOW_TRADING_IDENTITY_SERVICE_TOKEN`은 준비 스크립트가 `local/.env`에 처음 한 번 생성하고 이후 재사용합니다. 기존 비밀번호·주석은 보존하며 파일 권한을 `600`으로 설정합니다. 기존 인증값이 비어 있거나 형식이 잘못되면 자동 교체하지 않고 중단합니다. 이 값은 Identity에는 `TRADEFLOW_IDENTITY_TRADING_SERVICE_TOKEN`으로 공급하며 실전 Trading과 Identity에만 전달합니다. 모의 Trading·Asset·Strategy에는 공급하지 않습니다. 원본은 클러스터 Secret이 아닌 로컬 `.env`이며 원문은 Git·명령 인자·로그에 넣지 않습니다.

Asset → Trading 인증값은 별도 `TRADEFLOW_ASSET_TRADING_SERVICE_TOKEN`으로 처음 한 번 생성·보존합니다. Trading에는 `TRADEFLOW_TRADING_ASSET_SERVICE_TOKEN`으로 공급하며 두 호출 경계의 값이 같으면 중단합니다. Asset에는 자신의 DB 계정과 Trading 호출 인증만 공급하고 실전 Trading의 DB·Identity 호출 권한은 주지 않습니다. 이 Secret을 생성해도 앱 배포나 Pod 재시작은 수행하지 않습니다.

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

## kind Identity 직접 배포

전체 배포 자동화는 보류하고 이미지 빌드·로드·배포는 직접 실행합니다. TF-8에서 기존 PostgreSQL·Identity에 실전 Trading·Asset을 독립 release로 추가합니다. Secret 준비는 위 스크립트를 사용합니다.

이미 배포된 kind 환경에 접속할 때는 infra 저장소에서 다음 명령으로 port-forward·Vite만 백그라운드 실행·종료할 수 있습니다.

```bash
make dev
make clean
```

`make dev` 후 http://localhost:5173 에 접속합니다. Identity는 로컬 8000, 실전 Asset은 사용자가 정한 8001로 port-forward하고 Vite가 `/auth`·`/assets/live`를 각각 전달합니다. Trading 내부 API는 호스트로 공개하지 않습니다. 로그와 PID는 Git에서 제외한 `.local-run/`에 저장합니다. `make clean`은 이 명령으로 실행한 두 port-forward와 Vite만 종료하며 kind·Pod·DB·Secret은 유지합니다. 다른 터미널에서 직접 실행한 서버가 포트를 점유하면 먼저 해당 터미널에서 Ctrl+C로 종료합니다. 이미지 빌드·Secret 준비·Helm 배포는 이 명령에 포함하지 않습니다.

```bash
# Identity 저장소: Dockerfile로 로컬 이미지를 빌드합니다.
docker build -t tradeflow-identity:local .

# 호스트 Docker와 kind 노드의 이미지 저장 공간이 달라 이미지를 전달합니다.
kind load docker-image tradeflow-identity:local --name tradeflow-local

# GitOps 저장소: 로컬 values와 공통 Chart를 사용해 설치·갱신합니다.
helm upgrade --install identity ./charts/app \
  -f ./values/local/identity.yaml \
  --kube-context kind-tradeflow-local --namespace tradeflow --create-namespace \
  --wait --timeout 180s
```

Identity 로컬 values의 `migration.enabled: true`로 배포 전 `identity-migration` Job을 실행합니다. API와 같은 이미지·환경변수·Secret·키 파일을 사용하되 실행 명령은 `alembic upgrade head`입니다. Helm의 `pre-install,pre-upgrade` hook이므로 Job 성공 후에 앱 리소스를 설치·갱신하고, 실패하면 해당 배포를 중단합니다. 현재 DB는 `0003 (head)`이며 회원·Refresh Token·Upbit 암호화 키 저장 테이블이 있습니다. 새 이력이 없다면 재실행해도 추가 테이블 변경은 없습니다. models.py 수정만으로 새 마이그레이션이 자동 생성되지는 않습니다.

Job은 `restartPolicy: Never`, `backoffLimit: 0`으로 자동 반복하지 않습니다. 성공·실패 결과는 확인할 수 있도록 남기고, 다음 설치·업그레이드 때 이전 Job을 삭제한 뒤 새로 생성합니다. 앱 Service가 이 작업 Pod에 요청을 보내지 않도록 API Pod와 같은 selector 라벨을 붙이지 않습니다. DB·Secret은 이 pre-hook 실행 전에 준비되어 있어야 합니다.

```bash
kubectl --context kind-tradeflow-local -n tradeflow get job identity-migration
kubectl --context kind-tradeflow-local -n tradeflow logs job/identity-migration
```

Alembic은 추가 변경이 없어도 DB 작업 시작·완료와 현재 revision을 로그에 남깁니다. 완료 로그는 DB 트랜잭션 커밋 후에 출력하며, 접속 URL·비밀번호·SQL 인자 값은 출력하지 않습니다.

이 순서는 로컬 Helm 배포에서 검증합니다. 향후 Argo CD 도입 시 hook 실행 순서를 별도로 확인합니다. 앱을 이전 버전으로 배포하는 것과 DB 스키마를 되돌리는 것은 별개이며, 자동 DB downgrade는 구성하지 않습니다.

```bash
kubectl --context kind-tradeflow-local -n tradeflow get pods,svc
kubectl --context kind-tradeflow-local -n tradeflow exec deployment/identity -- alembic current

# kind의 Identity API를 로컬 8000 포트에 연결합니다.
kubectl --context kind-tradeflow-local -n tradeflow port-forward service/identity 8000:8000
```

포트 전달 명령을 실행한 동안 `http://localhost:8000/docs`로 접속합니다. Vite의 /auth 프록시도 로컬 8000 포트를 사용합니다. 또 같은 `local` 태그로 이미지를 다시 빌드·로드해도 Deployment 설정이 같으면 Pod가 자동 교체되지는 않습니다. 코드 변경 후 같은 태그를 재사용할 때는 배포 뒤 `kubectl --context kind-tradeflow-local -n tradeflow rollout restart deployment/identity`와 `rollout status deployment/identity`를 실행합니다.

## kind 이미지 준비와 리소스 이름

### TF-10 로컬 SQS 환경

LocalStack은 Python 앱 안에서 실행하는 라이브러리가 아니라 AWS API를 제공하는 별도 로컬 서버입니다. 앱/검증 도구는 boto3로 요청합니다. 사용자가 제공한 Personal Auth Token을 사용하는 공식 `2026.11.3` 이미지에 프로젝트 이름을 붙여 사용합니다. 토큰은 `local/.env` → Secret 준비 스크립트 → `localstack-auth-secret`으로 공급합니다. 이미지 빌드 전에 환경 파일을 준비하고 `bash local/prepare-kind-secrets.sh`를 실행합니다.

Infra 저장소에서 이미지를 준비한 뒤 GitOps 저장소의 독립 Chart로 배포합니다.

```bash
bash local/prepare-kind-localstack-image.sh
```

```bash
helm upgrade --install localstack ./charts/localstack -f ./values/local/localstack.yaml \
  --kube-context kind-tradeflow-local --namespace tradeflow --create-namespace --wait --timeout 180s
kubectl --context kind-tradeflow-local -n tradeflow port-forward service/localstack 4566:4566
```

사용자와 결정한 구성은 Pod 1개·ClusterIP/컨테이너 포트 4566·전용 `localstack-data-pvc` 1Gi·CPU/메모리 requests/limits 미지정입니다. Docker 소켓과 실제 AWS 자격증명은 연결하지 않고 SQS만 실행합니다.

**무료 로컬 환경은 LocalStack 프로세스/Pod 재시작 시 큐와 미처리 메시지가 초기화됩니다.** PVC는 기존 데이터를 삭제하지 않고 인증 캐시 등에 유지하지만 메시지 보존을 보장하지 않습니다. `PERSISTENCE=0`을 명시하고 공식 ready.d 시작 훅으로 아래 검증용 큐 4개를 매번 생성합니다. 같은 실행에서 훅을 다시 실행해도 기존 큐를 삭제하거나 메시지를 발행하지 않습니다.

| 종류 | 검증 큐 | DLQ |
| --- | --- | --- |
| Standard | `tf10-check-standard` | `tf10-check-standard-dlq` |
| FIFO | `tf10-check-fifo.fifo` | `tf10-check-fifo-dlq.fifo` |

이 큐는 실제 주문/정산용이 아닙니다. Visibility Timeout 2초·최대 수신 횟수 3회는 기존 TF-10 검증용 값입니다. 시작 훅이 모든 큐를 생성해야 readiness가 성공하며, 훅 변경 시 체크섬으로 Pod를 교체합니다. 별도 생성 명령 없이 Helm 배포·재시작만으로 검증 큐가 준비됩니다. 실제 업무 큐 이름·모드 분리·재시도 수치는 메시지 계약 구현 단계에서 결정합니다.

[공식 Persistence 문서](https://docs.localstack.cloud/aws/developer-tools/snapshots/persistence/)는 Base·Ultimate 지원을 명시합니다. Personal Auth Token 발급만으로 Persistence가 활성화되지 않습니다. 현재 무료 라이선스에서 Standard/FIFO 송수신·삭제·재전달·DLQ 이동을 검증했습니다. 시작 훅 반복 시 기존 메시지가 유지되고, 실제 Pod 재시작 후에는 4개 큐가 자동 생성·기존 메시지가 초기화되며 1/1 Ready로 복귀하는 것을 확인했습니다. 이 구성은 AWS의 IAM·가용성·메시지 내구성 검증을 대신하지 않습니다.

후속 Outbox 작업에서는 로컬 메시지 초기화를 고려한 복구를 별도로 검증합니다. **이미 SQS 발행 성공으로 기록된 이벤트는 큐가 초기화됐다고 자동 재발행되지 않습니다.** 소비 완료 확인·재조정 또는 명시적 재발행이 필요한지 해당 업무 계약에서 정해야 하며, Outbox 도입만으로 발행 후 로컬 유실까지 복구된다고 가정하지 않습니다.

위 port-forward를 실행한 상태에서 Infra 저장소의 검증 도구를 사용합니다. `.venv`는 `python3 -m venv .venv`와 `.venv/bin/python -m pip install -r local/requirements.txt`로 준비합니다.

```bash
.venv/bin/python local/check-sqs.py --endpoint-url http://127.0.0.1:4566 --queue-type standard --deadline-seconds 30
.venv/bin/python local/check-sqs.py --endpoint-url http://127.0.0.1:4566 --queue-type fifo --deadline-seconds 30
```

이 도구는 고유 이름의 임시 Queue·DLQ만 생성해 발행/수신/삭제·미삭제 메시지 재전달·DLQ 이동을 검증하고 정리합니다. 임시 Queue의 Visibility Timeout 2초·최대 수신 횟수 3회는 검증 전용 값이며 실제 업무 Queue 설정이 아닙니다. 실제 AWS 주소와 URL 내 인증정보를 거절하고 테스트용 자격증명을 명시합니다. `local/local_sqs.py`는 이 검증 도구용이며 서비스가 공유할 업무 메시징 SDK는 추후 common 패키지에서 관리합니다.

TF-10은 SNS·Outbox/Inbox·실제 주문 Worker를 구현하지 않습니다. SNS는 초기 범위에서 제외하고 필요 시 재검토합니다. `make dev/clean`의 기존 Identity·Asset·Vite 범위는 유지하며 LocalStack port-forward는 위 명령으로 별도 실행합니다.

### TF-8 실전 Trading·Asset 배포

각 서비스 저장소에서 `docker build -t tradeflow-trading:local .`과 `docker build -t tradeflow-asset:local .`을 실행한 뒤 이미지를 kind에 로드합니다.

```bash
kind load docker-image tradeflow-trading:local tradeflow-asset:local --name tradeflow-local
```

Secret 준비 후 GitOps 저장소에서 독립 release로 설치합니다. 앱·Service 포트는 모두 기존 기본값 8000이며 호스트 포트를 추가 공개하지 않습니다.

```bash
helm upgrade --install trading-live ./charts/app -f ./values/local/trading-live.yaml \
  --kube-context kind-tradeflow-local --namespace tradeflow --create-namespace --wait --timeout 180s
helm upgrade --install asset-live ./charts/app -f ./values/local/asset-live.yaml \
  --kube-context kind-tradeflow-local --namespace tradeflow --create-namespace --wait --timeout 180s
```

Trading에는 키 파일을 연결하지 않으며 Asset에는 `asset-live-jwt-secret`의 공개키만 연결합니다. 현재 두 서비스의 잔고 조회는 자체 DB에 쓰지 않아 마이그레이션을 실행하지 않습니다. DB를 사용하는 기능과 readiness는 해당 기능 구현 시 연결합니다. 이번 values는 생존 검사만 사용하며 자원 requests·limits는 미정 상태를 유지합니다. 동일 `local` 태그로 재배포하면 Identity와 같이 해당 Deployment를 별도로 `rollout restart`해야 합니다.

Identity의 liveness probe는 Pod의 `http` 포트(8000)에 `/health/live`를 요청하며 DB 연결은 검사하지 않습니다. readiness는 `/health/ready`에서 별도 비동기 연결로 `SELECT 1`을 실행합니다. 성공 시 200, DB 오류나 1초 제한 시간 초과 시 503을 반환하며, DB 오류 원문·접속 주소는 응답에 포함하지 않습니다. 점검은 데이터 조회·스키마 검증이나 업무용 연결 풀의 가용성 검증을 대신하지 않습니다.

두 probe는 10초 주기·1초 타임아웃·연속 실패 3회를 사용합니다. liveness 실패는 컨테이너 재시작, readiness 실패는 Service의 새 요청 전달 대상 제외로 처리합니다. readiness는 1회 성공 시 복구합니다. DB 점검 제한과 kubelet 요청 제한이 모두 1초이므로 시간 초과 때는 503 응답 대신 kubelet의 요청 타임아웃으로 실패 판정될 수도 있습니다. DB 장애 시 모든 Identity Pod가 준비되지 않음으로 표시될 수 있습니다. Helm 배포로 Pod가 교체되어 port-forward가 끊기면 `make clean` 후 `make dev`로 다시 연결합니다.

PostgreSQL은 공식 `postgres:16` 이미지의 기능을 그대로 유지하고 프로젝트 규칙에 맞는 `tradeflow-postgres:16` 이름으로 빌드합니다. 이미지 정의는 `local/postgres/Dockerfile`이며, infra 저장소에서 다음 명령으로 준비합니다.

```bash
bash local/prepare-kind-postgres-image.sh
```

이 명령은 이미지를 빌드하고 `tradeflow-local` kind 노드에 로드합니다. DB·볼륨을 초기화하거나 삭제하지 않습니다. Identity 이미지는 `tradeflow-identity:local`을 사용합니다.

앱·DB 리소스는 `tradeflow` namespace에서 서비스 이름으로 구분합니다.

| 종류 | 이름 |
| --- | --- |
| PostgreSQL release·StatefulSet·Service | `postgres` |
| Headless Service | `postgres-headless` |
| DB 초기화 환경변수 Secret | `postgres-env-secret` |
| DB 초기화 스크립트 ConfigMap | `postgres-init-config` |
| DB 저장 공간 PVC | `postgres-data-pvc` |
| Identity 환경변수 Secret | `identity-env-secret` |
| Identity JWT 파일 Secret | `identity-jwt-secret` |

DB·JWT Secret의 실제 값은 Git에 저장하지 않습니다. Helm 템플릿은 release 이름과 용도를 결합해 리소스 이름을 만듭니다. HPA는 `{서비스명}-hpa`, ServiceAccount는 `{서비스명}-sa` 규칙으로 필요할 때 추가합니다.

PVC 이름 변경 시 기존 PV를 보존한 상태에서 새 이름의 PVC로 다시 연결했습니다. 자동 생성된 PV 이름과 내부 저장 경로는 데이터 보존을 위해 유지합니다. PVC를 삭제하고 새로 만들기만 하면 같은 데이터가 자동 연결되는 것은 아닙니다.

## 진행 상태

### PR 검증 CI

현재 Identity·Frontend·Infra·GitOps는 각각 `.github/workflows/ci.yml`로 main 대상 PR을 검사합니다. 일반 브랜치 push만으로는 실행하지 않으며 PR 생성·새 커밋 반영·재오픈 때 실행합니다. 작업 중에는 관련 테스트만 선별 실행하고 전체 검증은 PR에서 확인합니다.

| 저장소 | PR 검사 |
| --- | --- |
| Identity | Runner 전용 PostgreSQL 16·테스트 JWT 키 준비 → Alembic → pytest 전체(기존 DB 통합 테스트 포함) |
| Frontend | npm ci → npm test → TypeScript 검사·Vite 빌드 |
| Infra | local/requirements.txt 설치 → Secret 준비 unittest |
| GitOps | Helm v4.2.2로 Identity·PostgreSQL Chart lint·template |

CI는 실제 `.env`·PEM·Upbit 키·AWS 인증정보 없이 동작하며 로컬 kind에 연결하지 않습니다. 이미지 빌드·배포는 아직 포함하지 않습니다. GitHub에서 PR의 Checks 결과를 확인하고 Merge합니다. 필수 검사·Merge 차단은 CI가 한 번 실행된 뒤 GitHub의 브랜치 보호 규칙에서 별도로 설정해야 합니다.

kind에서 PostgreSQL과 Identity 배포·DB 연결을 확인했습니다. 이전 Compose 컨테이너·네트워크·DB 볼륨과 실행 파일은 제거했으며 kind의 PVC·DB는 유지합니다.

로컬 저장소와 GitHub 원격 저장소를 연결했습니다. 프런트 인증과 kind의 Identity·PostgreSQL 연결을 확인했으며, 실행 방법은 `tradeflow-frontend/README.md`와 이 문서의 kind 실행 절에 정리되어 있습니다.

백엔드 API와 DB, 컨테이너, Terraform, 배포 선언은 각 단계를 확인하며 추가합니다.

### TF-18 자금 API 서비스 인증

Secret 준비 스크립트는 local/.env에 TRADEFLOW_ASSET_FUNDING_STRATEGY_TOKEN과 TRADEFLOW_ASSET_FUNDING_TRADING_TOKEN을 최초 한 번 생성·보존합니다. 두 값은 기존 서비스 토큰과 달라야 하며 .env는 Git 제외·권한600을 유지합니다. 배정용 토큰은 현재 Asset 검증용으로만 공급하고 Strategy 실행/배포는 아직 연결하지 않습니다. 예약용은 Asset 검증용과 Trading 호출용 TRADEFLOW_TRADING_FUNDING_SERVICE_TOKEN으로 각각 공급합니다. 사용자 JWT나 조회용 토큰에 쓰기 권한을 추가하지 않습니다.

기존 local/prepare-kind-secrets.sh 명령을 재실행한 뒤 새 앱 이미지와 values로 배포해야 실행 Pod에 반영됩니다. 토큰 원문은 문서·PR·터미널에 출력하지 않습니다. 이 토큰은 애플리케이션 서비스 인증이며 LocalStack Personal Auth Token과 무관합니다.

### TF-20 실전 Strategy 공개 시세 수집

기존 local/.env의 TRADEFLOW_STRATEGY_LIVE_DB_PASSWORD를 사용해 준비 스크립트가 strategy-live-env-secret과 strategy-market-live-env-secret을 생성합니다. 두 Secret은 같은 서비스 DB의 연결 정보만 포함하며 Identity·Upbit 키·LocalStack 토큰·다른 서비스 호출 토큰을 공급하지 않습니다. API와 Worker가 별도 release라 Secret 이름도 release별로 관리합니다.

기존 prepare-kind-secrets.sh를 실행한 뒤 Strategy 이미지를 빌드·kind 로드하고 GitOps의 strategy-live(API/migration)를 먼저, strategy-market-live(수집 Worker)를 다음에 배포합니다. 추가 호스트 port-forward는 없고 make dev/clean 범위도 바꾸지 않습니다. 조회 UI와 사용자 전략별 구독 API는 아직 연결하지 않았습니다.
