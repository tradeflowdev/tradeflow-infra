"""로컬 SQS 검증 도구가 실제 AWS에 연결되지 않도록 접속 경계를 고정합니다."""

from urllib.parse import urlsplit

import boto3
from botocore.config import Config


def create_local_sqs(endpoint_url: str):
    """허용한 로컬 주소에 테스트용 인증만 전달하며 호스트 AWS 프로필을 사용하지 않습니다."""
    parts = urlsplit(endpoint_url)
    allowed_hosts = {
        "localhost", "127.0.0.1", "localstack", "localstack.tradeflow",
        "localstack.tradeflow.svc", "localstack.tradeflow.svc.cluster.local",
    }
    if (
        parts.scheme != "http" or parts.hostname not in allowed_hosts
        or parts.username is not None or parts.password is not None
        or parts.path not in {"", "/"} or parts.query or parts.fragment
    ):
        raise ValueError("로컬 LocalStack HTTP 주소만 사용할 수 있습니다.")
    # 잘못된 포트 형식도 네트워크 요청 전에 거절합니다.
    try:
        if parts.port is None:
            raise ValueError("포트 필요")
    except ValueError:
        raise ValueError("LocalStack 접속 포트를 명시해 주세요.") from None
    return boto3.client(
        "sqs", endpoint_url=endpoint_url, region_name="ap-northeast-2",
        aws_access_key_id="test", aws_secret_access_key="test",
        # 로컬 요청을 시스템 프록시에 전달하지 않고 검증 실패를 SDK 재시도로 숨기지 않습니다.
        config=Config(proxies={}, retries={"total_max_attempts": 1}),
    )
