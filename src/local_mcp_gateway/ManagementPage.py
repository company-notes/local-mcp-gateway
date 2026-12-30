# SPDX-License-Identifier: Apache-2.0
from aiohttp import web


class ManagementPage:
    @classmethod
    async def index(cls, request):
        return web.Response(text=cls._HTML, content_type='text/html')

    @classmethod
    async def styles(cls, request):
        return web.Response(text=cls._CSS, content_type='text/css')

    @classmethod
    async def script(cls, request):
        return web.Response(text=cls._JS, content_type='application/javascript')

    _HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local MCP Gateway</title>
<link rel="stylesheet" href="/assets/management.css">
<script defer src="/assets/translations.js"></script>
<script defer src="/assets/management.js"></script>
</head>
<body>
<header><div class="brand">Local MCP Gateway <span data-i18n="administration">LOCAL ADMINISTRATION</span></div>
<div class="actions"><label class="languageControl"><span data-i18n="language">Language</span><select id="languageSelect" data-i18n-aria="language"><option value="en">English</option><option value="zh-TW">繁體中文</option><option value="zh-CN">简体中文</option></select></label><button id="refresh" class="secondary" hidden><span data-i18n="refresh">Refresh</span></button></div></header>
<main>
<section id="login"><h1><span data-i18n="unlockTitle">Unlock management</span></h1>
<p><span data-i18n="unlockHelp">Open the installed Local MCP Gateway shortcut to unlock automatically, or enter the management key from your private data directory.</span></p>
<form id="loginForm"><label><span data-i18n="managementKey">Management key</span><input id="managementKey" type="password" required autocomplete="off"></label>
<button><span data-i18n="unlock">Unlock</span></button></form></section>
<p id="notice" role="status" aria-live="polite"></p>
<div id="dashboard" hidden>
<div class="intro"><h1><span data-i18n="overview">Overview</span></h1><p><span data-i18n="overviewHelp">Manage remote access to MCP servers on this computer.</span></p></div>
<section id="gatewayOptions" hidden><h2><span data-i18n="gatewayOptions">Gateway options</span></h2><label><span data-i18n="gatewayPort">Gateway port</span><input id="gatewayPort" type="number" min="1" max="65535" value="9000" required></label>
<details><summary><span data-i18n="oauthProvider">OAuth provider (optional)</span></summary>
<label><span data-i18n="issuerURL">Issuer URL</span><input id="oauthIssuer" type="url"></label>
<label><span data-i18n="introspectionURL">Introspection URL</span><input id="oauthIntrospectionURL" type="url"></label>
<label><span data-i18n="clientID">Client ID</span><input id="oauthClientID"></label>
<label><span data-i18n="secretFile">Client secret file</span><input id="oauthSecretFile"></label></details></section>
<section id="tunnelSetup" hidden><h2><span data-i18n="publicTunnel">Public tunnel</span></h2><p><span data-i18n="tunnelHelp">Create a stable HTTPS endpoint using an installed tunnel provider, or configure an existing endpoint below.</span></p>
<form id="tunnelForm"><label><span data-i18n="tunnelProvider">Tunnel provider</span><select id="tunnelProvider"></select></label>
<div id="providerFields"></div>
<label class="check"><input id="startAfterProvision" type="checkbox" checked> <span data-i18n="autoStart">Install and start the gateway automatically</span></label>
<button id="provisionTunnel"><span data-i18n="createTunnel">Create tunnel &amp; configure gateway</span></button></form>
<p id="tunnelResult" role="status"></p></section>
<section id="configuration"><h2><span data-i18n="existingEndpoint">Use an existing HTTPS endpoint</span></h2><p><span data-i18n="existingHelp">Enter the HTTPS hostname configured for your tunnel. The gateway listens on a separate local port.</span> <a href="https://github.com/company-notes/local-mcp-gateway/blob/main/docs/CloudflareProvisioning.md" target="_blank" rel="noopener noreferrer"><span data-i18n="cloudflareGuide">Cloudflare provisioning guide</span></a></p>
<form id="configurationForm">
<label><span data-i18n="publicURL">Public HTTPS URL</span><input id="publicURL" type="url" placeholder="https://mcp-device.example.com" required></label>

<button><span data-i18n="saveConfiguration">Save configuration</span></button></form></section>
<div id="configuredView" hidden>
<section class="runtime"><div><h2><span data-i18n="backgroundGateway">Background gateway</span></h2><p id="publicAddress"></p><p id="gatewayStatus"></p><p><span data-i18n="restartHelp">Remove and reinstall an offline background service to restart it.</span></p></div>
<div class="actions"><button id="installService"><span data-i18n="installService">Install &amp; start service</span></button>
<button id="uninstallService" class="secondary"><span data-i18n="removeService">Remove service</span></button></div></section>
<section><div class="sectionTitle"><div><h2><span data-i18n="registeredServers">Registered MCP servers</span> <span id="serviceCount"></span></h2><p><span data-i18n="registeredHelp">Each server has an independent URL and access credential.</span></p></div>
<button id="addService"><span data-i18n="registerMCP">Register MCP</span></button></div>
<div id="services"></div></section>
<section id="registerPanel" hidden><h2 id="registerTitle" data-i18n="registerMCP">Register MCP</h2>
<form id="registerForm"><label><span data-i18n="displayName">Display name</span><input id="displayName" required maxlength="120" data-i18n-placeholder="displayNamePlaceholder"></label>
<label><span data-i18n="routeSlug">URL slug (optional)</span><input id="serviceName" maxlength="63" pattern="[a-z0-9](?:[a-z0-9\\-]{0,61}[a-z0-9])?" placeholder="desktop-intervention"></label>
<p data-i18n="routeSlugHelp">Use lowercase letters, digits or hyphens, or leave blank to generate a permanent route.</p>
<label><span data-i18n="transport">Transport</span>
<select id="transport"><option value="http" data-i18n="httpChoice">HTTP</option><option value="stdio" data-i18n="stdioChoice">stdio</option><option value="file" data-i18n="fileChoice">stdio profile</option></select></label>
<fieldset id="httpFields">
<label><span data-i18n="localEndpoint">Local MCP endpoint</span><input id="endpoint" type="text" required placeholder="http://127.0.0.1:8765/mcp/"></label>
<label><span data-i18n="upstreamSecret">Upstream bearer credential file (optional)</span><input id="upstreamSecretFile" placeholder="Absolute path to local token file" data-i18n-placeholder="upstreamPlaceholder"></label>
</fieldset>
<fieldset id="stdioFields" hidden disabled>
<label><span data-i18n="executable">Executable path</span><input id="stdioCommand" required autocomplete="off" placeholder="/usr/local/bin/protonmail-mcp"></label>
<p data-i18n="launchHelp"></p>
<div class="launchHeading"><strong data-i18n="arguments"></strong><button class="secondary" type="button" id="addArgument" data-i18n="addArgument"></button></div>
<div id="stdioArguments"></div>
<div class="launchHeading"><strong data-i18n="environment"></strong><button class="secondary" type="button" id="addVariable" data-i18n="addVariable"></button></div>
<div id="stdioEnvironment"></div>
<p class="local" data-i18n="variableHelp"></p>
</fieldset>
<label class="check"><input id="oauthEnabled" type="checkbox"> <span data-i18n="enableOAuth">Enable OAuth (requires configured provider)</span></label>
<div class="actions"><button id="saveService" data-i18n="register">Register</button><button id="cancelService" type="button" class="secondary"><span data-i18n="cancel">Cancel</span></button></div></form></section>
<section id="routePanel" hidden><h2><span data-i18n="publishPath">Publish API path</span> · <span id="routeService"></span></h2><p><span data-i18n="publishPathHelp">The gateway forwards this path to the service as the caller sent it, without the gateway credential. The service checks any credential it requires.</span></p>
<form id="routeForm"><label><span data-i18n="publicPath">Public path</span><input id="routePath" required placeholder="api/signal"></label>
<label><span data-i18n="upstreamPath">Service path (optional)</span><input id="routeUpstreamPath" placeholder="/api/signal"></label>
<label><span data-i18n="requestsPerMinute">Requests per minute (optional)</span><input id="routeRequestsPerMinute" type="number" min="1"></label>
<div class="actions"><button id="saveRoute"><span data-i18n="publish">Publish</span></button><button id="cancelRoute" type="button" class="secondary"><span data-i18n="cancel">Cancel</span></button></div></form></section>
<section id="tokenPanel" hidden><h2><span data-i18n="remoteToken">Remote bearer token</span></h2><p><span data-i18n="tokenHelp">Copy this credential now. Issuing a new token replaces the previous one.</span></p>
<label><span data-i18n="publicURL">Public HTTPS URL</span><input id="issuedURL" readonly></label><button id="copyIssuedURL" class="secondary" data-i18n="copyURL">Copy URL</button>
<label><span data-i18n="issuedToken">Issued bearer token</span><input id="issuedToken" readonly></label>
<div class="actions"><button id="copyToken" data-i18n="copyToken">Copy token</button>
<button id="copyHeaderKey" class="secondary" data-i18n="copyHeaderKey">Copy header key</button>
<button id="copyHeaderValue" class="secondary" data-i18n="copyHeaderValue">Copy header value</button>
<button id="copyHeader" class="secondary" data-i18n="copyHeader">Copy full header</button>
<button id="closeToken" class="secondary"><span data-i18n="close">Close</span></button></div></section>
</div></div>
</main></body></html>"""
    _CSS = """*{box-sizing:border-box} [hidden]{display:none!important}
body{margin:0;background:#f3f5f8;color:#182334;font:15px/1.55 system-ui,sans-serif}
header{background:#fff;border-bottom:1px solid #dce2ea;padding:18px max(24px,calc((100vw - 1060px)/2));display:flex;align-items:center;justify-content:space-between;gap:20px}
.brand{font-weight:750;font-size:20px;white-space:nowrap}.brand span{font-size:10px;letter-spacing:.08em;color:#64748b;margin-left:12px}
main{max-width:1108px;padding:28px 24px 60px;margin:auto}h1{font-size:32px;margin:0}h2{font-size:19px;margin:0 0 8px}p{margin:0 0 12px;color:#526174}
section{background:#fff;border:1px solid #dce2ea;border-radius:12px;padding:24px;margin:18px 0}
.intro{margin-bottom:24px}.runtime,.sectionTitle,.serviceHead{display:flex;justify-content:space-between;align-items:flex-start;gap:20px;flex-wrap:wrap}
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}button{font:inherit;font-weight:600;background:#174c86;color:white;border:1px solid #174c86;border-radius:7px;padding:9px 14px;cursor:pointer}
button.secondary{background:white;color:#24354b;border-color:#cbd5e1}button.danger{background:white;color:#a22d32;border-color:#e1b7b7}button:disabled{opacity:.5;cursor:wait}
label{display:block;font-weight:600;margin:12px 0}input,select{display:block;width:100%;padding:10px;border:1px solid #bdc8d6;border-radius:7px;font:inherit;color:#172334;margin-top:5px}
#registerForm fieldset{border:0;min-width:0;padding:0;margin:0}
.launchHeading,.launchRow{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:10px 0;flex-wrap:wrap}
.launchHeading{border-top:1px solid #e2e8f0;padding-top:12px}.launchRow input{flex:1 1 175px;min-width:0;margin:0}
.launchRow input[readonly]{background:#f3f5f8}.launchHeading button,.launchRow button{font-size:14px;padding:7px 12px}
label.check{display:flex;align-items:center;gap:10px}label.check input{width:auto;margin:0}details{margin:18px 0}summary{cursor:pointer}
.service{border-top:1px solid #e2e8f0;padding:18px 0}.service:last-child{padding-bottom:0}.serviceName{font-size:18px;font-weight:700}.status{font-size:13px;font-weight:600;color:#526174}
.url{font:13px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;margin:8px 0;color:#174c86}.route{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.route .url{flex:1}.local{color:#64748b;font-size:13px;overflow-wrap:anywhere}
#notice:not(:empty){background:#fff;border-left:3px solid #174c86;padding:12px 16px;color:#24354b}#notice.error{border-color:#b42318;color:#b42318}
.languageControl{display:flex;align-items:center;gap:8px;margin:0;font-size:13px}.languageControl select{margin:0;width:auto}#serviceCount{color:#64748b;font-size:14px;margin-left:5px}#issuedToken{font-family:monospace}
@media(max-width:640px){.brand span{display:none}main{padding:16px}section{padding:16px}header{padding:16px}}
"""
    _JS = """'use strict';
class TransportEditor {
    constructor(ui) {
        this.ui = ui;
        this.selector = ui.element('transport');
        this.arguments = ui.element('stdioArguments');
        this.environment = ui.element('stdioEnvironment');
        this.command = ui.element('stdioCommand');
        this.endpoint = ui.element('endpoint');
        this.secret = ui.element('upstreamSecretFile');
    }

    isManaged(service) {
        return service?.upstream_endpoint === 'stdio:@local';
    }

    selectTransport() {
        const local = this.selector.value === 'stdio';
        this.secret.disabled = this.selector.value !== 'http';
        this.secret.closest('label').hidden = this.secret.disabled;
        for (const [id, active] of [['httpFields', !local], ['stdioFields', local]]) {
            const fields = this.ui.element(id);
            fields.hidden = !active;
            fields.disabled = !active;
        }
    }

    input(label, value, secret = false) {
        const field = document.createElement('input');
        field.type = secret ? 'password' : 'text';
        field.autocomplete = secret ? 'new-password' : 'off';
        field.dataset.i18nPlaceholder = label;
        field.dataset.i18nAria = label;
        field.placeholder = this.ui.t(label);
        field.setAttribute('aria-label', field.placeholder);
        field.value = value;
        return field;
    }

    append(container, ...inputs) {
        const row = document.createElement('div');
        row.className = 'launchRow';
        const remove = this.ui.action(this.ui.t('removeRow'), () => row.remove());
        remove.type = 'button';
        remove.dataset.i18n = 'removeRow';
        row.append(...inputs, remove);
        container.append(row);
        return inputs[0];
    }

    addArgument(value = '') {
        return this.append(this.arguments, this.input('argumentValue', value));
    }

    addVariable(name = '') {
        const key = this.input('variableName', name);
        key.required = true;
        key.readOnly = Boolean(name);
        const value = this.input(name ? 'keepValue' : 'variableValue', '', true);
        return this.append(this.environment, key, value);
    }

    bind() {
        this.ui.bind('transport', 'change', () => this.selectTransport());
        this.ui.bind('addArgument', 'click', () => this.addArgument().focus());
        this.ui.bind('addVariable', 'click', () => this.addVariable().focus());
    }

    clear() {
        this.arguments.replaceChildren();
        this.environment.replaceChildren();
        this.command.value = '';
    }

    load(service, profile) {
        this.clear();
        const file = !profile && service?.upstream_endpoint.startsWith('stdio:');
        this.selector.querySelector('[value="file"]').hidden = !file;
        this.selector.value = profile ? 'stdio' : (file ? 'file' : 'http');
        this.selectTransport();
        if (!profile) {
            this.endpoint.value = service?.upstream_endpoint || '';
            return;
        }

        this.command.value = profile.command;
        for (const arg of profile.args) {
            this.addArgument(arg);
        }
        for (const name of profile.variables) {
            this.addVariable(name);
        }
    }

    values() {
        if (this.selector.value !== 'stdio') {
            return {endpoint: this.endpoint.value.trim(), upstreamSecretFile: this.secret.disabled ? '' : this.secret.value.trim()};
        }

        const args = Array.from(this.arguments.querySelectorAll('input'), field => field.value);
        const env = Object.create(null);
        for (const row of this.environment.children) {
            const [key, value] = row.querySelectorAll('input');
            if (Object.hasOwn(env, key.value)) {
                throw new Error(this.ui.t('duplicateVariable'));
            }
            env[key.value] = key.readOnly && !value.value ? null : value.value;
        }

        return {stdio: {command: this.command.value.trim(), args, env}};
    }
}

class ManagementUI {
    constructor() {
        this.key = sessionStorage.getItem('managementKey') || '';
        this.editing = null;
        this.issuedService = null;
        this.routeService = null;
        this.state = null;
        this.providers = [];
        this.localization = new ManagementLocalization();
        this.transport = new TransportEditor(this);
    }

    t(key, values) {
        return this.localization.translate(key, values);
    }

    element(id) {
        return document.getElementById(id);
    }

    async request(path, method = 'GET', data) {
        const headers = {Authorization: 'Bearer ' + this.key};
        const options = {method, headers, cache: 'no-store'};
        if (data !== undefined) {
            headers['Content-Type'] = 'application/json';
            options.body = JSON.stringify(data);
        }

        const response = await fetch('/api/' + path, options);
        if (response.status === 401) {
            this.clearIssuedToken();
            sessionStorage.removeItem('managementKey');
            this.key = '';
            this.element('login').hidden = false;
            this.element('dashboard').hidden = true;
            this.element('refresh').hidden = true;
            throw new Error(this.t('unlockError'));
        }

        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error ? this.t('errorDetail', {detail: result.error}) : this.t('requestFailed'));
        }
        return result;
    }

    notify(message, error = false) {
        const notice = this.element('notice');
        notice.textContent = message;
        notice.classList.toggle('error', error);
    }

    bind(id, event, action) {
        this.element(id).addEventListener(event, async (eventObject) => {
            eventObject.preventDefault();
            try {
                await action();
            } catch (error) {
                this.notify(error.message, true);
            }
        });
    }

    async refresh() {
        this.state = await this.request('state');
        if (!this.providers.length) {
            this.providers = await this.request('tunnel-providers');
            this.renderProviders();
        }
        sessionStorage.setItem('managementKey', this.key);
        this.element('login').hidden = true;
        this.element('dashboard').hidden = false;
        this.element('refresh').hidden = false;
        this.element('configuration').hidden = this.state.configured;
        this.element('gatewayOptions').hidden = this.state.configured;
        this.element('configuredView').hidden = !this.state.configured;
        this.renderState();
    }

    renderState() {
        if (!this.state || !this.state.configured) {
            return;
        }

        this.element('publicAddress').textContent = this.state.publicURL + this.t('localPort', {port: this.state.port});
        const installed = this.state.installed ? this.t('installed') : this.t('notInstalled');
        const listening = this.state.listening ? this.t('listening') : this.t('offline');
        this.element('gatewayStatus').textContent = installed + ' · ' + listening;
        this.element('uninstallService').disabled = !this.state.installed;
        this.element('installService').disabled = this.state.listening || this.state.installed;
        this.element('serviceCount').textContent = '(' + this.state.services.length + ')';
        this.element('oauthEnabled').disabled = !this.state.oauthConfigured;
        this.renderServices();
    }

    renderProviders() {
        this.element('tunnelSetup').hidden = !this.providers.length;
        const select = this.element('tunnelProvider');
        select.replaceChildren();
        for (const provider of this.providers) {
            const option = this.text('option', this.localization.providerText(provider, 'name'));
            option.value = provider.id;
            select.append(option);
        }

        this.renderProviderFields();
    }

    get provider() {
        return this.providers.find(provider => provider.id === this.element('tunnelProvider').value);
    }

    renderProviderFields() {
        const container = this.element('providerFields');
        container.replaceChildren();
        if (!this.provider) {
            return;
        }

        container.append(this.text('p', this.localization.providerText(this.provider, 'description')));
        if (this.provider.logPath) {
            const log = this.text('p', this.t('connectorLog') + ': ' + this.provider.logPath, 'local');
            container.append(log);
        }
        for (const field of this.provider.fields) {
            const label = this.text('label', this.localization.providerText(field, 'label'));
            const input = document.createElement('input');
            input.id = 'provider-' + field.id;
            input.type = field.type;
            input.required = field.required;
            input.placeholder = this.localization.providerText(field, 'placeholder');
            if (field.type !== 'password') {
                input.value = field.value || '';
            }
            input.autocomplete = 'off';
            label.append(input);
            container.append(label);
        }
    }

    gatewayOptions() {
        const data = {port: this.state.configured ? this.state.port : Number(this.element('gatewayPort').value)};
        for (const id of ['oauthIssuer', 'oauthIntrospectionURL', 'oauthClientID', 'oauthSecretFile']) {
            data[id] = this.element(id).value.trim();
        }
        return data;
    }

    async provisionTunnel() {
        const fields = {};
        for (const field of this.provider.fields) {
            const input = this.element('provider-' + field.id);
            fields[field.id] = input.value.trim();
            if (field.type === 'password') {
                input.value = '';
            }
        }

        const options = this.gatewayOptions();
        const button = this.element('provisionTunnel');
        button.disabled = true;
        this.notify(this.t('creating'));
        this.element('tunnelResult').textContent = this.t('creating');
        try {
            const result = await this.request('tunnel-providers/' + encodeURIComponent(this.provider.id) + '/deployment',
                                              'PUT', {fields, ...options});
            this.element('tunnelResult').textContent = result.publicURL + this.t('connectorConfigured');
            await this.refresh();

            if (this.element('startAfterProvision').checked && !this.state.installed && !this.state.listening) {
                await this.background('PUT');
            }

            this.notify(this.t('tunnelSaved'));
        } catch (error) {
            this.element('tunnelResult').textContent = '';
            throw error;
        } finally {
            button.disabled = false;
        }
    }

    text(tag, content, className) {
        const node = document.createElement(tag);
        node.textContent = content;
        if (className) {
            node.className = className;
        }
        return node;
    }

    action(label, callback, className = 'secondary') {
        const button = this.text('button', label, className);
        button.addEventListener('click', async () => {
            button.disabled = true;
            try {
                await callback();
            } catch (error) {
                this.notify(error.message, true);
            } finally {
                button.disabled = false;
            }
        });
        return button;
    }

    async copy(value) {
        await navigator.clipboard.writeText(value);
        this.notify(this.t('copied'));
    }

    routeActions(service) {
        if (service.upstream_endpoint.startsWith('stdio:')) {
            return [];
        }

        return [this.action(this.t('publishPath'), () => this.showRoutePublishing(service))];
    }

    renderServices() {
        const container = this.element('services');
        container.replaceChildren();
        if (!this.state.services.length) {
            container.append(this.text('p', this.t('emptyServices')));
            return;
        }

        for (const service of this.state.services) {
            const card = this.text('article', '', 'service');
            card.dataset.slug = service.name;
            const head = this.text('div', '', 'serviceHead');
            head.append(this.text('span', service.display_name, 'serviceName'),
                        this.text('span', (service.enabled ? this.t('enabled') : this.t('disabled')) +
                                  (service.oauth_enabled ? ' · OAuth' : ' · Bearer'), 'status'));
            const url = this.text('p', service.public_url, 'url');
            const endpoint = this.transport.isManaged(service)
                ? this.t('stdioChoice') : service.upstream_endpoint;
            const local = this.text('p', this.t('upstream', {endpoint}), 'local');
            const buttons = this.text('div', '', 'actions');
            const path = 'services/' + encodeURIComponent(service.name);
            buttons.append(this.action(this.t('copyURL'), () => this.copy(service.public_url)),
                           this.action(this.t('edit'), () => this.showRegistration(service)),
                           ...this.routeActions(service),
                           this.action(service.enabled ? this.t('disable') : this.t('enable'),
                                       () => this.change(path, 'PATCH', {enabled: !service.enabled})),
                           this.action(this.t('issueToken'), () => this.issueToken(service)),
                           this.action(this.t('revokeToken'), async () => {
                               if (confirm(this.t('confirmRevoke', {name: service.display_name}))) {
                                   await this.change(path + '/token', 'DELETE');
                                   this.clearTokenFor(service.name);
                               }
                           }),
                           this.action(this.t('unregister'), async () => {
                               if (confirm(this.t('confirmUnregister', {name: service.display_name}))) {
                                   await this.change(path, 'DELETE');
                                   this.clearTokenFor(service.name);
                               }
                           }, 'danger'));
            card.append(head, url, local, buttons, this.renderRoutes(service, path));
            container.append(card);
        }
    }

    renderRoutes(service, servicePath) {
        const routes = this.text('div', '', 'routes');
        for (const route of service.public_routes) {
            const row = this.text('div', '', 'route');
            row.dataset.path = route.path;
            const limit = route.requests_per_minute ? this.t('rateLimit', {count: route.requests_per_minute}) : '';
            const target = this.t('publicRoute', {url: route.public_url, upstream: route.upstream_path});
            row.append(this.text('p', target + limit, 'url'),
                       this.action(this.t('copyURL'), () => this.copy(route.public_url)),
                       this.action(this.t('unpublish'), async () => {
                           if (confirm(this.t('confirmUnpublish', {path: route.path}))) {
                               await this.change(servicePath + '/public-routes?path=' + encodeURIComponent(route.path),
                                                 'DELETE');
                           }
                       }, 'danger'));
            routes.append(row);
        }

        return routes;
    }

    showRoutePublishing(service) {
        this.routeService = service;
        this.element('routeForm').reset();
        this.element('routeService').textContent = service.display_name;
        this.element('routePanel').hidden = false;
        this.element('routePanel').scrollIntoView({block: 'nearest'});
    }

    async showRegistration(service = null) {
        const profile = this.transport.isManaged(service)
            ? await this.request('services/' + encodeURIComponent(service.name) + '/stdio') : null;
        this.editing = service;
        this.element('registerForm').reset();
        this.transport.load(service, profile);
        this.element('serviceName').readOnly = Boolean(service);
        this.element('displayName').value = service ? service.display_name : '';
        this.element('oauthEnabled').disabled = Boolean(service) || !this.state.oauthConfigured;
        this.element('registerTitle').textContent = service ? this.t('editMCP') : this.t('registerMCP');
        this.element('saveService').textContent = service ? this.t('saveChanges') : this.t('register');
        if (service) {
            this.element('serviceName').value = service.name;
            this.element('oauthEnabled').checked = service.oauth_enabled;
        }

        this.element('registerPanel').hidden = false;
        this.element('registerPanel').scrollIntoView({block: 'nearest'});
    }

    closeRegistration() {
        this.element('registerPanel').hidden = true;
        this.transport.clear();
    }

    async change(path, method, data) {
        this.notify(this.t('saving'));
        await this.request(path, method, data);
        await this.refresh();
        this.notify(this.t('saved'));
    }

    async issueToken(service) {
        if (!confirm(this.t('confirmIssue', {name: service.display_name}))) {
            return;
        }

        const result = await this.request('services/' + encodeURIComponent(service.name) + '/token', 'POST', {days: 90});
        this.clearIssuedToken();
        this.issuedService = service.name;
        this.element('issuedURL').value = service.public_url;
        this.element('issuedToken').value = result.token;
        this.element('tokenPanel').hidden = false;
        this.element('tokenPanel').scrollIntoView({block: 'nearest'});
    }

    get tokenFormats() {
        const token = this.element('issuedToken').value;
        const key = 'Authorization';
        const value = 'Bearer ' + token;

        return {copyToken: token, copyHeaderKey: key, copyHeaderValue: value, copyHeader: key + ': ' + value};
    }

    clearTokenFor(name) {
        if (this.issuedService === name) {
            this.clearIssuedToken();
        }
    }

    clearIssuedToken() {
        this.issuedService = null;

        for (const id of ['issuedURL', 'issuedToken']) {
            this.element(id).value = '';
        }

        this.element('tokenPanel').hidden = true;
    }

    async background(method) {
        if (method === 'DELETE' && !confirm(this.t('confirmRemove'))) {
            return;
        }

        this.element('installService').disabled = true;
        this.element('uninstallService').disabled = true;
        try {
            await this.change('background-service', method);
        } finally {
            this.element('uninstallService').disabled = !this.state.installed;
            this.element('installService').disabled = this.state.listening || this.state.installed;
        }
    }

    changeLanguage() {
        this.localization.select(this.element('languageSelect').value);
        const selected = this.element('tunnelProvider').value;
        const fields = this.provider ? this.provider.fields : [];
        const values = new Map(fields.map(field => [field.id, this.element('provider-' + field.id).value]));
        if (this.providers.length) {
            this.renderProviders();
            this.element('tunnelProvider').value = selected;
            this.renderProviderFields();
            for (const [id, value] of values) {
                this.element('provider-' + id).value = value;
            }
        }

        this.renderState();
        this.element('registerTitle').textContent = this.t(this.editing ? 'editMCP' : 'registerMCP');
        this.element('saveService').textContent = this.t(this.editing ? 'saveChanges' : 'register');
        this.element('notice').textContent = '';
        this.element('tunnelResult').textContent = '';
    }

    async start() {
        this.localization.apply();
        this.bind('languageSelect', 'change', () => this.changeLanguage());
        const fragment = location.hash.slice(1);
        if (fragment) {
            this.key = fragment;
            history.replaceState(null, '', '/');
        }

        this.bind('loginForm', 'submit', async () => {
            this.key = this.element('managementKey').value.trim();
            this.element('managementKey').value = '';
            await this.refresh();
        });
        this.bind('refresh', 'click', () => this.refresh());
        this.bind('tunnelProvider', 'change', () => this.renderProviderFields());
        this.bind('tunnelForm', 'submit', () => this.provisionTunnel());
        this.bind('configurationForm', 'submit', async () => {
            const data = {publicURL: this.element('publicURL').value.trim(), ...this.gatewayOptions()};
            await this.change('configuration', 'PUT', data);
        });
        this.transport.bind();
        this.bind('addService', 'click', () => this.showRegistration());
        this.bind('cancelService', 'click', () => this.closeRegistration());
        this.bind('registerForm', 'submit', async () => {
            const data = {name: this.element('serviceName').value.trim(),
                          displayName: this.element('displayName').value.trim(),
                          ...this.transport.values(),
                          oauth: this.element('oauthEnabled').checked};
            if (this.editing) {
                await this.change('services/' + encodeURIComponent(this.editing.name), 'PATCH', data);
            } else {
                await this.change('services', 'POST', data);
            }
            this.closeRegistration();
        });
        this.bind('cancelRoute', 'click', () => { this.element('routePanel').hidden = true; });
        this.bind('routeForm', 'submit', async () => {
            const limit = this.element('routeRequestsPerMinute').value;
            const data = {path: this.element('routePath').value.trim(),
                          upstreamPath: this.element('routeUpstreamPath').value.trim(),
                          requestsPerMinute: limit ? Number(limit) : null};
            await this.change('services/' + encodeURIComponent(this.routeService.name) + '/public-routes', 'PUT', data);
            this.element('routePanel').hidden = true;
        });
        this.bind('installService', 'click', () => this.background('PUT'));
        this.bind('uninstallService', 'click', () => this.background('DELETE'));
        this.bind('copyIssuedURL', 'click', () => this.copy(this.element('issuedURL').value));
        for (const button of ['copyToken', 'copyHeaderKey', 'copyHeaderValue', 'copyHeader']) {
            this.bind(button, 'click', () => this.copy(this.tokenFormats[button]));
        }
        this.bind('closeToken', 'click', () => this.clearIssuedToken());

        if (this.key) {
            try {
                await this.refresh();
            } catch (error) {
                this.notify(error.message, true);
            }
        }
    }
}
new ManagementUI().start();
"""
