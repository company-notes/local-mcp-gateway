# Tunnel Providers

A tunnel provider is an optional local deployment plugin that establishes a publicly reachable HTTPS origin for the gateway. The gateway's HTTP routing, registry and authorization depend only on the public origin and data port. The management application discovers provider manifests and renders their declared fields.

```mermaid
flowchart LR
    UI["Local management UI"] --> M["Provider manager"]
    M -->|JSON stdin / stdout| P["Cloudflare provider executable"]
    M -->|Same contract| X["Other trusted provider"]
    P --> C["Cloudflare API / connector"]
    M -->|Public URL and data port| G["Gateway configuration"]
```

## 1. Discovery and installation

Providers reside in the providers directory next to the gateway executable. Each subdirectory contains Provider.json and its executable. Only install trusted provider packages: provider code runs with the same local user permissions as the management application. The local administrator may select an alternate trusted directory using the management CLI's --providers-dir argument. A source checkout supports an optional source_module field for development.

Provider.json uses snake_case for persisted manifest keys. Protocol version 1 defines id, name, description, executable, optional arguments, optional log_file (a diagnostic log filename relative to provider state), and fields. Each field declares id, label, type (text or password), required, and optional placeholder. The manager derives its form from these descriptors; Cloudflare-specific field names and API operations reside in the provider package. Providers may supply a translations map keyed by en, zh-TW or zh-CN on the manifest and individual field descriptors. The map overrides displayed name, description, label or placeholder strings; the default text is English. Field IDs and stored values are language-independent.

## 2. Process contract

The manager launches the provider executable directly, without a shell. JSON input is passed through standard input. The executable returns one JSON object on standard output and exits. Exit code zero indicates success; errors return a nonzero exit code and a short secret-free error message in the error field. The manager does not display arbitrary stderr output. The process has a bounded execution deadline.

The request contains protocolVersion (1), operation, and an assigned stateDirectory. The provision operation also receives fields, gatewayPort and expectedPublicURL. The latter is the configured public origin, if one exists. Provisioning must preserve it and the supplied data port. A successful result contains publicURL and gatewayPort. The manager validates that the initial data port is available before provisioning and verifies the returned HTTPS origin and port before saving it.

The resume operation restores the locally configured connector using its existing credential; remove stops and unregisters the locally managed connector without deleting cloud resources. Both operations return an empty object on success. Providers keep their own durable identity and credential state beneath stateDirectory. The manager persists only non-password field defaults for convenience.

## 3. Security and lifecycle

Use the authenticated loopback management plane defined in [Security](Security.md). Secrets travel in the request body and process input; provider implementations must keep them out of logs, persisted non-secret configuration and returned diagnostics. The management host never sends the gateway's own access token to a provider. Provider commands and executable paths originate from trusted local manifests, never browser inputs.

Providers own cloud resource reconciliation, connector installation and recovery. The manager serializes provisioning operations and retains the canonical gateway origin. Installer upgrades stop and resume bundled provider connectors; uninstallation stops local provider connectors and retains durable recovery state.

The bundled Cloudflare implementation and deployment procedure are documented in [Cloudflare Provisioning](CloudflareProvisioning.md).
