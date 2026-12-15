# Quick Start

This guide describes the first implementation's CLI and executable deployment. Read [Project Purpose and Architecture](README.md) for the system design.

## Install and configure

Install from a checkout using Python 3.11 or later:

```bash
python -m pip install .
mcp-gateway configure --public-url https://mcp-pc01.example.com
mcp-gateway start
```

Choose your own HTTPS origin and configure its tunnel as described in [Deployment](Deployment.md). The gateway listens on 127.0.0.1:9000 by default. It validates the configured public Host header. The gateway can also be built as an independent executable using `python -m pip install . pyinstaller` and `python scripts/Build.py`. Keep the resulting executable in a permanent installation directory. On Windows, retain both the console executable and the background executable in the same directory.

## Publish a local MCP

In a second terminal, register a running Streamable HTTP server:

```bash
mcp-gateway register system http://127.0.0.1:3002/mcp
mcp-gateway token-issue system
mcp-gateway list
```

Use the returned public URL with the generated bearer credential. The credential is displayed once; store it securely. Reissuing it rotates the previous credential. The default lifetime is 90 days. `token-revoke`, `disable`, `enable`, `update`, and `unregister` manage access and the service lifecycle. A retired service name remains reserved.

### Desktop Intervention

[Desktop Intervention](https://github.com/bear0330/desktop-intervention) is a Windows desktop-control service that exposes an authenticated Streamable HTTP MCP endpoint. Install and start its runtime in the user's interactive desktop session. Register its canonical endpoint with its local bearer credential file:

```powershell
mcp-gateway register desktop http://127.0.0.1:8765/mcp/ --upstream-secret-file "$env:LOCALAPPDATA/Programs/desktop-intervention/api-token.txt"
mcp-gateway token-issue desktop
```

The actual credential path depends on the Desktop Intervention installation directory. The gateway validates the remote token and independently sends the registered local bearer credential to Desktop Intervention. Its local token remains on the device.

## Run in the background

Stop the foreground instance, then install the user-level background service:

```bash
mcp-gateway service install
```

Linux uses a systemd user service, macOS uses a LaunchAgent, and Windows uses a per-user scheduled logon task. These run under the same identity as the local registry and desktop services. Windows uses the packaged windowless executable when available. Remove the service with `mcp-gateway service uninstall`. Linux unattended operation after logout requires the administrator to enable user lingering as appropriate.

The configuration and registry are in the user's private data directory. Use `--data-dir` before the command to select another private directory. Runtime logs are stored in gateway.log.

## OAuth

Configure an existing HTTPS OAuth authorization server and an RFC 7662 token introspection client:

```bash
mcp-gateway configure --public-url https://mcp-pc01.example.com \
  --oauth-issuer https://auth.example.com \
  --oauth-introspection-url https://auth.example.com/introspect \
  --oauth-client-id gateway-pc01 \
  --oauth-secret-file /private/gateway-client-secret.txt
```

Register eligible resources and customer grants at the authorization server before enabling the service with `mcp-gateway register system http://127.0.0.1:3002/mcp --oauth`. The provider must return active, exp, sub, iss and an aud equal to the exact public MCP resource (or a single-element array containing it) in introspection responses. The gateway publishes protected resource metadata and validates the provider's result. Provider selection, client registration, consent, resource provisioning and real cloud AI interoperability are integration work described in [Security](Security.md).

## Verify locally

```bash
python -m pip install . -r REQUIREMENTS_TEST.txt
python -m unittest tests.CoreFlowTest -v
python -m unittest discover -s tests -p "*Test.py" -v
```

The scenario suite runs the actual CLI and gateway processes, an isolated durable registry and live HTTP MCP fixture servers. The build workflow repeats the same suite against the packaged executable. Production rollout also requires real cloud AI, OAuth provider, tunnel and operating-system service installation acceptance tests.
