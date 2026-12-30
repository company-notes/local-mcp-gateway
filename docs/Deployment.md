# Deployment and Operations

Deploy Local MCP Gateway once per device. A service operator owns the public domain and tunnel account, while the device administrator maintains local MCP registration and credentials.

## 1. Responsibility and provisioning

```mermaid
flowchart LR
    Operator["Service operator"] -->|Scoped API credential| Provider["Cloudflare provisioning"]
    Provider -->|Public origin + connector token| Device["Customer device"]
    Admin["Local administrator"] -->|Register and authorize| Device
    Client["Cloud AI"] -->|HTTPS + service credential| Device
```

Follow [Quick Start](QuickStart.md) for installation and [Cloudflare Provisioning](CloudflareProvisioning.md) for the standard tunnel workflow. For OAuth-enabled deployments, configure the external authorization server according to [Security](Security.md#3-external-oauth-integration). Treat the public origin and registry as the device's durable identity.

## 2. Native runtime and storage

The gateway data plane and the tunnel connector have independent background registrations. The local browser management process controls configuration and gateway startup.

| Platform | Background service mechanism |
|---|---|
| Windows | Per-user scheduled logon task; windowless gateway and connector executables. The installer adds management launch shortcuts. |
| Linux | systemd user service; enable user lingering for operation outside a login session. |
| macOS | LaunchAgent in the user's GUI session. |

The connector keeps the tunnel connected and the gateway forwards authorized requests. On Windows, the connector launcher owns cloudflared using a Job Object (an OS mechanism for managing child processes), so stopping its task also stops the connector. The Windows installer stops and resumes bundled connectors during an upgrade, waits until no process runs from the installation directory before replacing the runtime, and aborts rather than leave files of two versions mixed. A background service that was installed before the upgrade is installed again from the new runtime and started; durable provider identity and private registry data are preserved.

Default private data directory:

| Platform | Directory |
|---|---|
| Windows | `%LOCALAPPDATA%/LocalMCPGateway` |
| Linux / macOS | `~/.local/share/local-mcp-gateway` |

| Path within the data directory | Purpose |
|---|---|
| `config.json` | Canonical public origin, data port, gateway limits and optional OAuth configuration |
| `stdio/<profile>.json` | Optional operator-managed profile for CLI registration |
| `registry.sqlite3` | Durable service records, managed stdio launch settings, credential hashes and expirations |
| `gateway.log` | Gateway operational log |
| `management.log` | Local control-plane log |
| `providers/cloudflare/Device.json` | Persistent Cloudflare device identity |
| `providers/cloudflare/Connector.token` | Private device connector credential |
| `providers/cloudflare/Connector.log` | Connector diagnostics; path shown in management |

Gateway and management logs use rotation (2,000,000 bytes per file, three backups); the Windows connector uses the same logging mechanism. Linux/macOS connector logging uses cloudflared's native log file. Follow [Security](Security.md) for credential and log handling.

## 3. Delivery verification

Before handing over a device:

1. Verify that the intended native background services start and release their listening ports when stopped.
2. Confirm that the expected public hostname resolves, HTTPS validates, and the connector is connected. Use the canonical public MCP URL from the registry.
3. Verify a harmless authorized MCP tool call, and verify rejection of an unauthorized request.
4. Configure the real cloud AI client, discover its MCP tools, and invoke the intended harmless capability. Record the client and protocol version.
5. Verify restart recovery, access revocation, and the business service's local operation-safety controls.

The [acceptance procedures](Implementation.md#4-deployment-acceptance) define how to test these requirements.

## 4. Operation and retirement

| Situation | Standard action |
|---|---|
| Device restart or network change | Connector reconnects and the gateway restores its registry; verify the same public URL. |
| Local MCP port or display name changes | Edit the existing registration and keep its stable identity. |
| Temporary offline period | Retain the profile, registry, DNS and tunnel. |
| Static MCP token rotation | Issue a replacement and update authorized clients. |
| Connector credential rotation | Follow [Cloudflare Tunnel token rotation](https://developers.cloudflare.com/tunnel/reference/tunnel-tokens/), redeploy the connector credential and verify old connections are revoked. |
| Device upgrade or reinstallation | Recover the original private data and device profile; securely restore or reissue required credentials. |
| Emergency isolation | Stop the gateway and revoke the device tunnel; use local business-service recovery controls for completed operations. |
| Device retirement | Disable access, revoke static and OAuth grants, stop connectors, and remove that device's DNS and tunnel resources through the operator account. |

Back up the private registry, configuration, and identity profiles under customer security policy. Keep plaintext credential material in a separately protected secret store. Retain only the operational data required by the deployment.

## 5. Capacity and cost

One tunnel per device allows all of its registered MCPs to share the same public origin. Plan capacity according to provisioned devices, including offline devices with retained tunnel resources. Refer to Cloudflare's [Tunnels for Platforms](https://developers.cloudflare.com/tunnel/features/tunnels-for-platforms/) for current account limits and pricing, and review actual billing and ancillary service costs.

Monitor request rate, concurrency, stream duration, error rate, latency, and device availability. The [gateway resource policy](Gateway.md#4-resource-limits) defines local limits independently of tunnel capacity. Validate response sizes, including screenshots and other encoded data, for customer workloads.

For another transport, implement the [Tunnel Provider contract](TunnelProviders.md) and validate its HTTPS identity, routing, and streaming compatibility.
