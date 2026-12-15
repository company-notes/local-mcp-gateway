# Implementation and Acceptance

This document translates the [overall architecture](README.md) into deliverable development tasks and tests. The authoritative implementation contracts are maintained in [Service Registration and HTTP Proxying](gateway.md), [Authentication and Security](security.md), and [Deployment and Operations](deployment.md). The following is the target implementation plan; completed functionality is established through acceptance tests.

## 1. Development sequence

```mermaid
flowchart TD
    A["Persistent local gateway<br/>Registry + protected IPC"]
    B["HTTP Reverse Proxy<br/>Streamable HTTP / SSE"]
    C["Service-level authorization<br/>OAuth / Bearer / Auditing"]
    D["Cloudflare provisioning<br/>One tunnel per device"]
    E["End-to-end acceptance<br/>Real AI clients + long-running operation"]
    A --> B --> C --> D --> E
```

| Workstream | Completion criteria |
|---|---|
| Gateway core | Persistent service, durable registry, CLI/IPC, service updates and disablement |
| HTTP data plane | Arbitrary local Streamable HTTP MCP servers can connect through registration, with correct streaming and error semantics |
| Authentication and authorization | Shared OAuth authorization, bearer access, cross-service isolation, revocation, quotas, and security logs |
| Deployment | Automated Named Tunnel, DNS, cloudflared, and gateway service configuration, including recovery and retirement workflows |
| Integration | Validate generality using custom and third-party MCP servers, and verify OAuth compatibility with real target cloud AI clients |

Use mature HTTP proxy, persistent storage, OAuth/token validation libraries, and Cloudflare API SDKs. Select the implementation language, framework, and identity provider based on cross-platform deployment, maintainability, and protocol compatibility. Record the selected contracts in their authoritative documents.

## 2. Acceptance test matrix

| Area | Required acceptance tests |
|---|---|
| Registration | Two unrelated HTTP MCP servers on different ports; create, update, delete; idempotent re-registration; conflicting names; restart recovery. |
| Stable URLs | Public URLs remain unchanged after port changes, gateway restarts, cloudflared restarts, network changes, and multi-day offline periods. |
| Generality | Register a third-party HTTP MCP through the CLI without modifying its source code; custom MCP servers can register through authorized IPC. |
| MCP transport | Initialization, tools/list, tools/call, notifications, JSON responses, SSE, session IDs, GET/POST/DELETE, and error statuses for the tested protocol versions. |
| Streaming | SSE events arrive promptly; concurrent services work; slow clients, timeouts, and cancellation release resources; screenshots and larger responses work. |
| OAuth | Metadata discovery, client registration, PKCE, resource/audience, consent, token expiry, refresh, and revocation, verified with actual target AI clients. |
| Bearer | Correct service tokens work; expired, revoked, cross-device, and cross-service tokens are rejected; rotation invalidates the previous token. |
| Trust boundaries | Reject unauthorized requests and spoofed Host/Origin; public routes cannot reach management IPC; test SSRF, path traversal, forged forwarding headers, and direct local access risks. |
| Resources | Request, response, and concurrency limits are enforced; long SSE streams leave capacity for ordinary calls; overload and cancellation do not trigger duplicate tool execution. |
| Operations | New-device provisioning, failure retries, token rotation, device reinstallation and retirement; account resources and costs are traceable. |

## 3. Delivery requirements

- Automated unit tests cover the registry, routing, token validation, and policies.
- Local integration tests use at least two independent HTTP MCP servers and include SSE and failure scenarios.
- Cloudflare end-to-end tests use a dedicated test domain and device. Complete OAuth sign-in and tool invocation with real cloud AI applications; add supported clients and MCP protocol versions to the test matrix.
- Pass security acceptance and customer access revocation tests before publishing production endpoints.
- Observe idle connections, SSE, reconnection, resource utilization, and actual bills during long-running trials. Configure actionable alerts and recovery procedures.

Update the documentation alongside verified design and interface changes, following the [documentation maintenance principles](README.md#5-documentation-map) to maintain a single source of truth.
