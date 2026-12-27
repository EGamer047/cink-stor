import json
import shutil
import unittest
from unittest.mock import patch

from app import main
from app.cloud_sources import CloudSource
import test_foundation as foundation


@unittest.skipUnless(shutil.which('rclone'), 'rclone executable unavailable')
class CloudSyncIntegration(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    def test_two_way_with_disposable_rclone_alias(self):
        local = self.mount / 'local'
        local.mkdir()
        cloud = self.root / 'cloud'
        (cloud / 'bucket').mkdir(parents=True)
        (local / 'a.txt').write_bytes(b'local')
        (cloud / 'bucket/b.txt').write_bytes(b'cloud')

        def alias(source, values):
            source.config.write_text('[cink]\ntype = alias\nremote = ' + cloud.as_posix() + '\n', encoding='utf8')

        with patch.object(CloudSource, 'write_config', alias), foundation.server() as request:
            response = request('POST', '/api/connections', json={
                'name': 'Disposable', 'protocol': 's3', 'host': 'cloud.invalid', 'username': 'rclone',
                'path': '/bucket', 'password': json.dumps({'provider': 'AWS', 'access_key_id': 'test', 'secret_access_key': 'test'})})
            response.raise_for_status()
            cid = response.json()['id']
            job = request('POST', '/api/jobs', json={
                'name': 'Disposable cloud', 'source_type': 'local', 'source_mount': 'media', 'source_path': 'local',
                'dest_connection': cid, 'dest_path': '', 'sync_mode': 'two_way', 'verify_transfers': True})
            job.raise_for_status()
            jid = job.json()['id']
            preview = main.run_job(jid, True)
            self.assertEqual(preview['status'], 'analyzed', preview['logs'])
            self.assertFalse((cloud / 'bucket/a.txt').exists())
            result = main.run_job(jid)
            self.assertEqual(result['status'], 'success', result['logs'])
            self.assertEqual((cloud / 'bucket/a.txt').read_bytes(), b'local')
            self.assertEqual((local / 'b.txt').read_bytes(), b'cloud')
            (cloud / 'bucket/a.txt').write_bytes(b'changed in cloud')
            result = main.run_job(jid)
            self.assertEqual(result['status'], 'success', result['logs'])
            self.assertEqual((local / 'a.txt').read_bytes(), b'changed in cloud')
