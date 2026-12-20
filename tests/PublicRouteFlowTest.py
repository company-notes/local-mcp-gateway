# SPDX-License-Identifier: Apache-2.0
import json

from tests.GatewayTestBase import GatewayTestBase
from tests.fixtures.MCPServer import MCPServer


class PublicRouteFlowTest(GatewayTestBase):
    """A service publishes chosen paths of its own API, which callers without a gateway credential can reach."""

    def setUp(self):
        super().setUp()
        endpoint = self.startMCP('desktop', upstreamToken='local-desktop-secret')
        _entry, self.token = self.register('desktop', endpoint, '--upstream-secret-file',
                                           str(self.directory / 'desktop.token'))

    def testAssistantHookPollsSignalWithoutCredential(self):
        """A hook without secrets polls a published path; the service alone decides what each path requires."""
        self.startGateway()
        with self.requestPublic('desktop', 'api/signal') as response:
            self.assertEqual(response.status_code, 404, 'Only published paths are routed')

        entry = json.loads(self.cli('route-publish', 'desktop', 'api/signal'))
        self.assertEqual(entry['public_routes'],
                         [{'path': 'api/signal', 'public_url': self.publicURL + '/desktop/api/signal',
                           'upstream_path': '/api/signal', 'requests_per_minute': None}],
                         'The service lists its published path and public URL')

        with self.requestPublic('desktop', 'api/signal') as response:
            self.assertEqual(response.status_code, 200, 'A published path needs no gateway credential')
            observed = response.json()
        self.assertEqual(observed['signal'], MCPServer.SIGNAL, 'The service answers the hook')
        self.assertIsNone(observed['authorization'], 'The gateway never lends its upstream credential to public calls')

        callerHeaders = {'Authorization': 'Bearer caller-own', 'Cookie': 'tracking=1'}
        with self.requestPublic('desktop', 'api/signal?after=3', 'POST', callerHeaders, data='payload') as response:
            observed = response.json()
            self.assertNotIn('Set-Cookie', response.headers, 'Cookies of one service never reach the shared origin')
        self.assertEqual((observed['method'], observed['query'], observed['body'], observed['authorization']),
                         ('POST', 'after=3', 'payload', 'Bearer caller-own'),
                         'The request arrives as the caller sent it')
        self.assertIsNone(observed['cookie'], 'Cookies for the shared origin are not forwarded')

        self.cli('route-publish', 'desktop', 'v1/private', '--upstream-path', '/api/private')
        with self.requestPublic('desktop', 'v1/private') as response:
            self.assertEqual(response.status_code, 401, 'The service rejects callers without its own credential')
            self.assertEqual(response.headers['WWW-Authenticate'], 'Bearer realm="fixture"',
                             'The service challenge reaches the caller')

        serviceCredential = {'Authorization': f'Bearer {MCPServer.API_TOKEN}'}
        with self.requestPublic('desktop', 'v1/private', headers=serviceCredential) as response:
            self.assertEqual(response.json(), {'private': 'desktop'}, 'The service credential opens its own path')

        self.assertEqual(self.callTool('desktop', self.token), 'desktop', 'The MCP keeps its gateway credential')
        with self.request('desktop') as response:
            self.assertEqual(response.status_code, 401, 'The MCP still requires the gateway credential')

        self.cli('disable', 'desktop')
        with self.requestPublic('desktop', 'api/signal') as response:
            self.assertEqual(response.status_code, 503, 'Disabling a service closes its published paths')
        self.cli('enable', 'desktop')

        self.cli('route-unpublish', 'desktop', 'api/signal')
        with self.requestPublic('desktop', 'api/signal') as response:
            self.assertEqual(response.status_code, 404, 'An unpublished path is no longer routed')

    def testRateLimitAppliesOnlyToItsPath(self):
        """An administrator limits a busy published path without affecting the MCP or other paths."""
        self.cli('route-publish', 'desktop', 'api/signal', '--requests-per-minute', '2')
        self.cli('route-publish', 'desktop', 'v2/signal', '--upstream-path', '/api/signal')
        self.startGateway()

        statuses = []
        for _attempt in range(3):
            with self.requestPublic('desktop', 'api/signal') as response:
                statuses.append(response.status_code)
                retryAfter = response.headers.get('Retry-After')
        self.assertEqual(statuses, [200, 200, 429], 'The third request in a minute exceeds the limit')
        self.assertEqual(retryAfter, '60', 'The caller learns when to retry')

        with self.requestPublic('desktop', 'v2/signal') as response:
            self.assertEqual(response.status_code, 200, 'A path without a limit stays available')
        self.assertEqual(self.callTool('desktop', self.token), 'desktop', 'The MCP keeps its own capacity')
