"""로컬 파일을 읽어 kind 전용 Secret을 준비합니다. 비밀값은 출력하지 않습니다."""

import argparse
import base64
import fcntl
from io import StringIO
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from urllib.parse import quote

from dotenv import dotenv_values


LOCAL_DIR = Path(__file__).resolve().parent
IDENTITY_DIR = LOCAL_DIR.parent.parent / "tradeflow-identity"
CONTEXT = "kind-tradeflow-local"
NAMESPACE = "tradeflow"
SERVICE_TOKEN_NAME = "TRADEFLOW_TRADING_IDENTITY_SERVICE_TOKEN"
ASSET_TOKEN_NAME = "TRADEFLOW_ASSET_TRADING_SERVICE_TOKEN"
PASSWORD_NAMES = (
    "POSTGRES_PASSWORD",
    "TRADEFLOW_IDENTITY_DB_PASSWORD",
    "TRADEFLOW_STRATEGY_PAPER_DB_PASSWORD",
    "TRADEFLOW_STRATEGY_LIVE_DB_PASSWORD",
    "TRADEFLOW_TRADING_PAPER_DB_PASSWORD",
    "TRADEFLOW_TRADING_LIVE_DB_PASSWORD",
    "TRADEFLOW_ASSET_PAPER_DB_PASSWORD",
    "TRADEFLOW_ASSET_LIVE_DB_PASSWORD",
    "TRADEFLOW_NOTIFICATION_DB_PASSWORD",
)


def run(arguments: list[str], payload: bytes | None = None) -> bytes:
    """명령의 비밀값·오류 원문을 화면에 노출하지 않고 결과만 반환합니다."""
    result = subprocess.run(arguments, input=payload, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{arguments[0]} 작업 실패: 연결·권한·입력 파일을 확인해 주세요.")
    return result.stdout


def load_postgres_env(path: Path) -> dict[str, str]:
    """실제 .env에서 필요한 DB 항목만 선택하며 호스트 환경변수로 대체하지 않습니다."""
    if not path.is_file():
        raise ValueError("local/.env가 필요합니다. .env.example을 복사하고 값을 채워 주세요.")
    # 비밀번호의 ${...}도 원문으로 보존합니다. 셸 명령으로 source하지 않습니다.
    values = dotenv_values(path, interpolate=False)
    missing = [name for name in PASSWORD_NAMES if not values.get(name)]
    if missing:
        raise ValueError("필수 비밀번호 누락: " + ", ".join(missing))
    selected = {name: values[name] for name in PASSWORD_NAMES}
    selected["POSTGRES_USER"] = values.get("POSTGRES_USER") or "postgres"
    selected["POSTGRES_DB"] = values.get("POSTGRES_DB") or selected["POSTGRES_USER"]
    return selected


def make_identity_env(postgres: dict[str, str]) -> dict[str, str]:
    """Identity 전용 계정의 비밀번호로 kind 내부 접속 주소를 구성합니다."""
    password = quote(postgres["TRADEFLOW_IDENTITY_DB_PASSWORD"], safe="")
    return {
        "TRADEFLOW_IDENTITY_DATABASE_URL": (
            f"postgresql+psycopg://tradeflow_identity:{password}"
            "@postgres:5432/tradeflow_identity"
        )
    }


def load_or_create_service_token(path: Path, name: str = SERVICE_TOKEN_NAME) -> str:
    """원본 .env에 인증값이 없을 때 한 번 추가하고 기존 값·비밀번호는 그대로 유지합니다."""
    # 파일 잠금으로 동시 실행에서도 서로 다른 인증값을 만들지 않습니다.
    with path.open("r+", encoding="utf-8") as source:
        fcntl.flock(source.fileno(), fcntl.LOCK_EX)
        content = source.read()
        values = dotenv_values(stream=StringIO(content), interpolate=False)
        if name in values:
            token = values[name]
            if token is None or re.fullmatch(r"[A-Za-z0-9_-]{43,}", token) is None:
                raise ValueError("서비스 인증값의 원본을 확인해 주세요. 기존 값을 자동 교체하지 않습니다.")
            os.fchmod(source.fileno(), 0o600)
            return token
        token = secrets.token_urlsafe(32)
        # 기존 파일을 다시 쓰지 않고 끝에 추가해 비밀번호·따옴표·주석을 보존합니다.
        source.seek(0, os.SEEK_END)
        source.write(("\n" if content and not content.endswith("\n") else "") +
                     f"\n# 내부 서비스 전용 인증값 (자동 생성, 원문 공유 금지)\n{name}={token}\n")
        os.fchmod(source.fileno(), 0o600)
        source.flush()
        os.fsync(source.fileno())
        return token


def load_localstack_env(path: Path) -> dict[str, str]:
    """계정 Auth Token은 LocalStack 전용으로만 선택하며 다른 Secret에 섞지 않습니다."""
    values = dotenv_values(path, interpolate=False)
    if "LOCALSTACK_AUTH_TOKEN" not in values:
        return {}
    token = values["LOCALSTACK_AUTH_TOKEN"]
    if not token or any(char.isspace() for char in token):
        raise ValueError("LocalStack 인증값을 확인해 주세요.")
    return {"LOCALSTACK_AUTH_TOKEN": token}


def make_trading_live_env(postgres: dict[str, str], token: str) -> dict[str, str]:
    """실전 Trading의 DB 계정과 내부 인증값만 선택하고 다른 비밀값은 전달하지 않습니다."""
    password = quote(postgres["TRADEFLOW_TRADING_LIVE_DB_PASSWORD"], safe="")
    return {
        "TRADEFLOW_TRADING_DATABASE_URL": (
            f"postgresql+psycopg://tradeflow_trading_live:{password}"
            "@postgres:5432/tradeflow_trading_live"
        ),
        SERVICE_TOKEN_NAME: token,
    }


def make_asset_live_env(postgres: dict[str, str], token: str) -> dict[str, str]:
    """Asset에는 자신의 DB와 Trading 호출용 인증값만 전달합니다."""
    password = quote(postgres["TRADEFLOW_ASSET_LIVE_DB_PASSWORD"], safe="")
    return {
        "TRADEFLOW_ASSET_DATABASE_URL": (
            f"postgresql+psycopg://tradeflow_asset_live:{password}"
            "@postgres:5432/tradeflow_asset_live"
        ),
        ASSET_TOKEN_NAME: token,
    }



def make_strategy_live_env(postgres: dict[str, str]) -> dict[str, str]:
    """공개 시세만 읽는 실전 Strategy에는 자신의 DB 연결 정보만 공급합니다."""
    password = quote(postgres["TRADEFLOW_STRATEGY_LIVE_DB_PASSWORD"], safe="")
    return {"TRADEFLOW_STRATEGY_DATABASE_URL": (
        f"postgresql+psycopg://tradeflow_strategy_live:{password}@postgres:5432/tradeflow_strategy_live"
    )}


def load_jwt_files() -> dict[str, bytes]:
    """기존 키는 유지하고, 두 파일이 모두 없을 때만 개발용 키 쌍을 생성합니다."""
    private_path = IDENTITY_DIR / ".secrets/jwt-private.pem"
    public_path = IDENTITY_DIR / ".secrets/jwt-public.pem"
    if not private_path.exists() and not public_path.exists():
        run(["bash", str(IDENTITY_DIR / "scripts/generate-jwt-keys.sh")])
    if not private_path.is_file() or not public_path.is_file():
        raise ValueError("JWT PEM 두 파일이 모두 필요합니다. 기존 키는 덮어쓰지 않습니다.")
    # 암호화된 개인키의 대화형 비밀번호 입력은 사용하지 않습니다.
    private_public = run([
        "openssl", "pkey", "-in", str(private_path), "-passin", "pass:",
        "-pubout", "-outform", "DER",
    ])
    public = run(["openssl", "pkey", "-pubin", "-in", str(public_path), "-outform", "DER"])
    if private_public != public:
        raise ValueError("JWT 개인키와 공개키가 같은 쌍이 아닙니다.")
    return {"jwt-private.pem": private_path.read_bytes(), "jwt-public.pem": public_path.read_bytes()}


def secret_resource(name: str, values: dict[str, str | bytes]) -> dict:
    """Secret 선언을 메모리에서만 만들고 파일로 저장하지 않습니다."""
    return {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "namespace": NAMESPACE},
        "type": "Opaque",
        "data": {
            key: base64.b64encode(value.encode() if isinstance(value, str) else value).decode()
            for key, value in values.items()
        },
    }


def load_encryption_file() -> dict[str, bytes]:
    """기존 로컬 마스터 키만 읽습니다. 유실된 키를 자동 재생성하지 않습니다."""
    path = IDENTITY_DIR / ".secrets/upbit-master.key"
    key = path.read_bytes()
    if len(key) != 32:
        raise ValueError("로컬 마스터 키는 32바이트여야 합니다.")
    return {"upbit-master.key": key}


def sync_secret(resource: dict) -> str:
    """기존 메타데이터를 유지하며 Secret 값만 갱신합니다. 같은 값이면 변경하지 않습니다."""
    kubectl = ["kubectl", "--context", CONTEXT, "-n", NAMESPACE]
    name = resource["metadata"]["name"]
    current = run(kubectl + ["get", "secret", name, "--ignore-not-found=true", "-o", "json"])
    if current.strip():
        existing = json.loads(current)
        old_annotation = existing["metadata"].get("annotations", {}).get("kubectl.kubernetes.io/last-applied-configuration")
        if existing.get("data", {}) == resource["data"] and existing.get("type") == "Opaque" and old_annotation is None:
            return "변경 없음"
        # resourceVersion을 유지해 동시에 다른 작업이 수정하면 덮어쓰지 않고 실패합니다.
        existing["data"] = resource["data"]
        existing["type"] = "Opaque"
        # 예전 수동 apply의 비밀값 사본이 annotation에 남지 않도록 제거합니다.
        existing["metadata"].get("annotations", {}).pop("kubectl.kubernetes.io/last-applied-configuration", None)
        run(kubectl + ["replace", "-f", "-"], json.dumps(existing).encode())
        return "갱신 완료"
    run(kubectl + ["create", "-f", "-"], json.dumps(resource).encode())
    return "생성 완료"


def main() -> None:
    parser = argparse.ArgumentParser(description="로컬 .env·PEM·마스터 키로 kind Secret을 준비합니다.")
    parser.add_argument("--env-file", type=Path, default=LOCAL_DIR / ".env")
    options = parser.parse_args()

    # 누락 파일·비밀번호·잘못된 키 쌍은 Secret 변경 전에 확인합니다.
    postgres = load_postgres_env(options.env_file)
    jwt_files = load_jwt_files()
    encryption_file = load_encryption_file()
    localstack_env = load_localstack_env(options.env_file)
    service_token = load_or_create_service_token(options.env_file)
    asset_token = load_or_create_service_token(options.env_file, ASSET_TOKEN_NAME)
    funding_strategy = load_or_create_service_token(options.env_file, "TRADEFLOW_ASSET_FUNDING_STRATEGY_TOKEN")
    funding_trading = load_or_create_service_token(options.env_file, "TRADEFLOW_ASSET_FUNDING_TRADING_TOKEN")
    if len({asset_token, service_token, funding_strategy, funding_trading}) != 4:
        raise ValueError("서비스 간 인증값은 호출 경계별로 달라야 합니다.")
    identity_env = make_identity_env(postgres) | {
        "TRADEFLOW_IDENTITY_TRADING_SERVICE_TOKEN": service_token,
    }
    strategy_env = make_strategy_live_env(postgres)
    resources = [
        # API와 Worker는 같은 서비스 DB를 쓰되 release별 Secret 이름을 유지합니다.
        secret_resource("strategy-live-env-secret", strategy_env),
        secret_resource("strategy-market-live-env-secret", strategy_env),
        secret_resource("postgres-env-secret", postgres),
        secret_resource("identity-env-secret", identity_env),
        secret_resource("identity-jwt-secret", jwt_files),
        secret_resource("identity-encryption-secret", encryption_file),
        # 실전용 Secret입니다. 모의 Trading·Asset·Strategy에 이 인증값을 배포하지 않습니다.
        secret_resource("trading-live-env-secret", make_trading_live_env(postgres, service_token) | {
            "TRADEFLOW_TRADING_ASSET_SERVICE_TOKEN": asset_token,
            "TRADEFLOW_TRADING_FUNDING_SERVICE_TOKEN": funding_trading,
        }),
        secret_resource("asset-live-env-secret", make_asset_live_env(postgres, asset_token) | {
            "TRADEFLOW_ASSET_FUNDING_STRATEGY_TOKEN": funding_strategy,
            "TRADEFLOW_ASSET_FUNDING_TRADING_TOKEN": funding_trading,
        }),
        # Asset은 로그인 검증용 공개키만 받으며 개인키·Upbit 마스터 키는 전달하지 않습니다.
        secret_resource("asset-live-jwt-secret", {"jwt-public.pem": jwt_files["jwt-public.pem"]}),
    ]
    # LocalStack 계정 토큰이 원본 파일에 있을 때만 전용 Secret을 준비합니다.
    if localstack_env:
        resources.append(secret_resource("localstack-auth-secret", localstack_env))

    # namespace는 Helm에서 먼저 준비합니다. 이 스크립트는 Secret만 관리합니다.
    run(["kubectl", "--context", CONTEXT, "get", "namespace", NAMESPACE, "-o", "name"])
    for resource in resources:
        print(f"{resource['metadata']['name']}: {sync_secret(resource)}")
    print("DB 비밀번호 변경·Pod 재시작은 수행하지 않습니다.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError):
        # 예외 메시지에 외부 도구나 파서의 입력 원문이 섞일 수 있어 traceback은 출력하지 않습니다.
        raise SystemExit("Secret 준비 실패: .env·PEM·로컬 마스터 키 파일·kind 연결·namespace를 확인해 주세요.") from None
