# SPDX-License-Identifier: Apache-2.0
import datetime
import ipaddress
import json
import sys
from pathlib import Path

import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from tests.GatewayTestBase import GatewayTestBase
from tests.fixtures.OAuthServer import OAuthServer


class OAuthFlowTest(GatewayTestBase):
    def _createCertificate(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Local MCP test provider')])
        now = datetime.datetime.now(datetime.timezone.utc)
        certificate = (x509.CertificateBuilder()
                       .subject_name(name).issuer_name(name).public_key(key.public_key())
                       .serial_number(x509.random_serial_number())
                       .not_valid_before(now - datetime.timedelta(minutes=5))
                       .not_valid_after(now + datetime.timedelta(days=1))
                       .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                       .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),
                                      critical=False)
                       .sign(key, hashes.SHA256()))

        certificatePath = self.directory / 'provider.pem'
        keyPath = self.directory / 'provider-key.pem'
        certificatePath.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        keyPath.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                             serialization.NoEncryption()))

        return certificatePath, keyPath

    def configurationArgs(self):
        certificate, key = self._createCertificate()
        secret = self.directory / 'oauth-secret.txt'
        secret.write_text(OAuthServer.CLIENT_SECRET, encoding='utf-8')
        secret.chmod(0o600)

        port = self.allocatePort()
        self.issuer = f'https://127.0.0.1:{port}'
        fixture = Path(__file__).parent / 'fixtures' / 'OAuthServer.py'
        self._provider, logPath = self._spawn([sys.executable, str(fixture), str(port), self.publicURL,
                                               str(certificate), str(key)], 'provider')
        self._waitHTTP(self.issuer + '/health', self._provider, logPath, verify=str(certificate))
        self.environment['SSL_CERT_FILE'] = str(certificate)

        return ['--oauth-issuer', self.issuer, '--oauth-introspection-url', self.issuer + '/introspect',
                '--oauth-client-id', OAuthServer.CLIENT_ID, '--oauth-secret-file', str(secret)]

    def testDiscoverAndAuthorizeResource(self):
        """An OAuth client discovers the issuer and can access only the resource granted by it."""
        endpoint = self.startMCP('desktop')
        entry = json.loads(self.cli('register', 'desktop', endpoint, '--oauth'))
        self.startGateway()

        metadataPath = '/.well-known/oauth-protected-resource/desktop/mcp'
        with self.request('desktop') as response:
            self.assertEqual(response.status_code, 401, 'OAuth challenge is required')
            self.assertIn(self.publicURL + metadataPath, response.headers['WWW-Authenticate'],
                          'Challenge identifies resource metadata')
            self.assertIn('scope="mcp:invoke"', response.headers['WWW-Authenticate'],
                          'Challenge identifies the invocation scope')

        with requests.get(self.baseURL + metadataPath, headers={'Host': self.HOST}, timeout=5) as response:
            self.assertEqual(response.status_code, 200, 'Resource metadata is discoverable')
            self.assertEqual(response.json()['resource'], entry['public_url'], 'Metadata binds the exact resource')
            self.assertEqual(response.json()['authorization_servers'], [self.issuer], 'Metadata advertises the issuer')
            self.assertEqual(response.json()['scopes_supported'], ['mcp:invoke'], 'Metadata advertises invocation scope')

        with self.request('desktop', 'oauth-inactive') as response:
            self.assertEqual(response.status_code, 401, 'Inactive OAuth token is rejected')
        with self.request('desktop', 'oauth-other') as response:
            self.assertEqual(response.status_code, 403, 'Token for another resource is rejected')

        payload = {'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call',
                   'params': {'name': 'identify', 'arguments': {}}}
        for token in ('oauth-no-scope', 'oauth-read-only'):
            with self.request('desktop', token, payload=payload) as response:
                self.assertEqual(response.status_code, 403, 'An OAuth grant without invocation scope must be rejected')
                self.assertIn('error="insufficient_scope"', response.headers['WWW-Authenticate'],
                              'The client receives a scope challenge')

        self.assertEqual(self.callTool('desktop', 'oauth-desktop'), 'desktop', 'Authorized token reaches the MCP')

        self._stopProcess(self._provider)
        with self.request('desktop', 'oauth-desktop') as response:
            self.assertEqual(response.status_code, 503, 'Unavailable OAuth provider fails closed')
