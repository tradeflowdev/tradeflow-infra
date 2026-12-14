"""실제 비밀번호·클러스터 없이 Secret 준비의 입력 처리와 갱신을 검증합니다."""

import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit


spec = importlib.util.spec_from_file_location(
    "prepare_kind_secrets", Path(__file__).resolve().parents[1] / "prepare-kind-secrets.py"
)
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class SecretPreparationTests(unittest.TestCase):
    def test_dotenv_preserves_quoted_password_and_limits_keys(self):
        """공백·예약문자·달러가 든 비밀번호와 다른 서비스 설정을 구분합니다."""
        password = 'test @:#/%${UNCHANGED} value'
        text = '\n'.join(f"{name}='{password}'" for name in prepare.PASSWORD_NAMES)
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            env_file.write_text(text + '\nUNRELATED_SECRET=exclude-me\n')
            values = prepare.load_postgres_env(env_file)
        self.assertEqual(values['TRADEFLOW_IDENTITY_DB_PASSWORD'], password)
        self.assertNotIn('UNRELATED_SECRET', values)
        self.assertEqual(values['POSTGRES_USER'], 'postgres')
        self.assertEqual(values['POSTGRES_DB'], 'postgres')
        identity = prepare.make_identity_env(values)
        self.assertEqual(list(identity), ['TRADEFLOW_IDENTITY_DATABASE_URL'])
        url = urlsplit(identity['TRADEFLOW_IDENTITY_DATABASE_URL'])
        self.assertEqual(unquote(url.password), password)
        self.assertEqual(url.hostname, 'postgres')
        self.assertEqual(url.path, '/tradeflow_identity')

    def test_missing_password_fails_without_using_host_environment(self):
        """호스트 환경변수로 파일의 누락을 숨기지 않고 Secret 변경 전에 중단합니다."""
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / '.env'
            env_file.write_text('POSTGRES_PASSWORD=test-only\n')
            with patch.dict('os.environ', {name: 'host-only' for name in prepare.PASSWORD_NAMES}):
                with self.assertRaises(ValueError):
                    prepare.load_postgres_env(env_file)

    def test_partial_key_pair_is_never_overwritten(self):
        """PEM 한 파일만 있어도 기존 파일을 덮어쓰지 않습니다."""
        with tempfile.TemporaryDirectory() as directory:
            identity = Path(directory)
            (identity / '.secrets').mkdir()
            private = identity / '.secrets/jwt-private.pem'
            private.write_text('existing-test-key')
            with patch.object(prepare, 'IDENTITY_DIR', identity), patch.object(prepare, 'run') as run:
                with self.assertRaises(ValueError):
                    prepare.load_jwt_files()
                run.assert_not_called()
            self.assertEqual(private.read_text(), 'existing-test-key')

    def test_unchanged_secret_does_not_write(self):
        resource = prepare.secret_resource('identity-env-secret', {'EXAMPLE': 'test-only'})
        with patch.object(prepare, 'run', return_value=json.dumps(resource).encode()) as run:
            self.assertEqual(prepare.sync_secret(resource), '변경 없음')
            self.assertEqual(run.call_count, 1)

    def test_master_key_missing_or_invalid_is_never_recreated(self):
        """암호화 키가 없거나 손상됐으면 기존 암호문 복구를 위해 덮어쓰지 않고 중단합니다."""
        with tempfile.TemporaryDirectory() as directory:
            identity = Path(directory)
            path = identity / '.secrets/upbit-master.key'
            path.parent.mkdir()
            with patch.object(prepare, 'IDENTITY_DIR', identity):
                with self.assertRaises(OSError):
                    prepare.load_encryption_file()
                self.assertFalse(path.exists())
                path.write_bytes(b'invalid')
                with self.assertRaises(ValueError):
                    prepare.load_encryption_file()
                self.assertEqual(path.read_bytes(), b'invalid')
                path.write_bytes(b'x' * 32)
                self.assertEqual(prepare.load_encryption_file(), {'upbit-master.key': b'x' * 32})

    def test_update_preserves_metadata_and_removes_old_secret_copy(self):
        """갱신 시 동시성 정보는 유지하고 과거 apply annotation의 비밀값 사본은 제거합니다."""
        desired = prepare.secret_resource('identity-env-secret', {'EXAMPLE': 'new-test-only'})
        existing = prepare.secret_resource('identity-env-secret', {'EXAMPLE': 'old-test-only'})
        existing['metadata'].update({
            'resourceVersion': '42',
            'labels': {'owner': 'test'},
            'annotations': {'kubectl.kubernetes.io/last-applied-configuration': 'old-copy'},
        })
        with patch.object(prepare, 'run', side_effect=[json.dumps(existing).encode(), b'']) as run:
            self.assertEqual(prepare.sync_secret(desired), '갱신 완료')
            command, payload = run.call_args.args
        self.assertEqual(command[-3:], ['replace', '-f', '-'])
        updated = json.loads(payload)
        self.assertEqual(updated['metadata']['resourceVersion'], '42')
        self.assertEqual(updated['metadata']['labels'], {'owner': 'test'})
        self.assertNotIn('kubectl.kubernetes.io/last-applied-configuration', updated['metadata']['annotations'])
        self.assertEqual(base64.b64decode(updated['data']['EXAMPLE']), b'new-test-only')
        self.assertNotIn('new-test-only', ' '.join(command))

    def test_creation_uses_only_standard_input_for_secret_values(self):
        resource = prepare.secret_resource('postgres-env-secret', {'EXAMPLE': 'test-secret-value'})
        with patch.object(prepare, 'run', side_effect=[b'', b'']) as run:
            self.assertEqual(prepare.sync_secret(resource), '생성 완료')
            command, payload = run.call_args.args
        self.assertEqual(command[-3:], ['create', '-f', '-'])
        self.assertIn('kind-tradeflow-local', command)
        self.assertNotIn('test-secret-value', ' '.join(command))
        self.assertEqual(json.loads(payload), resource)


if __name__ == '__main__':
    unittest.main()
