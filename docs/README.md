# Local MCP Gateway: Project Purpose and Architecture

## 1. The problem this project solves

MCP (Model Context Protocol) gives AI applications a standard way to discover and invoke external tools and read resources. For example, an MCP server running on a computer can expose capabilities for controlling an Android device, querying an internal system, or operating local applications.

A local AI application can connect directly to services on the same computer. Cloud AI applications, such as ChatGPT and Claude, require an MCP endpoint (service URL) reachable over the Internet using HTTPS. Customer devices typically sit behind NAT (Network Address Translation) or a firewall. Publishing a local port requires handling network connectivity, stable URLs, and access security. Implementing these capabilities separately for every MCP server increases development and maintenance costs.

Local MCP Gateway centralizes these shared responsibilities in a persistent service on each customer device, allowing MCP developers to focus on tools and business logic.

The project is shared infrastructure for existing services and customer deployments. Its success is measured by reduced integration, delivery, and maintenance effort. Public customer acquisition, tunnel sales, and subscription billing are outside the project scope.

## 2. Overall architecture

```mermaid
flowchart TB
    AI["Cloud AI / MCP Client"]
    AS["Shared OAuth Authorization Server<br/>Identity, consent, tokens"]
    EDGE["Cloudflare Edge<br/>Stable HTTPS hostname"]
    subgraph Device["Customer device"]
        CF["cloudflared<br/>Persistent tunnel connector"]
        GW["Local MCP Gateway<br/>Authentication, authorization, rate limiting, HTTP routing"]
        REG[("Local Registry<br/>Persistent service registrations")]
        CLI["Local Web management :9001 / CLI<br/>OS-protected local storage"]
        M1["Android MCP :3001"]
        M2["Internal System MCP :3002"]
        M3["Other MCP :3003"]
        CF --> GW
        CLI --> REG
        REG --> GW
        GW --> M1
        GW --> M2
        GW --> M3
    end
    AI <-->|OAuth authorization| AS
    AI -->|HTTPS / Bearer| EDGE
    CF -->|Initiates encrypted connection| EDGE
    EDGE -->|Forwards through existing tunnel| CF
    GW -.->|Token validation / signing keys| AS
```

### Components and responsibilities

| Component | Definition and responsibility |
|---|---|
| MCP Client | An AI application or automation program that initiates MCP requests. |
| Local MCP Server | A business service running on the customer device, such as Android control or internal system access. |
| Gateway | A persistent local HTTP reverse proxy (a service that selects and calls a backend on behalf of an external client). It centralizes authentication, authorization, rate limiting, and forwarding. |
| Local Registry | Stores each service's stable name, local endpoint, access policy, and enabled status. |
| Cloudflare Named Tunnel | A reverse tunnel with a persistent identity. The device initiates an outbound connection to Cloudflare, which provides a stable HTTPS entry point. |
| cloudflared | Cloudflare's tunnel connector executable, running as a system service on the customer device. |
| OAuth | A standardized authorization flow through which a user grants an AI application access to a specific service. |
| Bearer Token | An access credential submitted in the HTTP Authorization header. OAuth access tokens are commonly transmitted this way. |

## 3. Standard user and developer experience

Each managed device receives a persistent Device ID, one Named Tunnel, and one HTTPS hostname. For example:

| Local service | Local endpoint | Stable remote endpoint |
|---|---|---|
| Android MCP | http://127.0.0.1:3001/mcp | https://mcp-pc01.example.com/android/mcp |
| Internal System MCP | http://127.0.0.1:3002/mcp | https://mcp-pc01.example.com/system/mcp |
| Browser MCP | http://127.0.0.1:3003/mcp | https://mcp-pc01.example.com/browser/mcp |

These hostnames, ports, and device names are illustrative. Production deployments follow the naming convention in [Deployment and Operations](Deployment.md).

After the gateway and cloudflared are installed, a developer starts a local HTTP MCP server, registers it through the local browser-based management interface or CLI (command-line interface), and receives a stable public URL. The URL is then configured in the cloud AI application. The user authorizes access to the corresponding service, and the gateway protects subsequent requests.

A service restart, local port change, or device IP change preserves the remote configuration as long as the existing service name and device hostname are retained. All MCP servers share one Named Tunnel while retaining independent URLs, permissions, and lifecycles.

## 4. Core design principles

- **Registration-based publishing:** Every published service is managed through the local registry. Existing third-party HTTP MCP servers can be registered through the management page; custom servers can invoke the local CLI.
- **Centralized authentication:** The gateway is the security boundary for public MCP endpoints. Business MCP servers implement their local protocol and business logic. Services with their own authentication can use separately configured upstream credentials.
- **Transport independence:** The gateway exposes an HTTP service. Cloudflare Named Tunnel is the standard deployment transport; its selection and maintenance remain independent of registry, routing, and security logic.
- **Low maintenance overhead:** Use mature tunnel and OAuth components, with minimal custom code for registration, routing, authorization, and operations.
- **Transparent proxying:** Preserve each MCP server's protocol and tool inventory. Operate primarily at the HTTP layer so that MCP servers remain independent.
- **Secure defaults:** Remote business requests require authorization by default. The local management interface runs on a separate loopback port from the public HTTP entry point. See [Authentication and Security](Security.md) for the complete security contract.

## 5. Documentation map

| Document | Authoritative subject |
|---|---|
| This page | Project purpose, terminology, and overall architecture |
| [Quick Start](QuickStart.md) | Installation and actual CLI usage |
| [Service Registration and HTTP Proxying](Gateway.md) | Registry, CLI, URL contract, HTTP/SSE compatibility |
| [Authentication and Security](Security.md) | OAuth, bearer tokens, service authorization, trust boundaries |
| [Tunnel Providers](TunnelProviders.md) | Provider manifest, process contract and lifecycle |
| [Cloudflare Provisioning](CloudflareProvisioning.md) | Optional deployment helper, stable device identity and connector setup |
| [Deployment and Operations](Deployment.md) | Cloudflare, device lifecycle, cost, and operations |
| [Implementation and Acceptance](Implementation.md) | Development tasks, tests, and release criteria |

Documentation records durable design contracts and standard operating procedures. Define terminology on first use and introduce the architecture before its details. Maintain each subject in a single authoritative document and link to it elsewhere. Update the corresponding documentation when the design changes; implementation history belongs in pull requests and Git history.

## 6. References

- [Model Context Protocol specification](https://modelcontextprotocol.io/specification/)
- [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/)
