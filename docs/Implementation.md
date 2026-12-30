# Development and Acceptance

This document defines the development workflow and release acceptance for Local MCP Gateway. Begin with [Project Purpose and Architecture](README.md), then read the owning contract before changing a component.

## 1. Code organization

The runtime uses Python 3.11+, aiohttp (asynchronous HTTP server and client), and SQLite. PyInstaller packages executables; NSIS builds the Windows installer.

| Location | Responsibility |
|---|---|
| `src/local_mcp_gateway/Gateway.py`, `Proxy.py`, `ResourceLimits.py` | Public HTTP entry point, forwarding, and resource policy |
| `STDIOProfile.py`, `STDIOProcess.py`, `STDIOTransport.py` | Local launch configuration, child process I/O and HTTP session lifecycle |
| `Registry.py`, `Settings.py`, `Authorization.py` | Durable service identity, settings, and authorization |
| `Management.py`, `CLI.py`, `ManagementServer.py` | Shared application operations and local control interfaces |
| `ManagementPage.py`, `ManagementTranslations.py` | Browser UI and language resources |
| `ServiceManager.py`, `WindowsJob.py`, `Logging.py` | Native service management, process ownership, and logging |
| `TunnelProviders.py`, `providers/Cloudflare/` | Provider protocol and Cloudflare deployment |
| `scripts/` | Build, installer, and independent provisioning helper |
| `tests/` | Shared scenario foundations, page objects, local service fixtures, and acceptance tests |

Use object-oriented design (OO), separation of concerns, and DRY (Don't Repeat Yourself). Give related state and operations one owner. Keep module dependencies one-directional, shared behavior in classes or reusable abstractions, and control-flow states in typed data or integer enum members. Follow the project's coding standards for camelCase identifiers, acronym casing, CamelCase modules, snake_case persisted JSON and URL parameters, and English comments. Respect standardized external wire keys and existing documented interfaces. Keep errors visible and route diagnostics through the shared logger.

After behavior tests pass, review vertical spacing: separate independent logical phases with one blank line, keep related statements and control-flow clauses contiguous, and verify that any spacing-only commit preserves nonblank lines. Record change history in commits and PRs.

## 2. Develop and build

```bash
python -m pip install -e . -r REQUIREMENTS_TEST.txt
mcp-gateway manage --open
```

For an executable build:

```bash
python -m pip install . pyinstaller
python scripts/Build.py
```

Windows builds require NSIS and produce `dist/mcp-gateway-setup.exe` with shared console and windowless launchers. Linux and macOS builds produce `dist/mcp-gateway` with `dist/providers/`. Keep executable and provider artifacts together.

## 3. Automated testing

```mermaid
flowchart LR
    A["User scenario"] --> B["Regression test (red)"]
    B --> C["Focused implementation"]
    C --> D["Same test (green)"]
    D --> E["Core and surrounding tests"]
    E --> F["Full source + packaged suites"]
    F --> G["Spacing-only review"]
```

The focused core scenario uses the actual CLI, live HTTP servers, file-based SQLite registry, and MCP SDK client. Browser scenarios use Selenium with Chrome against the real management server. Shared bases own subprocesses, temporary directories, HTTP waits, and page actions; scenario tests own the user flow and its assertions.

Run the core test for each change and the full suite after refactors and before releases:

```bash
python -m unittest tests.CoreFlowTest -v
python -m unittest discover -s tests -p "*Test.py" -v
```

For a reproduced bug, write the scenario before changing production code, confirm an assertion fails for the reported behavior, fix the cause, and run the identical test again. Keep the regression guard and record both runs in the PR. Reuse shared test foundations, retain distinct scenarios, and use real servers and clients. External-system fixtures provide deterministic failure paths; execute the real external acceptance when dedicated test credentials are available.

| Environment variable | Purpose |
|---|---|
| `LOCAL_MCP_GATEWAY_TEST_BROWSER=1` | Enable real Chrome/Selenium management scenarios |
| `LOCAL_MCP_GATEWAY_TEST_BINARY` | Path to the packaged/installed executable under test |
| `LOCAL_MCP_GATEWAY_TEST_SERVICE=1` | Exercise native service installation and removal under an isolated OS user |
| `LOCAL_MCP_GATEWAY_TEST_CLOUDFLARE_ZONE` | Active dedicated Cloudflare test DNS zone |
| `LOCAL_MCP_GATEWAY_TEST_CLOUDFLARE_API_TOKEN` | Restricted API token for the dedicated zone/account |

The [Test and build workflow](../.github/workflows/Build.yml) runs the complete source suite and packaged/installed scenarios on Windows, Linux and macOS, including browser and native lifecycle tests. The [provisioning workflow](../.github/workflows/CloudflareProvisioning.yml) runs the independent helper scenarios and builds its artifacts. Run the independent scenario with:

```bash
python -m unittest tests.provisioning.CloudflareProvisioningTest -v
```

## 4. Deployment acceptance

Local automated tests establish application behavior. A deployment also needs real infrastructure and target-client validation.

### Real Cloudflare acceptance

Use a dedicated test account/zone with the restricted permissions in [Cloudflare Provisioning](CloudflareProvisioning.md#1-prepare-the-account-and-zone) and cloudflared on PATH. Set both Cloudflare test environment variables using the local or CI secret store and run:

```bash
python -m unittest tests.provisioning.LiveCloudflareFlowTest -v
```

The live scenario uses the real Cloudflare API, provisions a unique disposable device identity, reconciles its profile, starts the actual connector and gateway, and invokes a harmless MCP tool over public HTTPS with the SDK. It verifies the stable URL after reconnection and credential revocation. Cleanup is limited to the test-created tunnel and matching DNS records. Run only in a dedicated test environment; review the account for leftover test resources after an interrupted run. Missing both test settings skips this scenario; supplying only one is a configuration error.

### Actual cloud AI and external OAuth acceptance

Use the intended cloud AI client and a harmless test MCP. Establish the [deployment verification](Deployment.md#3-delivery-verification). For OAuth, configure the intended external provider and grant the canonical resource according to [Security](Security.md#3-external-oauth-integration). Verify real discovery, registration, consent, resource-bound invocation, token expiry and refresh, and grant revocation. Record the provider, client, MCP version, and outcome in the release PR.

### Release gates

| Area | Required scenario |
|---|---|
| Stable registration | Independent servers, idempotent registration, Unicode label, endpoint change, restart recovery and slug reservation |
| MCP forwarding | Initialization, tool discovery and invocation, session handling, JSON/SSE, failure and cancellation |
| Security | Bearer rotation and revocation, resource and scope isolation, Host/Origin checks, separate management boundary |
| Browser | Configure and publish services in real Chrome, language preference, credential copy actions, edits and retirement |
| Runtime | Source and packaged/installed scenarios on supported platforms, native service start/stop, upgrade preservation (`scripts/TestUpgrade.ps1` on Windows: the running background service survives an in-place upgrade on one complete runtime) |
| Real deployment | Dedicated Cloudflare HTTPS, reconnection, actual target AI and optional OAuth provider acceptance |
| Operation | Device recovery/retirement, resource usage and long-running reliability, customer access controls |

Record automated and environment-specific results separately. A skipped test or unconfigured external provider requires an explicit acceptance status; it is not evidence of a successful live deployment. Update the authoritative contract documents with verified changes.
