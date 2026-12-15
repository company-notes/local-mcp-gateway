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

## 2. One-time preparation

- Select a DNS zone (a managed domain namespace) controlled by the service operator and configured in Cloudflare, along with a shared OAuth authorization service.
- Create a Cloudflare API token with the required tunnel and DNS management permissions, restricted to the appropriate account and zone.
- Configure the gateway's internal port; the standard setting is 9000, bound exclusively to 127.0.0.1. The provisioning manager stores each device's stable device ID, public hostname, Tunnel UUID, customer association, and deployment status.
- Use a single-level subdomain within the zone for the public hostname, such as `mcp-<device-id>.example.com`. With a full DNS setup, Cloudflare Universal SSL generally covers the root domain and first-level subdomains. Provision appropriate certificates for deeper subdomains before enabling them. Verify DNS and HTTPS before production use.

## 3. Standard new-device provisioning workflow

1. Create the customer and device record in the operator's management system. Generate a persistent device ID that contains no personal information. Look up or create a dedicated remotely-managed tunnel using a deterministic name derived from the device ID.
2. Configure the tunnel's public hostname and its ingress (incoming routing configuration) to `http://127.0.0.1:9000`, ending the ingress configuration with a catch-all HTTP 404 rule. Create the corresponding proxied DNS CNAME pointing to the tunnel's `<tunnel-uuid>.cfargotunnel.com` address. Follow the [official API provisioning guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel-api/) for the API formats.
3. Install and configure the gateway according to [Quick Start](QuickStart.md) and [Authentication and Security](Security.md). Install its user-level background service through the documented CLI. The operator retains the device identity in its provisioning record; the gateway uses the configured public origin as its resource namespace.
4. Obtain the device-specific Tunnel Token from Cloudflare and deliver it securely to the device. Install cloudflared for the target platform and use the official service installation command with the appropriate administrator privileges:

   ```bash
   cloudflared service install <TUNNEL_TOKEN>
   ```

   Treat the token as a secret. Keep it out of public configuration, installer output, and Git. Installation tooling must protect service credential storage and keep the real token out of command history and logs. Each device stores its own token. Follow the [official Cloudflare installation documentation](https://developers.cloudflare.com/tunnel/get-started/) for Windows, Linux, and macOS service or launch agent configuration. Repeated installation updates the existing service state.

5. Confirm that the local gateway is reachable, the tunnel is connected, and the public HTTPS entry point works. Register the first test MCP server using the [service registration workflow](Gateway.md). Verify that unauthenticated requests are protected and that an authorized client can initialize MCP and invoke a tool.
6. Deliver the stable MCP URL and applicable authorization method. Subsequent service additions use the local registration workflow and necessary authorization synchronization while sharing the existing hostname and tunnel.

Provisioning steps are idempotent. For transient network or API failures, use bounded exponential backoff with jitter (randomized delay). Reconcile existing resources before retrying to avoid consuming duplicate tunnel capacity.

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
