# Cloudflare Provisioning

The bundled Cloudflare provider creates a persistent public HTTPS origin and connects it to the local gateway. A Cloudflare zone is a domain whose DNS records Cloudflare manages. A Named Tunnel has a durable tunnel ID; its ingress configuration maps the public hostname to the gateway data port.

```mermaid
flowchart LR
    A["Operator: zone + restricted API token"] --> P["Cloudflare provider"]
    D[("Private device profile")] <--> P
    P --> API["Cloudflare API: tunnel + ingress + DNS"]
    P --> C["cloudflared: private connector token"]
    API --> E["Public HTTPS hostname"]
    E <-->|Tunnel| C --> G["Gateway data port"]
    P -->|Canonical origin and port| G
```

## 1. Prepare the account and zone

Add a domain to Cloudflare and complete its nameserver setup so that the zone is active. Create a [restricted API token](https://dash.cloudflare.com/profile/api-tokens) using the following resource scopes.

| Resource scope | Permission |
|---|---|
| Account: account owning the zone | Cloudflare One Connector: cloudflared — Write/Edit |
| Zone: selected DNS zone | DNS — Edit |
| Zone: selected DNS zone | Zone — Read |

The tunnel API also accepts Cloudflare One Connectors Write or Cloudflare Tunnel Write. Select one supported tunnel-write permission scoped to the correct account, and apply DNS and zone permissions to the selected zone. A 403 at the account's `cfd_tunnel` API usually warrants checking both the tunnel permission and its account scope. See the [official create-tunnel API guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel-api/) and [accepted permissions](https://developers.cloudflare.com/api/tunnels/methods/create/).

Install the gateway using [Quick Start](QuickStart.md#1-install-and-open-management). Packaged distributions include the provider and cloudflared; source development uses cloudflared on PATH.

## 2. Provision the device in management

1. Open **Public tunnel**, choose **Cloudflare**, and enter the active domain and restricted API token. The optional device name determines a readable hostname; leaving it empty allocates a persistent random device ID.
2. Keep the gateway data port at its selected value. Select **Create tunnel & configure gateway**, with automatic gateway startup enabled.
3. The provider discovers the account and zone, creates or reconciles the Named Tunnel, configures ingress and a proxied DNS CNAME, and installs the local connector. The gateway saves the returned canonical origin and data port.
4. Confirm external HTTPS connectivity using [Deployment verification](Deployment.md#3-delivery-verification), then [register the MCP services](QuickStart.md#3-register-a-local-mcp).

A completed provisioning operation confirms resource configuration. DNS propagation, TLS certificate availability, connector connectivity, and authorized tool calls are verified separately.

The API token is supplied in the password field or through the management process's `CLOUDFLARE_API_TOKEN` environment variable. The provider receives it through its private process channel and omits it from persisted input defaults, gateway settings, and connector arguments. The device-specific connector token remains in a private file. The connector uses a separate native background registration and reconnects automatically. See [Deployment](Deployment.md#2-native-runtime-and-storage) for process and log locations.

## 3. Stable device identity and recovery

The provider retains a Device.json profile containing its zone, device ID, and tunnel ID. The hostname follows `mcp-<device-id>.<zone>`. Repeat provisioning with the same profile, zone, and port to reconcile existing resources. Conflicting DNS, unrelated ingress configuration, or a changed tunnel ID requires operator review.

Keep each profile associated with exactly one device. Restoring a profile after reinstall preserves its identity. Simultaneously operating multiple devices with the same tunnel token can route requests to either connector. The operator must retire the old device before transferring its identity.

Changing a gateway's public origin or its configured data port requires a planned migration, including dependent MCP client URLs and OAuth resource grants.

## 4. Central operator provisioning

For centrally managed customer devices, the operator can provision the tunnel separately using the [independent provisioning artifact](https://github.com/company-notes/local-mcp-gateway/actions/workflows/CloudflareProvisioning.yml) or the source helper. Supply the API token securely through the operator process environment.

```bash
python scripts/ProvisionCloudflareTunnel.py --zone example.com \
  --device-id pc01 --profile /private/pc01/Device.json \
  --port 9000 --token-file /private/pc01/Connector.token
```

The helper returns nonsecret JSON containing `public_url`, `device_id`, `tunnel_id`, `gateway_port`, and the profile path. Transfer only the device-specific connector credential and the matching gateway configuration to the customer computer. Use the manual origin setup described in [Quick Start](QuickStart.md#2-configure-the-public-connection).

Run cloudflared using its [official service instructions](https://developers.cloudflare.com/tunnel/get-started/) on the customer device. To check connectivity in a terminal:

```bash
cloudflared tunnel run --token-file /private/Connector.token
```

The helper's `--install-service` option invokes the official cloudflared service installer on the current machine. Use it for a device without an existing cloudflared service and with appropriate OS permissions. Keep the connector token file private (mode 600 inside a mode 700 directory on Unix-like systems, restricted NTFS permissions on Windows). The official installer accepts a token argument that can be visible to privileged local process inspection.

Recover the original identity using its saved profile. When restoring a lost profile, use the original `--device-id`, zone and port with `--recover` after verifying device ownership.

## 5. Maintenance

Review the [provider log and operational procedures](Deployment.md#2-native-runtime-and-storage), [retirement and rotation process](Deployment.md#4-operation-and-retirement), and [live acceptance procedure](Implementation.md#4-deployment-acceptance). Keep the Cloudflare API token restricted to the operator and the connector token scoped to its device.
