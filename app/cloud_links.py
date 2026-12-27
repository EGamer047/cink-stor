"""Resolve supported shared folder links to provider IDs without fetching arbitrary URLs."""
import base64
import json
import re
from urllib.parse import parse_qs, urlsplit

import requests

from .cloud_sources import parse_config


def resolve(protocol, link, raw):
    try:
        if len(link) > 4096 or any(ord(c) < 32 for c in link):
            raise ValueError()
        url = urlsplit(link)
        if url.scheme != 'https' or url.username or url.password or url.port not in (None, 443) or url.fragment:
            raise ValueError()
        config = parse_config(protocol, raw)
        if protocol == 'gdrive' and url.hostname == 'drive.google.com':
            match = re.fullmatch(r'/drive/(?:u/\d+/)?folders/([A-Za-z0-9_-]+)/*', url.path)
            if not match:
                raise ValueError()
            result = {'root_folder_id': match.group(1)}
            key = parse_qs(url.query).get('resourcekey', [''])[0]
            if key:
                if not re.fullmatch(r'[A-Za-z0-9_-]+', key):
                    raise ValueError()
                result['resource_key'] = key
            return result
        if protocol != 'onedrive' or not (url.hostname in ('1drv.ms', 'onedrive.live.com') or
                                            (url.hostname or '').endswith('.sharepoint.com')):
            raise ValueError()
        token = json.loads(config['token']).get('access_token')
        if not isinstance(token, str) or not token or '\n' in token or '\r' in token:
            raise ValueError()
        encoded = base64.urlsafe_b64encode(link.encode()).decode().rstrip('=')
        # The only destination is Microsoft Graph. Never follow redirects or redeem a link.
        with requests.get('https://graph.microsoft.com/v1.0/shares/u!' + encoded + '/driveItem',
                          headers={'Authorization': 'Bearer ' + token}, timeout=20,
                          allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise ValueError()
            body = bytearray()
            for block in response.iter_content(8192):
                body.extend(block)
                if len(body) > 1024 * 1024:
                    raise ValueError()
        item = json.loads(body)
        drive = (item.get('parentReference') or {}).get('driveId')
        if 'folder' not in item or not isinstance(item.get('id'), str) or not isinstance(drive, str):
            raise ValueError()
        return {'root_folder_id': item['id'], 'drive_id': drive}
    except (ValueError, TypeError, KeyError, requests.RequestException):
        raise ValueError('Could not resolve this folder link. Check the link and provider credentials.') from None
