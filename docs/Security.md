# Authentication, Authorization, and Trust Boundaries

Local MCP servers can operate sensitive applications or control devices. The gateway validates each public request before forwarding it. The local administrator manages the service registry and grants, while the business server owns tool-level permissions and operation safety.

## 1. Credential ownership

```mermaid
flowchart LR
    Admin["Local administrator"] -->|Management key| UI["Local control plane"]
    Client["Remote MCP client"] -->|Remote access token| G["Gateway"]
    G -->|Separate upstream credential| M["Local MCP"]
    Operator["Service operator"] -->|Restricted API token| CF["Cloudflare API"]
    Connector["cloudflared"] -->|Device tunnel token| Edge["Cloudflare Edge"]
```

| Credential | Owner and purpose |
|---|---|
| Cloudflare API token | Operator creates and reconciles tunnel and DNS resources; handled by the provider. |
| Device tunnel token | Connector authenticates its outbound tunnel connection. |
| Remote MCP access token | AI client proves authorization to a specific MCP resource. |
| Management key | Local browser authenticates management API calls. |
| Upstream bearer credential | Gateway authenticates to a local MCP server that requires its own token. |

Credentials belong to separate trust boundaries. The gateway consumes the remote Authorization header and constructs the upstream credential from the configured local file. A [published API path](Gateway.md#6-published-api-paths) is the exception: the gateway forwards it without authorization and without the upstream credential, so the service owns the access control of each path it asks to publish. Public URLs and service identifiers are routing information, not credentials. Keep management and upstream secrets on the device, and operator credentials in an appropriate secret store. See [Cloudflare Provisioning](CloudflareProvisioning.md) for provider credential handling.

## 2. Service bearer tokens

The standard static credential is a high-entropy token prefixed with `lmg_`. The gateway stores a SHA-256 digest and expiry, compares the digest using a constant-time comparison, and displays the raw credential at issuance. Each service has one active static credential; issuing a replacement rotates it. The default lifetime is 90 days, configurable from 1 to 365 days using `token-issue --days`.

Clients transmit `Authorization: Bearer <token>` over HTTPS. See [Quick Start](QuickStart.md#3-register-a-local-mcp) for client configuration.

## 3. External OAuth integration

OAuth is an authorization protocol that lets a user grant an application access to a resource. The authorization server handles identity, client registration, user consent, and access token issuance. Local MCP Gateway acts as the resource server, validating access tokens and protecting the MCP endpoint. An external authorization server is required for this flow.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant G as Gateway
    participant A as Authorization server
    participant U as User
    C->>G: Request protected MCP
    G-->>C: 401 + resource metadata URL + scope
    C->>G: Read protected resource metadata
    G-->>C: Resource, issuer, required scope
    C->>A: Discover server and authorize resource
    A->>U: Sign in and consent
    U-->>A: Approve service access
    A-->>C: Authorization code and token exchange
    C->>G: Bearer access token
    G->>A: HTTPS token introspection
    A-->>G: Active grant, audience, scope and expiry
    G-->>C: Authorized MCP response
```

Protected Resource Metadata (RFC 9728) tells the MCP client which authorization server protects a resource and which scopes are supported. Token introspection (RFC 7662) is an authenticated HTTPS request to the authorization server to check the token's current grant.

### Authorization contract

- Register the exact public MCP URL at the authorization server and grant eligible users the service-level `mcp:invoke` scope. The URL identifies both the device and the service; the issuer owns the user-to-resource permission mapping.
- The authorization server supports the target client's MCP OAuth flow, including discovery, client registration, authorization code flow with PKCE S256 (a one-time code verifier), strict redirect validation, resource indicators, expiry, refresh, and revocation.
- The gateway advertises `/.well-known/oauth-protected-resource/<slug>/mcp` and the supported scope in metadata. Its authentication challenge identifies the metadata URL and required scope.
- Introspection returns `active: true`, a nonempty `sub`, the configured `iss`, an unexpired numeric `exp`, an `aud` equal to the exact canonical public MCP URL (string or single-element array), and a space-separated `scope` containing `mcp:invoke`.
- Missing or invalid grants receive 401; a grant for another resource receives 403. A grant with insufficient scope receives 403 with an `insufficient_scope` challenge. Provider failure receives 503. Each OAuth request performs introspection so the provider controls revocation.
- The service is the authorization unit. Tool-specific restrictions and local approval belong in the local MCP server.

Configure the issuer and its confidential introspection client when setting up the gateway:

```bash
mcp-gateway configure --public-url https://mcp-pc01.example.com \
  --oauth-issuer https://auth.example.com \
  --oauth-introspection-url https://auth.example.com/introspect \
  --oauth-client-id gateway-pc01 \
  --oauth-secret-file /private/gateway-client-secret.txt
mcp-gateway register system http://127.0.0.1:3002/mcp --oauth
```

Provision the resource and its grant at the authorization server before registration. For an OAuth deployment, complete the actual client consent and revocation acceptance in [Development and Acceptance](Implementation.md#4-deployment-acceptance).

## 4. Local trust boundary

The public router exposes registered MCP resources and OAuth metadata on the data port. The local management process binds to 127.0.0.1 on a separate port.

- Management API operations require the independent management key. The launcher verifies the existing management process with an HMAC challenge and opens the browser using a URL fragment; the browser removes the fragment and retains the key for the tab session. Management validates Host and Origin, rejects cross-site access, and applies restrictive browser response headers.
- The gateway validates the public Host against its configured origin. It does not restrict the Origin header: remote clients authenticate with explicit bearer credentials rather than cookies, and cloud AI connectors send their own web origin. HTTP endpoints must use explicit loopback addresses. The proxy removes the public Host and Origin, external authorization, cookies, and spoofable forwarding headers and uses the registered local endpoint, so a local MCP server's own Host and Origin checks see a loopback request.
- Loopback protects against external network access. Untrusted local processes require OS account isolation, least privilege, and appropriate upstream authentication. Keep the data directory and credential files private; Unix-like systems enforce ownership and restrictive permissions, and Windows deployments use private per-user storage and appropriate NTFS permissions.
- Expose only the gateway data port through the tunnel. The management port and local business ports must remain private.

## 5. Revocation and diagnostic logs

Disabling a service or revoking its credential blocks subsequent requests. Requests already authorized may have executed a tool or may continue streaming until their deadline. Emergency isolation stops the gateway and revokes its device tunnel; the business server owns restoration of completed side effects. See [Deployment](Deployment.md#4-operation-and-retirement).

Gateway logs record service, request method, elapsed time, and operational failures. Management and connector logs aid local diagnosis. For customer deployments requiring compliance auditing, configure the surrounding operational audit system to retain appropriate caller, device, outcome, and request identifiers. Protect logs and exclude secrets, authorization headers, screenshots, and full tool payloads.

References: [MCP Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization), [MCP Security Best Practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices), [RFC 9728](https://www.rfc-editor.org/rfc/rfc9728), [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707).

## Stdio profiles

Protect the management key like local program execution access. An authenticated administrator can select a trusted local executable and supply arguments and environment overrides. The gateway launches it only on authorized initialization. The browser saves these settings in the private SQLite registry. Environment values are stored in plaintext. Use the program's credential store for secrets. The service list omits the launch settings. The authenticated local editor returns the executable, arguments and variable names. It never returns saved environment values.

Operators using file-based profiles should restrict write access to the gateway operator. A file profile name begins with a lowercase letter or digit and contains at most 63 lowercase letters, digits and hyphens. The registry stores its reference. Unregistering a service leaves externally maintained files alone.

The process runs as the gateway user with access to that user's files. The gateway starts it directly without a shell. It passes selected system, user, temporary directory and desktop session variables plus explicit profile overrides. Public request headers and the gateway bearer token are excluded. Child stderr is discarded. Keep credentials out of arguments and profile files.

A service credential permits calls to every tool that the program exposes. Enforce read-only access or human approval for sensitive actions in the local server. A mail reader can expose private content and a send tool can deliver mail.
