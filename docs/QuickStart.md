# Quick Start

Local MCP Gateway provides a browser-based management interface for configuring and publishing local MCP services. Read [Project Purpose and Architecture](README.md) for the system design.

## 1. Install and open management

Download the Windows setup executable from a successful [build workflow](https://github.com/company-notes/local-mcp-gateway/actions/workflows/Build.yml). Setup installs the console and windowless launchers in a shared per-user runtime, opens the management interface in the default browser, and creates a **Local MCP Gateway** Start menu shortcut. The management process starts at Windows logon.

Open the Start menu shortcut to launch and unlock management. The language selector supports English, Traditional Chinese and Simplified Chinese. The initial language follows the browser's preferred supported language; an explicit selection is saved in that browser. The same gateway configuration and MCP registrations are used in all languages. The interface is available at [http://127.0.0.1:9001](http://127.0.0.1:9001). The launcher transfers the management credential in a URL fragment, which the page removes immediately. The browser retains the credential for the tab's session. Opening the URL directly in a new tab requires the management key from the private data directory.

For source development, use an editable installation from the repository with Python 3.11 or later and cloudflared on PATH. On Linux and macOS, the packaged distribution contains the gateway executable and its providers directory; retain them together. Launch the interface:

```bash
python -m pip install -e .
mcp-gateway manage --open
```

The gateway can also be built using `python -m pip install . pyinstaller` and `python scripts/Build.py`. Windows builds require NSIS and produce `mcp-gateway-setup.exe`; Linux and macOS produce standalone executables. Keep standalone executables in a permanent installation directory before installing a background service.

## 2. Configure and start the gateway

In **Public tunnel**, select the bundled Cloudflare provider, enter the domain and API token, optionally choose a device name, and select **Create tunnel & configure gateway**. The gateway saves the returned HTTPS origin automatically and starts its background service by default. See [Cloudflare Provisioning](CloudflareProvisioning.md) for account preparation, connector lifecycle and credential handling.

For an existing HTTPS endpoint, use the manual setup form and select **Install & start service** after saving. The **Gateway options** section sets the local data port (9000 by default) and optional OAuth provider; see [Security](Security.md). The management interface shows whether the operating-system background service is installed and whether the gateway port is listening. Refresh to update the status. Select **Remove service** to stop the background gateway and remove automatic startup. The management page remains available, so you can install it again.

Windows uses a per-user scheduled logon task, Linux uses a systemd user service, and macOS uses a LaunchAgent. Configuration and registrations survive service removal. Linux unattended operation after logout requires user lingering as appropriate.

## 3. Register an MCP

Start a local Streamable HTTP MCP server. In **Registered MCP servers**, select **Register MCP**, enter a display name and the full local endpoint. Optionally enter a stable URL slug, or leave it blank for automatic allocation, then select **Register**. The registry displays the stable public URL and local endpoint. Use **Copy URL** to configure a remote MCP client.

Select **Issue token** to create a service-specific bearer credential. Copy the public URL and authentication fields to the authorized client when displayed. The token panel displays a single raw token field with four copy buttons: raw token, header key (`Authorization`), header value (`Bearer <issued-token>`), and complete HTTP header. Use the separate URL copy button for the MCP endpoint. Issuing a replacement rotates the previous credential. Use **Edit** to change the display name or upstream endpoint while preserving the URL and credential, **Disable** or **Enable** to control remote access, **Revoke token** to invalidate the static credential, and **Unregister** to retire the service. A retired name remains reserved.

### Desktop Intervention

[Desktop Intervention](https://github.com/bear0330/desktop-intervention) is a Windows desktop-control service exposing an authenticated Streamable HTTP MCP endpoint. Install and start its runtime in the user's interactive session. Register the following fields:

| Field | Example |
|---|---|
| Display name | Desktop Intervention |
| URL slug | desktop-intervention (optional) |
| Local MCP endpoint | http://127.0.0.1:8765/mcp/ |
| Upstream bearer credential file | %LOCALAPPDATA%/Programs/desktop-intervention/api-token.txt |

Use the actual credential file path from the Desktop Intervention installation. The gateway validates the remote token and independently sends the local upstream credential. The local token stays on the device.

## 4. Automation and CLI

The same registry is available to automation through the CLI. To configure and install without a browser:

```bash
mcp-gateway configure --public-url https://mcp-pc01.example.com
mcp-gateway service install
mcp-gateway register system http://127.0.0.1:3002/mcp --display-name "System tools"
mcp-gateway token-issue system
mcp-gateway list
```

Run `mcp-gateway --help` for all operations. `mcp-gateway manage --open` launches or opens the local administration interface; `mcp-gateway manage --stop` stops only the management process. The configuration and registry are stored in the user's private data directory. Use `--data-dir` before the command to select a different private directory. Runtime logs are stored in gateway.log and management.log.

## 5. OAuth

Configure an existing HTTPS OAuth authorization server and an RFC 7662 token introspection client:

```bash
mcp-gateway configure --public-url https://mcp-pc01.example.com \
  --oauth-issuer https://auth.example.com \
  --oauth-introspection-url https://auth.example.com/introspect \
  --oauth-client-id gateway-pc01 \
  --oauth-secret-file /private/gateway-client-secret.txt
```

Register eligible resources and customer grants at the authorization server before enabling the service with `mcp-gateway register system http://127.0.0.1:3002/mcp --oauth`. The provider must return active, exp, sub, iss and an aud equal to the exact public MCP resource (or a single-element array containing it) in introspection responses. The gateway publishes protected resource metadata and validates the provider's result. Provider selection, client registration, consent, resource provisioning and real cloud AI interoperability are integration work described in [Security](Security.md).

## 6. Verify locally

Follow the [development and test commands](Implementation.md#3-development-and-test-commands). Production rollout requires the [acceptance tests](Implementation.md#2-acceptance-test-matrix), including the actual cloud AI client, authorization provider, and configured tunnel.
