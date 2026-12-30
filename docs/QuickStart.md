# Quick Start

Publish a local HTTP or stdio MCP server through Local MCP Gateway and connect a cloud AI client. Start with [Project Purpose and Architecture](README.md) for the component definitions.

## 1. Install and open management

Download the platform artifact from a successful [Test and build workflow](https://github.com/company-notes/local-mcp-gateway/actions/workflows/Build.yml).

| Platform | Installation |
|---|---|
| Windows | Run `mcp-gateway-setup.exe`. Setup installs the per-user runtime and opens the management page. The Local MCP Gateway Start menu shortcut opens and unlocks management. |
| Linux / macOS | Extract the `mcp-gateway` executable and its `providers/` directory into a permanent directory. Run `./mcp-gateway manage --open`. |

The browser management interface uses [http://127.0.0.1:9001](http://127.0.0.1:9001). It supports English, Traditional Chinese, and Simplified Chinese. The initial language follows the browser preference; a manual selection is saved in the browser. The launch command unlocks the page for its tab. The [local management security contract](Security.md#4-local-trust-boundary) explains the management key.

For source development and building executables, see [Development and Acceptance](Implementation.md).

## 2. Configure the public connection

Follow [Cloudflare Provisioning](CloudflareProvisioning.md#2-provision-the-device-in-management) to prepare the account and create the device's stable HTTPS origin. Keep the default option to start the background gateway. The management page displays the public origin, connector log location, gateway installation status, and listening status.

An operator who already owns a public HTTPS endpoint can use the manual configuration form to enter its canonical origin and local data port, then select **Install & start service**. This is the integration workflow for an independently managed transport.

## 3. Register a local MCP

For an HTTP service, start a local server using Streamable HTTP, the MCP transport that exchanges JSON-RPC messages over HTTP and can stream responses using Server-Sent Events (SSE).

For a stdio server, install the program on the gateway computer. Complete any sign-in required by that program as the gateway user. For example, a Proton Mail MCP that uses a local credential store needs access to that store when the gateway runs in the background.

In **Registered MCP servers**, select **Register MCP** and fill in:

| Field | Value |
|---|---|
| Display name | A memorable name in any supported language |
| URL slug | Optional stable path identifier |
| Transport | **stdio · Local program** for an executable, **HTTP · Existing endpoint** for an existing server |
| Absolute executable path | For stdio, the installed executable, such as `/usr/local/bin/protonmail-mcp` or `C:\Tools\protonmail-mcp.exe` |
| Arguments | For stdio, add one row per argument. Leave this empty if the program runs without arguments. Paths containing spaces stay in one row without extra quotes. |
| Environment variables | For stdio, add only overrides required by the program. See [storage and trust](Security.md#stdio-profiles). |
| Local MCP endpoint | For HTTP, the complete loopback URL including port and path |
| Upstream bearer credential file | HTTP only. Leave blank for stdio |

Select **Register** and copy the public URL from the new entry. See [Gateway](Gateway.md#2-service-identity) for the identity and endpoint rules.

Select **Issue token** to create the remote access credential. The panel contains one raw token and four copy actions:

| Copy action | Example |
|---|---|
| Token | `lmg_example` |
| Header key | `Authorization` |
| Header value | `Bearer lmg_example` |
| Full header | `Authorization: Bearer lmg_example` |

The public URL has its own copy action. Configure the AI client with this URL and its supported bearer token or HTTP header format. Store the issued credential securely; see [Security](Security.md#2-service-bearer-tokens) for expiry and rotation.

### Example: Desktop Intervention

[Desktop Intervention](https://github.com/bear0330/desktop-intervention) is a Windows desktop service with tools for display effects, notifications, sound, and temporary overlays. Install and start it in the interactive user session, then register:

| Field | Example |
|---|---|
| Display name | Desktop Intervention |
| URL slug | `desktop-intervention` |
| Local MCP endpoint | `http://127.0.0.1:8765/mcp/` |
| Upstream bearer credential file | `%LOCALAPPDATA%/Programs/desktop-intervention/api-token.txt` |

Use the credential file path from the actual installation. The remote AI client receives the gateway-issued token; the gateway uses the local service token according to the [credential separation rules](Security.md#1-credential-ownership).

## 4. Manage a published service

Use **Edit** to change the display name or connection settings. For a managed stdio service, edit the command and argument rows directly. Leave an existing variable value blank to retain it, enter a replacement, or remove its row to delete it. Save and reconnect the client to start a new session. The URL and remote credential stay the same. Unregistering clears the managed launch configuration.

Use **Publish API path** when a local service asks to publish a path of its own API for callers without a gateway credential; see [Published API paths](Gateway.md#6-published-api-paths). Use **Disable** or **Enable** to control remote access, **Revoke token** to withdraw the static credential, and **Unregister** to retire the service. See [Gateway](Gateway.md) and [Security](Security.md) for lifecycle and authorization semantics.

The gateway options also provide **Remove service**, which stops the background gateway and removes its automatic startup registration. Management remains available for reinstalling the service. See [Deployment](Deployment.md) for operational procedures.

## 5. Automate with the CLI

The browser and CLI share the same registry. For a device with an established HTTPS origin:

```bash
mcp-gateway configure --public-url https://mcp-pc01.example.com
mcp-gateway service install
mcp-gateway register system http://127.0.0.1:3002/mcp --display-name "System tools"
mcp-gateway token-issue system
mcp-gateway list
```

Use an empty slug argument to allocate a permanent slug automatically. Use `mcp-gateway --help` for available commands. The global `--data-dir` option selects a private data directory and precedes the command.

For interactive OAuth consent, follow [Security: External OAuth integration](Security.md#3-external-oauth-integration). Before delivering a device, complete the [deployment verification](Deployment.md#3-delivery-verification).

### File-based stdio registration

For file-based CLI automation, create `stdio/mail.json` inside the [private gateway data directory](Deployment.md#2-native-runtime-and-storage). Use the absolute path of your installed executable. For example, after running `protonmail-mcp login` locally as the gateway user, a profile for that third-party program might contain

```json
{
  "command": "/usr/local/bin/protonmail-mcp",
  "args": [],
  "env": {}
}
```

Replace the path for your system. Windows paths in JSON need escaped backslashes. Each optional argument is a separate string. Keep secrets in the program's credential store and check that the background user can unlock it. See [stdio security](Security.md#stdio-profiles) and [session behavior](Gateway.md#stdio-sessions).

Register with `mcp-gateway register mail stdio:mail` and run `mcp-gateway token-issue mail`. Registration validates the profile. The first authorized initialization launches the program.
