# Service Registration and HTTP Proxying

The gateway publishes registered local MCP endpoints under one public HTTPS origin. It handles HTTP transport and access control while each registered server owns its MCP implementation. See the [overall architecture](README.md).

## 1. Registration and request flow

```mermaid
sequenceDiagram
    participant D as Developer / local administrator
    participant R as Registry
    participant A as Remote MCP client
    participant G as Gateway
    participant M as Local MCP server
    D->>M: Start local HTTP MCP
    D->>R: Register display name, slug, endpoint
    R-->>D: Stable public URL
    D->>A: Configure URL and credential
    A->>G: Authorized MCP request
    G->>R: Resolve service and policy
    G->>M: Forward HTTP request
    M-->>G: JSON or SSE response
    G-->>A: Stream response
```

## 2. Service identity

The public URL follows `https://<device-hostname>/<url-slug>/mcp`. The device hostname is assigned by the tunnel provider.

| Field | Meaning and constraints |
|---|---|
| Service ID | Permanent internal unique identifier |
| Display name | Mutable Unicode label, 1–120 printable characters; labels can repeat |
| URL slug | Immutable, device-unique path identifier, 1–63 lowercase ASCII letters, digits, or hyphens; begins and ends with a letter or digit |
| Upstream endpoint | Complete explicit loopback HTTP URL with port and path; accepts 127.0.0.1 or ::1. The browser manages `stdio:@local` settings directly. File-based services use `stdio:<profile>` |
| Enabled | Controls whether authorized remote requests can be forwarded |
| Authorization | Service bearer credential and optional OAuth setting |
| Upstream credential | Reference to a private credential file for the local MCP server |
| Published paths | Optional paths of the service's own API that callers reach without the gateway credential; see [Published API paths](#6-published-api-paths) |

The registry allocates a random permanent slug when the administrator leaves it empty. The system reserves `health`, `oauth`, and `admin`. A retired service retains its slug reservation to protect existing authorization grants from reassignment.

Renaming a service or changing its upstream port preserves its service ID, slug, and remote credential. Identical registration with an explicit slug is idempotent; use the update operation for changes. A temporarily offline service retains its registration.

The registration and list commands expose the keys `service_id`, `name` (slug), `display_name`, `public_url`, `upstream_endpoint`, `enabled`, `oauth_enabled`, and `public_routes`; each published path lists `path`, `public_url`, `upstream_path`, and `requests_per_minute`. SQLite transactions coordinate updates by the browser and CLI. The gateway resolves each incoming request against the current registry.

## 3. HTTP transport

Streamable HTTP is the standard MCP HTTP transport. JSON-RPC messages represent initialization, tool discovery, invocation, and notifications; SSE (Server-Sent Events) provides incremental response events over HTTP.

- Route GET, POST, and DELETE to the registered complete upstream URL, preserving the request query string.
- Preserve MCP protocol and session headers, content type, accept headers, response status, and response bytes where permitted by the [security contract](Security.md).
- Forward each response incrementally and release the upstream connection on downstream cancellation. Tool calls may produce side effects; automatic retries of uncertain invocations are prohibited.
- Use the canonical upstream path. Upstream redirects are rejected; an upstream authentication failure is reported as a gateway error.
- Each server owns its tools, prompts, resources, and MCP sessions.

### Stdio sessions

The gateway accepts a single JSON-RPC request or notification per POST. An authorized `initialize` creates a dedicated process. Send the returned `Mcp-Session-Id` and the same credential on subsequent requests. Requests within one session are serialized. A notification receives 202. DELETE closes the session and returns 204.

The gateway reads newline-delimited JSON from stdout and returns one JSON response per call. This mode supports request/response tools. GET streams return 405, server notifications are discarded and server-initiated requests receive JSON-RPC error -32601. Use native HTTP upstreams for streaming or bidirectional clients.

Sessions expire after 30 idle minutes. A sweep every five seconds retires idle sessions and inactive sessions whose registry record changed. The maximum is four sessions per service and 32 per gateway. Each new session loads the saved launch settings. Editing managed settings invalidates prior sessions. A failed process ends the session. Reinitialize after a 404 and check the outcome of any interrupted tool call before retrying. The gateway never replays a call.

Stdio services cannot publish anonymous HTTP paths. Remove existing paths before switching an HTTP registration to stdio. The switch clears the upstream HTTP credential reference.

## 4. Resource limits

The limits protect a device against excessive work and maintain capacity for ordinary requests while GET streams are active.

| Limit | Default | Configuration |
|---|---:|---|
| Request body | 8 MiB | `request_limit` in gateway config |
| Response body | 32 MiB | `response_limit` in gateway config |
| Total upstream request time | 300 seconds | `request_timeout` in gateway config |
| Upstream connection time | 5 seconds | Gateway HTTP client |
| Concurrent requests per device | 32 | `ResourceLimits` policy |
| Concurrent requests per service | 4 | `ResourceLimits` policy |
| Concurrent GET streams per service | 2 | `ResourceLimits` policy |
| Requests per service per minute | 120 | `ResourceLimits` policy |
| Requests per published path per minute | None | `--requests-per-minute` when publishing the path |

Limits are enforced locally regardless of the chosen tunnel. Response bytes are counted during forwarding. An oversized response whose headers have already been sent is terminated. Tune workloads and evaluate longer streams through [deployment acceptance](Implementation.md#4-deployment-acceptance).

## 5. HTTP outcomes

| Condition | Status |
|---|---:|
| Unrecognized or retired service, or a path that is not published | 404 |
| Invalid Host | 400 |
| Insufficient authorization | 403 |
| Missing, expired, or revoked credential, or a published path's own rejection | 401 |
| Unsupported MCP HTTP method | 405 |
| Request body too large | 413 |
| Rate or concurrency limit reached | 429 |
| Upstream redirect, rejected local credential, or transport failure | 502 |
| Disabled or offline service, or unavailable OAuth provider | 503 |
| Upstream request timeout | 504 |

When streaming has begun, transport errors terminate the stream. The client can establish a new session according to the MCP protocol. See [MCP Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).

## 6. Published API paths

A published path is a path of the service's own HTTP API that the gateway forwards without its own credential, for callers that cannot hold one, such as a script that polls whether anything changed. The gateway routes only paths that the administrator published; the service decides what each path requires.

```bash
mcp-gateway route-publish line api/signal
mcp-gateway route-publish line v2/signal --upstream-path /api/signal --requests-per-minute 120
mcp-gateway route-unpublish line v2/signal
```

- The public URL is `https://<device-hostname>/<url-slug>/<path>`, which reaches `<upstream-path>` on the host and port of the registered endpoint. The upstream path defaults to `/<path>`; the path `mcp` belongs to the MCP endpoint.
- The path must match exactly; the gateway has no wildcard or prefix routes.
- Any method, the query string, the body, and the caller's `Authorization` header reach the service unchanged. The gateway does not attach the upstream credential, and a rejection from the service, including its `WWW-Authenticate` challenge, reaches the caller.
- Host, Origin, forwarding headers, and cookies are handled as for the MCP endpoint. Every service shares the public origin, so cookies are not forwarded in either direction.
- Disabling a service closes its published paths; unregistering it removes them. A published path has no request limit unless the administrator sets one; it never consumes the service's MCP capacity.
