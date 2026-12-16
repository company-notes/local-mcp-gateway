# Authentication, Authorization, and Trust Boundaries

This document defines the trust contract between the gateway, authorization server, and local services in the [overall architecture](README.md). Published MCP servers may control customer devices, so they require security controls appropriate for internal APIs.

## 1. Three independent identities

| Identity | Responsibility and credentials |
|---|---|
| Tunnel Connector | Establishes a Cloudflare connection using a device-specific Tunnel Token. This token is exclusively for connecting to Cloudflare. |
| Remote MCP Client | Uses an OAuth access token or an administrator-issued service-specific bearer token to call authorized MCP services. |
| Local Administrator | Manages registry entries, access policies, and credentials through the management interface or CLI and OS-protected local data directory. |

Each identity has its own permissions and revocation mechanism. A Tunnel Token cannot substitute for an MCP access token. Knowing a public URL does not grant permission to operate a service.

## 2. Shared OAuth and bearer authentication model

The OAuth Authorization Server handles user sign-in, consent, and token issuance. The gateway acts as a Resource Server (a server protecting access to a resource), validating access tokens and enforcing service-level access policies.

The standard architecture uses a shared cloud authorization service for identity verification and token issuance. Select a mature OAuth/OIDC implementation or an existing identity service and configure all gateways to use it. OIDC (OpenID Connect) is an identity layer built on OAuth. The gateway validates API access tokens; ID tokens are intended for identity information, not API access. The specific identity provider is selected during implementation and must pass the protocol and isolation acceptance criteria in this document.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant G as Gateway / Resource Server
    participant A as Shared Authorization Server
    participant U as User
    C->>G: Request service endpoint
    G-->>C: 401 + WWW-Authenticate
    C->>G: Read Protected Resource Metadata
    G-->>C: Canonical resource + authorization server
    C->>A: Discover authorization settings and register client
    C->>A: Authorization Code + PKCE / resource
    A->>U: Sign in and approve service access
    U-->>A: Grant consent
    A-->>C: Authorization Code
    C->>A: Exchange code + verifier
    A-->>C: Access Token / applicable Refresh Token
    C->>G: Authorization: Bearer ACCESS_TOKEN
    G->>G: Validate token and service permissions
    G-->>C: Proxy MCP response
```

PKCE (Proof Key for Code Exchange) protects the authorization code exchange using a one-time verifier. Protected Resource Metadata is a public JSON document that tells MCP clients which authorization server protects the resource.

### OAuth implementation contract

- Follow the MCP Authorization specification and OAuth 2.1. Support the client registration mechanisms required by the target AI clients: pre-registration, Client ID Metadata Documents, or Dynamic Client Registration, as established by compatibility testing.
- An unauthenticated request returns HTTP 401 with a `WWW-Authenticate: Bearer resource_metadata="..."` challenge pointing to the service's RFC 9728 Protected Resource Metadata. For `https://mcp-pc01.example.com/android/mcp`, the path-specific metadata URL is `https://mcp-pc01.example.com/.well-known/oauth-protected-resource/android/mcp`. Public metadata contains only the information required for protocol discovery.
- Metadata uses the configured canonical resource URL (the unique standard public URL) and lists trusted authorization servers. The authorization service provides RFC 8414 or OIDC discovery metadata.
- Authorization Code Flow uses PKCE S256, strict redirect URI validation, state, and the resource parameter required by the MCP specification. Access tokens are bound to their designated resource.
- The gateway verifies token signatures or performs introspection (querying the authorization server for token status), according to the issuer's contract. Validate issuer, audience/resource, expiry, scope, user, device, and service ID permissions. Key rotation, revocation, and cache lifetimes follow the identity service policy.
- The authorization service receives eligible public resources and customer permissions through the operator's authenticated management workflow. Local ports remain in the local registry. Provision the public resource and its grants at the authorization server before registering it with OAuth enabled. Revocation and deletion must affect existing grants.
- AI clients requiring interactive sign-in use OAuth. Programmatic clients may use administrator-issued, high-entropy, service-specific bearer tokens with expiry, rotation, and revocation. Store static tokens only as secure hashes and display the secret once at issuance. The gateway maintains one active static credential per service; issuing a new credential rotates the previous one.

OAuth and static bearer tokens resolve to the same authorization information (principal, device, service_id, scope, expiry). All business requests use a common authorization check. The default authorization unit is an individual MCP service. Services that require tool-level permissions or local approval implement these controls in the business MCP server, ensuring that side-effecting operations receive appropriate oversight.

## 3. Local trust boundary

```mermaid
flowchart LR
    Internet["Remote Client"] -->|HTTPS + Access Token| Gateway
    subgraph Local["Managed customer device"]
        Gateway["Gateway public data entry point<br/>Bound to loopback"]
        Admin["Local Administrator"]
        IPC["Web management :9001 / CLI<br/>OS-protected local storage"]
        R[("Registry")]
        MCP["Local MCP<br/>Loopback / privilege isolation"]
        Admin --> IPC --> R
        R --> Gateway
        Gateway -->|Authorized request| MCP
    end
```

- Bind the gateway and local MCP servers to loopback (127.0.0.1 or ::1) by default. Cloudflare ingress points exclusively to the gateway. Registry management uses local OS permissions and remains separate from the public HTTP router. The browser administration process binds exclusively to 127.0.0.1 on a separate port, validates Host and Origin, rejects cross-site requests, and requires a separate high-entropy management key for every API operation. The key is stored in the private data directory; the launcher verifies the existing management process using an HMAC challenge before opening the browser. The key is transferred through a URL fragment and kept in browser session storage. Responses disable caching and framing; scripts and styles are served locally. Expose only the gateway data port through the tunnel.
- Loopback isolates external networks but cannot protect against untrusted local processes. Highly privileged MCP servers require OS account or process isolation, dedicated local upstream credentials, or permission-protected transport, with appropriate operation confirmation in the business layer. Run the gateway and MCP servers with least privilege.
- The registry accepts explicitly registered local HTTP endpoints. Parse and validate scheme, host, port, and path; use a loopback allowlist to prevent arbitrary forwarding, SSRF (Server-Side Request Forgery), DNS rebinding (crossing the local security boundary through DNS changes), path traversal, and cross-service routing.
- Validate Host and Origin against the configured public hostname. Reject untrusted origins when the Origin header is present. Reconstruct upstream Host according to the registered local service configuration. Maintain effective Origin validation at both the gateway and upstream service.
- The gateway consumes external access tokens. Services requiring upstream authentication use separately configured credentials. This prevents token passthrough, where a token issued for the gateway is forwarded to a different resource.
- Strip spoofable proxy identity headers supplied by clients and establish the required headers within the trusted proxy boundary. Reject HTTP paths outside the registry and system allowlist by default.
- Service names, URLs, session IDs, and local ports are routing or identification information, not authentication credentials.

## 4. Auditing and revocation

Record timestamps, device and service IDs, caller identity, request outcome, latency, transferred data, and request ID. Exclude Authorization headers, cookies, full tool payloads, screenshots, and secrets from default logs. Retention follows the customer's service policy.

Disabling a service and revoking a token block subsequent requests. An already authorized request may have executed its tool or may still be streaming until its bounded request deadline. For emergency isolation, stop the gateway and revoke the device tunnel; local business services remain responsible for the effects of operations that have already run. All deployments provide operational revocation and disablement procedures, as defined in [Deployment and Operations](Deployment.md).

## 5. Specification references

- [MCP Authorization (2025-11-25 baseline)](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP Security Best Practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- [RFC 9728: OAuth Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728)
- [RFC 8707: Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707)
