# Service Registration and HTTP Proxying

Start with [Project Purpose and Architecture](README.md). This document defines the local gateway's service management and data forwarding contracts.

## 1. Registration and request flow

```mermaid
sequenceDiagram
    participant D as Developer / Local Application
    participant G as Gateway
    participant R as Local Registry
    participant M as Local MCP
    participant A as Cloud AI
    D->>M: Start Streamable HTTP server
    D->>G: Register name and endpoint through local management interface
    G->>G: Validate management permissions, target, and name
    G->>R: Persist service configuration
    G-->>D: Stable public endpoint
    D->>A: Configure MCP URL and authorize access
    A->>G: Send authorized HTTP request through tunnel
    G->>G: Check permissions, apply limits, select route
    G->>M: Forward to registered endpoint
    M-->>G: HTTP JSON or SSE response
    G-->>A: Stream response
```

## 2. Stable service identity

Public MCP endpoints follow the pattern `https://<device-hostname>/<service-name>/mcp`. The device hostname is assigned during provisioning. The local administrator chooses the service name. Service names consist of 1–63 lowercase ASCII letters, digits, or hyphens, beginning and ending with an alphanumeric character (for example, `android` or `system-api`). System paths and names are reserved.

Service names are unique within a device. The URL is determined by the configured public hostname and service name. The registry persists the name, identity, and route; the port is an updatable upstream connection property. Re-registering an existing service requires an authorized administrator to update the existing record. Conflicting or competing registrations are rejected explicitly. When a service is deleted, retain its identity revocation information so that existing grants cannot accidentally apply to a new service.

Each registry record contains at least:

| Field | Description |
|---|---|
| service_id | Persistent, unique ID assigned by the gateway for authorization and auditing |
| name | Service name used in the public path |
| upstream_endpoint | Complete local HTTP MCP URL, such as http://127.0.0.1:3001/mcp |
| enabled | Whether remote requests are accepted |
| access_policy | Reference to authorization settings, defined in [Authentication and Security](Security.md) |
| upstream_credential_ref | Optional reference to upstream credentials held in the local secret store |

Health status (online/offline) reflects connection results or inexpensive health checks and remains separate from persistent registration. A stopped service retains its registration and resumes with the same URL. Health checks must avoid invoking tools that have side effects.

## 3. Local management interface

The CLI provides a shared registration interface for developers and third-party services. The CLI communicates with the gateway through IPC (Inter-Process Communication), using a Unix domain socket or Windows named pipe with operating-system access controls. Registration, update, and deletion operations require local administrator authorization.

Target CLI contract (interface specification to be implemented):

```bash
mcp-gateway start --port 9000

mcp-gateway register android http://127.0.0.1:3001/mcp
mcp-gateway register system http://127.0.0.1:3002/mcp
mcp-gateway list
mcp-gateway update android http://127.0.0.1:5001/mcp
mcp-gateway unregister system
```

Registration returns the service ID, name, public endpoint, enabled status, and health status, with a machine-readable JSON output option. Custom MCP servers can register automatically through the same IPC contract; administrators can register third-party MCP servers using the CLI. Registration requires approval by an authorized administrator. Operations are idempotent: repeating the same operation produces a consistent result.

Use persistent local storage, such as SQLite (an embedded database), with transactions for consistent registry updates. The gateway loads existing records on startup and applies successful configuration updates immediately. Store credentials in the operating system's secure storage or a dedicated secret store with restricted permissions.

## 4. HTTP routing contract

The public path `/android/mcp` maps to the registered endpoint `http://127.0.0.1:3001/mcp`. The gateway routes using the registered complete URL and preserves valid query strings. The initial scope is local Streamable HTTP MCP endpoints; the service contract determines the target path and HTTP methods.

The gateway uses mature HTTP server and reverse proxy components to provide the following capabilities:

- Preserve HTTP methods, JSON-RPC messages, Content-Type, Accept, MCP-Protocol-Version, and relevant MCP session and SSE headers.
- Forward response data incrementally. SSE (Server-Sent Events) delivers events over a long-lived HTTP response; forwarding must maintain low event latency without buffering the complete response.
- Handle GET, POST, and protocol-required DELETE requests correctly. Preserve upstream HTTP status codes, necessary response headers, and MCP error semantics.
- Remove hop-by-hop headers (headers specific to the current HTTP connection) and reconstruct Host, Content-Length, and necessary forwarding information. Follow [Authentication and Security](Security.md) for Origin, Authorization, and trusted headers.
- Cancel or release upstream transport resources when the client disconnects. Tool execution may already have produced side effects; the gateway must never automatically retry a tool call whose completion is uncertain.
- Keep MCP session identifiers associated with the correct service route. Each MCP server retains its own tools, resources, prompts, and application-level session state.

Streamable HTTP is MCP's standard HTTP transport, supporting JSON responses and optional SSE streams. The stdio transport exchanges MCP messages through a process's standard input and output. A stdio-only MCP server first uses an independent MCP HTTP adapter to expose a Streamable HTTP endpoint, then follows the same registration flow. Support for legacy HTTP+SSE, when required, uses a protocol-compatible adapter that preserves the relationship between the SSE and message endpoints.

## 5. Errors and resource management

| Condition | Gateway behavior |
|---|---|
| Unknown service | 404 |
| Registered but disabled or offline service | Return 503 to authorized requests; preserve the stable service name |
| Missing or invalid credentials | 401 with authorization challenge as specified in the security contract |
| Valid credential with insufficient permissions | 403 |
| Request exceeds size limit | 413 |
| Concurrency, rate, or resource limit exceeded | 429, with Retry-After where applicable |
| Upstream error or timeout | 502 / 504; terminate the stream if the response has already started |

Apply configurable per-service and per-device limits to request rate, concurrent requests, request body size, response body size, stream count, and idle duration. Meter actual data transferred in both directions. Track long-lived SSE streams separately from ordinary requests to reserve capacity for normal tool calls. At the limit, explicitly reject new requests or terminate streams that exceed their allocation. Configure numerical limits according to customer workloads; see [Deployment and Operations](Deployment.md) for operational policy.

## 6. Protocol references

- [MCP Transports (2025-11-25 baseline)](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Current MCP specification and versions](https://modelcontextprotocol.io/specification/)

Build compatibility tests around the protocol versions supported by the actual MCP clients and servers. Preserve version-specific headers and transport semantics transparently.
