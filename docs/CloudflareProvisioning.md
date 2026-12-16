# Cloudflare Provisioning

The optional provisioning helper creates a stable public HTTPS origin for one device and connects it to the gateway's data port. It is an independent deployment utility; the gateway runtime accepts the resulting HTTPS origin and remains tunnel-agnostic.

```mermaid
flowchart LR
    A["Operator: API token + zone"] --> H["ProvisionCloudflareTunnel"]
    P[("Persistent device profile")] <--> H
    H --> C["Cloudflare API: Named Tunnel + ingress + DNS"]
    H --> T["cloudflared connector service"]
    H --> U["Stable HTTPS origin"]
    U --> G["Gateway setup"]
    C --> T
    T --> G
```

## 1. One-time preparation

1. Register a domain and add it to Cloudflare as an active DNS zone. Complete nameserver setup. A zone such as example.com supplies all device subdomains; each device needs only one hostname.
2. [Create a restricted Cloudflare API token](https://dash.cloudflare.com/profile/api-tokens) with the following permissions. Scope account permissions to the intended account and zone permissions to the intended zone.

| Scope | Permission |
|---|---|
| Account | Cloudflare Tunnel: Edit |
| Zone | DNS: Edit |
| Zone | Zone: Read (automatic account and zone discovery) |

3. Install Local MCP Gateway using [Quick Start](QuickStart.md). Its packaged distribution includes the Cloudflare provider and cloudflared. Source development uses cloudflared on PATH.

## 2. Provision from the management interface

Open **Public tunnel** in the local management interface, choose Cloudflare, enter the zone and API token, optionally set a device name, then select **Create tunnel & configure gateway**. The provider persists the device identity, creates or reconciles the named tunnel, ingress and DNS, and installs a per-user background connector. The gateway saves the returned public origin and port. The checked default starts the gateway service as well. Once the public hostname is reachable, register MCP servers as described in [Quick Start](QuickStart.md).

The provider accepts an API token from the password field or the management process's CLOUDFLARE_API_TOKEN environment variable. It receives the credential through the local process JSON channel; the management API token is never stored in the gateway configuration, profile, browser session storage or connector task. The connector token stays in a private file. The provider and gateway run under the current user; the Windows connector uses a dedicated per-user scheduled logon task, Linux uses systemd user services, and macOS uses LaunchAgents. The connector starts at user login, and cloudflared reconnects automatically. On Windows a windowless launcher starts cloudflared without an attached console and owns its process through a Windows Job Object, so removing the scheduled task also stops the connector. Connector output is captured through the shared rotating logger (2 MB per file, three backups). On Linux and macOS cloudflared writes its native log file. The provider's log path is displayed in management and defaults to providers/cloudflare/Connector.log beneath the gateway's private data directory. Inspect it for connection or routing errors. Uninstall removes the locally managed connector; cloud resources and recovery data remain. Installer upgrades restore existing local connectors from their private connector credentials without requiring the API token.

Retry provisioning with the same profile to preserve the URL. The interface retains non-secret input defaults; changing the canonical public URL of an existing gateway requires a separately planned migration. The UI reports completed configuration, not successful external connectivity; verify DNS, HTTPS and an authorized MCP call.

## 3. Provision from an operator terminal

For independent operator deployments, obtain the helper from [Cloudflare provisioning builds](https://github.com/company-notes/local-mcp-gateway/actions/workflows/CloudflareProvisioning.yml) or use the Python 3.11+ script. Install cloudflared on PATH before using the CLI's official system-service option. In PowerShell, set the operator's environment variables using an appropriate secret-management mechanism, then run the companion executable:

```powershell
$env:CLOUDFLARE_ZONE = "example.com"
# Set CLOUDFLARE_API_TOKEN securely in the current process environment.
.\provision-cloudflare-tunnel.exe --install-service
```

The source equivalent is:

```powershell
python scripts/ProvisionCloudflareTunnel.py --install-service
```

On Linux or macOS the standalone executable is named provision-cloudflare-tunnel. Run the helper as the intended profile owner; OS service installation requires the platform's appropriate privileges. Alternatively, provision without --install-service and install the connector separately as described below.

The first run generates a random persistent device ID and stores a Device.json profile in the user's LocalMCPGatewayProvisioning data directory (%LOCALAPPDATA% on Windows, ~/.local/share on Unix-like systems). The script discovers the zone and account, creates or reconciles a remotely managed Named Tunnel, configures ingress to the gateway data port (default 9000), and creates a proxied CNAME for a single-level subdomain. The result is JSON containing the public URL, device ID, tunnel ID, local port, and profile location.

```json
{
  "public_url": "https://mcp-a4f3e2900e86b420718e274c.example.com",
  "device_id": "a4f3e2900e86b420718e274c",
  "tunnel_id": "a unique tunnel UUID",
  "gateway_port": 9000,
  "profile": "path/to/Device.json",
  "connector_service_installed_by_this_run": true
}
```

Copy public_url into the gateway's browser setup and use the same local port. Follow [Quick Start](QuickStart.md) to install the gateway service and register MCP servers. Verify HTTPS and an authorized MCP request before delivery.

The helper creates DNS and tunnel configuration; certificate issuance, DNS propagation, connector connectivity, and application authorization are verified independently.

## 4. Stable identity and recovery

Run the helper again without --install-service to reconcile the same cloud resources. The saved profile retains its zone and device ID; the operator supplies the API token again. Use --port to match a non-default gateway data port and repeat the same port on subsequent runs.

An operator can specify --device-id pc01 to obtain https://mcp-pc01.example.com, and --profile PATH to keep a separate provisioning profile for each device. Protect and back up these profiles. Restore the original profile after a reinstall, or explicitly recover the original device using --device-id pc01 --recover with the original zone and port. Recovery requires control of the original device identity; assigning its tunnel to a second live device would cause requests to reach either connector.

The helper reuses matching resources, rejects conflicting DNS and existing ingress configurations, and preserves the saved tunnel ID. A partial deployment can be resumed by rerunning the same command. Changes to existing ingress or DNS targets require an explicit operator review. Keep each profile's invocation serialized.

## 5. Customer deployment from an operator machine

The Cloudflare API token belongs to the service operator. Provision a customer device using a distinct --device-id and --profile, and export its connector credential using --token-file PATH in a private directory. Transfer the file securely to the corresponding device. Only the device-specific connector token is required to run cloudflared; the customer does not need the management API token or a Cloudflare account.

For a foreground connectivity check with a current cloudflared version:

```bash
cloudflared tunnel run --token-file /private/connector.token
```

For persistent service deployment, use Cloudflare's [official service installation instructions](https://developers.cloudflare.com/tunnel/get-started/) for the target OS. The helper's --install-service option invokes the official installer on the current machine; use it once on a machine without an existing cloudflared service. Existing services are left under the operator's control. A failed connector installation leaves the cloud resources available for reconciliation.

Connector credentials are written only when explicitly requested, to a private file, and are excluded from JSON output and profile files. On Windows use a directory restricted by NTFS access controls; on Unix-like systems the directory must have mode 700 and the file mode 600. The official service installer accepts a token argument, which may be visible to local privileged process inspection or OS service configuration. Keep the management API token out of command arguments, gateway configuration, logs and Git. Remove it from the operator process environment after deployment.

## 6. Verification and maintenance

Run the independent scenario suite with:

```bash
python -m unittest tests.provisioning.CloudflareProvisioningTest -v
```

It exercises the real CLI over HTTP against an isolated Cloudflare API fixture, including repeated provisioning, distinct devices, recovery, DNS collisions, ingress protection and partial deployment recovery. Live Cloudflare provisioning and native cloudflared service installation require a real test zone and operator credentials. The workflow builds a separate executable for each supported platform; the gateway build has no Cloudflare API dependency.

See [Deployment and Operations](Deployment.md) for long-term capacity, rotation and retirement. See [Cloudflare's API guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel-api/) for API semantics and [run parameters](https://developers.cloudflare.com/tunnel/reference/run-parameters/) for connector options.
