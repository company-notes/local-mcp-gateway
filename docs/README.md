# Project Purpose and Architecture

## 1. Purpose

Local MCP Gateway makes local software available to authorized cloud AI applications. MCP (Model Context Protocol) is a standard for discovering tools and resources and invoking them from an AI application. A local MCP server exposes business capabilities, such as controlling an Android device or operating a desktop application.

A cloud MCP client needs a reachable HTTPS endpoint. Customer computers commonly sit behind a firewall or a router performing network address translation (NAT). A reverse tunnel establishes an outbound connection from the computer to a public network endpoint, allowing inbound application requests to reach the computer.

The gateway supplies this shared connectivity and authorization infrastructure for multiple local MCP servers. Developers concentrate on their tools and business logic. The project supports existing services and customer deployments with low integration and maintenance costs.

## 2. Overall architecture

A tunnel provider is a local deployment plugin that establishes a public HTTPS origin (scheme and hostname) for the gateway. Cloudflare Named Tunnel, a persistent tunnel with a stable identity, is the standard provider. Its connector executable, cloudflared, maintains the outbound connection.

```mermaid
flowchart TB
    AI["Cloud AI / MCP client"]
    Auth["External OAuth authorization server"]
    Edge["Cloudflare Edge: stable HTTPS origin"]
    subgraph Device["Customer computer"]
        Connector["cloudflared: outbound tunnel"]
        Gateway["Gateway: data plane, port 9000"]
        Registry[("SQLite service registry")]
        Manage["Local Web management: port 9001 / CLI"]
        Provider["Tunnel provider: provisioning and connector lifecycle"]
        A["Android MCP"]
        B["Desktop MCP"]
        C["Local stdio process"]
        Connector --> Gateway
        Gateway --> A
        Gateway --> B
        Gateway -->|stdin and stdout| C
        Gateway --> Registry
        Manage --> Registry
        Manage --> Provider --> Connector
    end
    AI -->|HTTPS requests| Edge
    Edge <-->|Encrypted tunnel| Connector
    AI <-->|Optional OAuth consent and access token| Auth
    Gateway -.->|Optional token introspection| Auth
```

| Component | Responsibility |
|---|---|
| MCP client | AI application or automation that discovers and calls MCP tools. |
| Local MCP server | Owns the business tools, resources, application state, and side effects. |
| Gateway data plane | Accepts authorized remote requests, enforces resource limits, and forwards HTTP requests or manages a local stdio process for each session. |
| Registry | Persistent SQLite database of service identities, local endpoints, and access settings. |
| Management control plane | Browser interface and CLI (command-line interface) for local configuration and registration. |
| Tunnel provider | Provisions the public HTTPS origin and manages its connector independently of the gateway. |
| Authorization server | External OAuth service that manages identities, consent, and resource-specific grants for clients that use interactive authorization. |

## 3. Standard workflow

```mermaid
flowchart LR
    A["Install and provision device"] --> B["Start local MCP"]
    B --> C["Register endpoint"]
    C --> D["Issue service credential"]
    D --> E["Connect cloud AI"]
    E --> F["Invoke local tools"]
```

Each device has one persistent public hostname. A URL slug is the stable path identifier assigned to a service; its human-readable display name can change independently.

| Service | Local endpoint | Example public endpoint |
|---|---|---|
| Android | http://127.0.0.1:3001/mcp | https://mcp-pc01.example.com/android/mcp |
| Desktop | http://127.0.0.1:8765/mcp/ | https://mcp-pc01.example.com/desktop/mcp |
| Internal system | http://127.0.0.1:3003/mcp | https://mcp-pc01.example.com/system/mcp |

The operator provisions the device once. Developers register local servers through the management page or CLI and configure the resulting endpoint in the AI client. A service retains its URL when its name or local port changes. The [registry contract](Gateway.md) defines identity and lifecycle.

## 4. Design principles

- **Registration-based publishing:** custom and third-party HTTP and stdio MCP servers share the same management contract.
- **Transport independence:** the gateway consumes a public origin and local data port. Providers own deployment and transport-specific logic.
- **Central authorization:** the gateway validates service access, while each MCP server controls its business operations.
- **Transparent HTTP forwarding:** independent MCP servers retain their own tools, sessions, resources, and protocol semantics.
- **Secure local management:** the public data plane and the authenticated local control plane are separate.

## 5. Documentation map

Read this page first, then follow the document for your task.

| Document | Authoritative subject |
|---|---|
| [Quick Start](QuickStart.md) | Installation, local management, registration, and AI client setup |
| [Gateway](Gateway.md) | Service identity, HTTP routing, resource limits, and response contract |
| [Security](Security.md) | Credentials, OAuth contract, trust boundaries, and revocation |
| [Tunnel Providers](TunnelProviders.md) | Provider manifest, process protocol, and lifecycle |
| [Cloudflare Provisioning](CloudflareProvisioning.md) | Account preparation, standard provisioning, and device recovery |
| [Deployment](Deployment.md) | Operating responsibilities, native background services, maintenance, and capacity |
| [Development and Acceptance](Implementation.md) | Code organization, build and test commands, acceptance gates |

Documentation records the standard design and operational contracts. Define project-specific terminology before using it, introduce the overall architecture before implementation details, and keep each rule in its owning document. Use cross-references for shared material and diagrams for flows. Pull requests and commits record development history.

References: [MCP specification](https://modelcontextprotocol.io/specification/) and [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/).
