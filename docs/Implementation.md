# Implementation and Acceptance

This document translates the [overall architecture](README.md) into deliverable development tasks and tests. The authoritative implementation contracts are maintained in [Service Registration and HTTP Proxying](Gateway.md), [Authentication and Security](Security.md), and [Deployment and Operations](Deployment.md). The following is the target implementation plan; completed functionality is established through acceptance tests.

## 1. Development sequence

```mermaid
flowchart TD
    A["Persistent local gateway<br/>Registry + local Web management / CLI"]
    B["HTTP Reverse Proxy<br/>Streamable HTTP / SSE"]
    C["Service-level authorization<br/>OAuth / Bearer / Auditing"]
    D["Cloudflare provisioning<br/>One tunnel per device"]
    E["End-to-end acceptance<br/>Real AI clients + long-running operation"]
    A --> B --> C --> D --> E
```

| Workstream | Completion criteria |
|---|---|
| Gateway core | Persistent service, durable registry, Web management, CLI, service updates and disablement |
| HTTP data plane | Arbitrary local Streamable HTTP MCP servers can connect through registration, with correct streaming and error semantics |
| Authentication and authorization | Shared OAuth authorization, bearer access, cross-service isolation, revocation, quotas, and security logs |
| Deployment | Named Tunnel, DNS, cloudflared, and gateway service configuration, including recovery and retirement workflows |
| Integration | Validate generality using custom and third-party MCP servers, and verify OAuth compatibility with real target cloud AI clients |

Use mature HTTP proxy, persistent storage, OAuth/token validation libraries, and Cloudflare API SDKs. Select the implementation language, framework, and identity provider based on cross-platform deployment, maintainability, and protocol compatibility. Record the selected contracts in their authoritative documents.

## 2. Acceptance test matrix

| Area | Required acceptance tests |
|---|---|
| Registration | Two unrelated HTTP MCP servers on different ports; create, update, delete; idempotent re-registration; conflicting names; restart recovery. |
| Stable URLs | Public URLs remain unchanged after port changes, gateway restarts, cloudflared restarts, network changes, and multi-day offline periods. |
| Generality | Register a third-party HTTP MCP through the CLI without modifying its source code; custom MCP servers can register through the authorized local CLI. |
| MCP transport | Initialization, tools/list, tools/call, notifications, JSON responses, SSE, session IDs, GET/POST/DELETE, and error statuses for the tested protocol versions. |
| Streaming | SSE events arrive promptly; concurrent services work; slow clients, timeouts, and cancellation release resources; screenshots and larger responses work. |
| OAuth | Metadata discovery, client registration, PKCE, resource/audience, consent, token expiry, refresh, and revocation, verified with actual target AI clients. |
| Bearer | Correct service tokens work; expired, revoked, cross-device, and cross-service tokens are rejected; rotation invalidates the previous token. |
| Trust boundaries | Reject unauthorized requests and spoofed Host/Origin; public routes cannot reach registry management; test SSRF, path traversal, forged forwarding headers, and direct local access risks. |
| Browser management | Configure a fresh installation, register multiple services, issue/revoke credentials, update endpoints, disable and unregister, and verify the same registry through the CLI. On Windows, install and remove the background gateway through the browser. |
| Resources | Request, response, and concurrency limits are enforced; long SSE streams leave capacity for ordinary calls; overload and cancellation do not trigger duplicate tool execution. |
| Operations | New-device provisioning, failure retries, token rotation, device reinstallation and retirement; account resources and costs are traceable. |

## 3. Development and test commands

The test suite uses the actual CLI, subprocesses, live HTTP services, a persistent SQLite registry, an MCP SDK client/server, and Selenium with a real Chrome browser for the administration workflow. Set LOCAL_MCP_GATEWAY_TEST_BROWSER=1 to enable browser scenarios on a development machine with Chrome installed; the build workflow enables them automatically. The focused scenario is `tests/CoreFlowTest.py`. Run it on each code change; run the complete suite for releases and refactors:

```bash
python -m pip install . -r REQUIREMENTS_TEST.txt
python -m unittest tests.CoreFlowTest -v
python -m unittest discover -s tests -p "*Test.py" -v
```

Production and test code use CamelCase module names, camelCase identifiers, consistent acronym casing, encapsulated responsibilities, DRY shared helpers, fail-fast error handling, and English comments. Use integer enum members for internal states and snake_case for persisted JSON keys. Keep logical code phases visually separated with a single blank line. For each reproduced defect, add a regression scenario, confirm the failure, fix the cause, and rerun the same test and surrounding suite. Test the installed executable as well as the source runtime. Keep test credentials isolated from production.

The browser tunnel provisioning scenario uses the same management API, installed provider process protocol, Cloudflare provisioning logic and persistent configuration. The Cloudflare API and network connector are isolated external-system fixtures in CI; native Windows service management starts a harmless connector fixture process. A real Cloudflare account and active zone are required for live connectivity acceptance. See [Cloudflare Provisioning](CloudflareProvisioning.md).

## 4. Delivery requirements

- Automated unit tests cover the registry, routing, token validation, and policies.
- Local integration tests use at least two independent HTTP MCP servers and include SSE and failure scenarios.
- Cloudflare end-to-end tests use a dedicated test domain and device. Complete OAuth sign-in and tool invocation with real cloud AI applications; add supported clients and MCP protocol versions to the test matrix.
- Pass security acceptance and customer access revocation tests before publishing production endpoints.
- Observe idle connections, SSE, reconnection, resource utilization, and actual bills during long-running trials. Configure actionable alerts and recovery procedures.

Update the documentation alongside verified design and interface changes, following the [documentation maintenance principles](README.md#5-documentation-map) to maintain a single source of truth.
