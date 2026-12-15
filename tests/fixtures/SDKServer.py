# SPDX-License-Identifier: Apache-2.0
import sys

from mcp.server.fastmcp import FastMCP


class SDKServer:
    def __init__(self, name, port):
        self._name = name
        self._server = FastMCP(name, host='127.0.0.1', port=port, streamable_http_path='/mcp/',
                               json_response=True, stateless_http=True)
        self._server.add_tool(self.identify)

    def identify(self) -> str:
        """Identify the registered upstream service."""
        return self._name

    def run(self):
        self._server.run(transport='streamable-http')


if __name__ == '__main__':
    SDKServer(sys.argv[2], int(sys.argv[1])).run()
