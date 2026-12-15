# SPDX-License-Identifier: Apache-2.0
from tests.GatewayTestBase import GatewayTestBase


class StreamingFlowTest(GatewayTestBase):
    def testStreamAndCallIndependentServices(self):
        """An AI client receives events incrementally and can call another registered server."""
        endpoint = self.startMCP('events')
        other = self.startMCP('tools')
        entry, token = self.register('events', endpoint)
        otherEntry, otherToken = self.register('tools', other)
        self.startGateway()

        with self.request('events', token, method='GET', stream=True) as response:
            self.assertEqual(response.status_code, 200, 'SSE response is available')
            self.assertIn('text/event-stream', response.headers['Content-Type'], 'SSE media type is preserved')

            lines = response.iter_lines(chunk_size=1)
            self.assertEqual(next(lines), b'data: first', 'First event is available')
            self.assertEqual(self.callTool('tools', otherToken), 'tools', 'Another service remains available')

            self.releaseStream(endpoint)
            self.assertIn(b'data: second', list(lines), 'Second event is forwarded')

        with self.request('events', token, method='DELETE') as response:
            self.assertEqual(response.status_code, 204, 'Session termination method is forwarded')
