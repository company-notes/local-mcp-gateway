# Deployment and Operations

The standard deployment uses Cloudflare Remotely-managed Named Tunnels (persistent tunnels configured centrally by the service operator). Each customer device requires one Named Tunnel and one gateway. All registered services share this entry point. See [Project Purpose and Architecture](README.md).

## 1. Cloud and device responsibilities

```mermaid
flowchart LR
    subgraph Control["Service operator"]
        Provision["Device provisioning management"]
        API["Cloudflare API<br/>Tunnel / DNS / Ingress"]
        Auth["Shared OAuth authorization service"]
        Provision --> API
        Provision --> Auth
    end
    subgraph Device["Customer device"]
        CF["cloudflared system service"]
        GW["Persistent Gateway service"]
        CF -->|HTTP loopback| GW
    end
    Provision -->|Secure delivery of device configuration and Tunnel Token| CF
    Provision -->|Public hostname / issuer / device identity| GW
```

The service operator owns the Cloudflare account and domain and manages device tunnel creation, maintenance, and revocation through the Cloudflare dashboard, API, or an existing provisioning system. The gateway executable consumes the resulting public URL; it requires no Cloudflare management credentials. Each customer device receives only its own Tunnel Token and gateway configuration. The Cloudflare management API token, used to create and configure cloud resources, remains in the operator's secret store.

## 2. One-time preparation and provisioning

Use the bundled [Cloudflare Provisioning provider](CloudflareProvisioning.md) to create the device's persistent public hostname, Named Tunnel, DNS record and connector configuration. It discovers the account and zone from the configured domain and retains a durable device profile. The operator's Cloudflare API token remains outside the gateway runtime.

## 3. Standard new-device workflow

1. Install the gateway and provision the device in its management page using the bundled [Cloudflare Provisioning provider](CloudflareProvisioning.md), the operator's restricted API token and existing DNS zone. Retain its profile for stable URL recovery.
2. The provider installs the connector and returns the public HTTPS origin and data port; the management application configures and starts the gateway. Follow [Quick Start](QuickStart.md) for MCP registration.
3. Verify the connector is online, HTTPS resolves correctly, and an authorized MCP request succeeds while an unauthorized request is rejected.
4. Deliver the stable MCP URL and applicable authorization method. Subsequent service additions share the existing hostname and tunnel.

## 4. Long-term operation and device revocation

| Operation | Standard handling |
|---|---|
| Device restart or network change | cloudflared reconnects automatically; the gateway restores its registry |
| Local service port change | Update the registry and preserve the remote URL |
| Temporary offline period | Retain device records, DNS, tunnel, and service registrations |
| Token exposure or scheduled rotation | Follow the [official Tunnel Token documentation](https://developers.cloudflare.com/tunnel/reference/tunnel-tokens/) to rotate and redeploy the token and verify that old connections have been revoked |
| Device reinstallation | Authenticate the customer, recover the original device record and configuration, and reissue required credentials |
| Customer termination or device retirement | Disable remote access, revoke MCP grants and credentials, terminate old connectors, and delete unused DNS records and tunnels |

Back up, restore, and delete configurations and logs according to customer security policy. Registry backups exclude plaintext secrets.

## 5. Cost and capacity

The project's economic objective is to control the marginal cost and maintenance effort of existing services. Cloudflare Named Tunnel provides transport, stable URLs, HTTPS, and reconnection. Using it eliminates the need to operate a custom relay, WebSocket lane pool, backpressure (flow-control mechanisms), and continuously running Durable Objects (Cloudflare stateful compute components).

Each device consumes one tunnel; capacity depends on the number of provisioned devices, rather than the number of local MCP servers. Adding an MCP server consumes no additional Cloudflare tunnel capacity. The [official Tunnels for Platforms pricing documentation](https://developers.cloudflare.com/tunnel/features/tunnels-for-platforms/) is the authoritative source for capacity and pricing. It currently specifies 1,000 included tunnels per account, with additional capacity priced at USD 4.50 per tunnel per month. Existing tunnels, including those for offline devices, count toward capacity. Expand capacity or remove retired tunnels when approaching the limit.

Keeping provisioned devices connected for months does not incur the duration charges associated with operating custom Durable Objects. Other Cloudflare services, authorization infrastructure, logging, domain registration, and applicable terms still contribute to deployment cost. Verify capacity using official pricing and actual billing; free tunnel capacity does not imply unlimited traffic or free ancillary services.

Resource limits follow the [HTTP proxy contract](Gateway.md). Deployment settings account for ordinary MCP request volume and larger responses, such as screenshots and Base64-encoded data. Start with conservative, configurable device and service quotas and tune them using observations. Monitor request rate, concurrent streams, data transfer, error rate, latency, and device availability.

## 6. Replacing the transport layer

The gateway exposes a standard HTTP endpoint and uses the configured public URL as its authorization resource identity. A future switch to FastFileLink (FFL, an existing file-sharing project) Web Tunnel, a self-managed reverse proxy, or another mature transport can preserve the gateway's HTTP interface, public URL, and security contracts. See the FFL implementation in [nuwainfo/ffl / bases/tunnels/Web.py](https://github.com/nuwainfo/ffl/blob/main/bases/tunnels/Web.py). The standard deployment requires only cloudflared for tunneling. Validate routing, TLS, OAuth, and streaming compatibility before replacing the transport.
