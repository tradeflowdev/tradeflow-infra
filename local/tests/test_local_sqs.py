"""로컬 검증 도구가 실수로 실제 AWS 주소·자격증명을 사용하지 않는지 확인합니다."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("local_sqs", Path(__file__).resolve().parents[1] / "local_sqs.py")
local_sqs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local_sqs)


class LocalSqsBoundaryTests(unittest.TestCase):
    def test_real_aws_or_url_credentials_are_rejected_before_client_creation(self):
        for address in [
            "https://sqs.ap-northeast-2.amazonaws.com", "http://example.com:4566",
            "http://test:private@localhost:4566", "http://localhost:4566/queue",
            "http://localhost:4566?token=private", "http://localhost:invalid",
            "http://localhost",
        ]:
            with self.subTest(address=address), patch.object(local_sqs.boto3, "client") as client:
                with self.assertRaises(ValueError):
                    local_sqs.create_local_sqs(address)
                client.assert_not_called()

    def test_local_client_explicitly_uses_test_credentials_without_profile(self):
        with patch.object(local_sqs.boto3, "client") as client:
            local_sqs.create_local_sqs("http://localstack.tradeflow.svc:4566")
        options = client.call_args.kwargs
        self.assertEqual(options["aws_access_key_id"], "test")
        self.assertEqual(options["aws_secret_access_key"], "test")
        self.assertEqual(options["endpoint_url"], "http://localstack.tradeflow.svc:4566")
        self.assertEqual(options["config"].proxies, {})
