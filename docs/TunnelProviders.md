# Tunnel Providers

A tunnel provider is a trusted local plugin that establishes the public HTTPS origin and manages connectivity for the gateway. The gateway depends on the canonical origin and data port; providers own their cloud API and connector lifecycle.

```mermaid
flowchart LR
    UI["Management UI"] --> M["Provider manager"]
    M -->|Versioned JSON over stdin/stdout| P["Cloudflare provider"]
    M -->|Same contract| X["Other trusted provider"]
    P --> C["Cloud resources and connector"]
    M -->|Canonical origin + port| G["Gateway settings"]
```

## 1. Install a provider

Place each provider in a subdirectory of `providers/` beside the gateway executable. Each subdirectory contains its executable and a `Provider.json` manifest. Source checkouts can declare a Python `source_module`. An administrator can select an alternate trusted directory through `mcp-gateway manage --providers-dir PATH`.

The manifest is a persisted JSON file with snake_case keys. The management application constructs its form from the field declarations.

| Manifest key | Meaning |
|---|---|
| `protocol_version` | Process protocol version (1) |
| `id` | Unique provider ID: lowercase letter followed by up to 39 lowercase letters, digits or hyphens |
| `name`, `description` | English default presentation |
| `executable`, optional `arguments` | Trusted local process command |
| `source_module` | Optional source-development module |
| `log_file` | Optional log filename relative to provider state |
| `fields` | Form definitions with id, label, type (text/password), required, and optional placeholder |
| `translations` | Optional en, zh-TW, and zh-CN overrides on the manifest or individual field declarations |

Use language-independent field IDs. Translations can override name, description, label, and placeholder. See the bundled [Provider.json](../providers/Cloudflare/Provider.json) for an implementation example.

## 2. Process protocol

The manager starts the executable directly and exchanges one JSON request and one JSON response through standard input and output. Each operation has a 180-second deadline. Use exit code zero for success and a nonzero exit code with a short secret-free `error` message for failure.

All requests include `protocolVersion` (1), `operation`, and an assigned `stateDirectory`.

| Operation | Additional request fields | Successful response |
|---|---|---|
| `provision` | `fields`, `gatewayPort`, `expectedPublicURL` (configured origin or null) | `publicURL`, `gatewayPort` |
| `resume` | None | Empty object |
| `remove` | None | Empty object |

Provision establishes or reconciles the device identity and connector configuration. A configured origin and port must be preserved. The management server serializes configuration changes, checks initial data-port availability, and validates the returned origin and port. The provider persists its durable state in the assigned directory.

Resume restores the local connector with its existing credential. Remove stops and unregisters the local connector while retaining cloud resources and recovery state. Cloud resource retirement belongs to the service operator.

## 3. Trust and lifecycle

Providers run with the local administrator's process privileges and are installed only from trusted packages. The authenticated [local control plane](Security.md#4-local-trust-boundary) sends credentials through the process input. Store password fields securely; the manager persists only non-password input defaults. Return sanitized diagnostics, and keep raw secrets out of logs, process output, and persisted nonsecret settings.

Bundled provider connectors are stopped and resumed during Windows installer upgrades. The [Cloudflare provisioning](CloudflareProvisioning.md) and [deployment](Deployment.md) documents define its concrete operational workflow.
