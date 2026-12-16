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
<script defer src="/assets/management.js"></script>
</head>
<body>
<header><div class="brand">Local MCP Gateway <span>LOCAL ADMINISTRATION</span></div>
<button id="refresh" class="secondary" hidden>Refresh</button></header>
<main>
<section id="login"><h1>Unlock management</h1>
<p>Open the installed Local MCP Gateway shortcut to unlock automatically, or enter the management key from your private data directory.</p>
<form id="loginForm"><label>Management key<input id="managementKey" type="password" required autocomplete="off"></label>
<button>Unlock</button></form></section>
<p id="notice" role="status" aria-live="polite"></p>
<div id="dashboard" hidden>
<div class="intro"><h1>Overview</h1><p>Manage remote access to MCP servers on this computer.</p></div>
<section id="gatewayOptions" hidden><h2>Gateway options</h2><label>Gateway port<input id="gatewayPort" type="number" min="1" max="65535" value="9000" required></label>
<details><summary>OAuth provider (optional)</summary>
<label>Issuer URL<input id="oauthIssuer" type="url"></label>
<label>Introspection URL<input id="oauthIntrospectionURL" type="url"></label>
<label>Client ID<input id="oauthClientID"></label>
<label>Client secret file<input id="oauthSecretFile"></label></details></section>
<section id="tunnelSetup" hidden><h2>Public tunnel</h2><p>Create a stable HTTPS endpoint using an installed tunnel provider, or configure an existing endpoint below.</p>
<form id="tunnelForm"><label>Tunnel provider<select id="tunnelProvider"></select></label>
<div id="providerFields"></div>
<label class="check"><input id="startAfterProvision" type="checkbox" checked> Install and start the gateway automatically</label>
<button id="provisionTunnel">Create tunnel &amp; configure gateway</button></form>
<p id="tunnelResult" role="status"></p></section>
<section id="configuration"><h2>Use an existing HTTPS endpoint</h2><p>Enter the HTTPS hostname configured for your tunnel. The gateway listens on a separate local port. <a href="https://github.com/company-notes/local-mcp-gateway/blob/main/docs/CloudflareProvisioning.md" target="_blank" rel="noopener noreferrer">Cloudflare provisioning guide</a></p>
<form id="configurationForm">
<label>Public HTTPS URL<input id="publicURL" type="url" placeholder="https://mcp-device.example.com" required></label>

<button>Save configuration</button></form></section>
<div id="configuredView" hidden>
<section class="runtime"><div><h2>Background gateway</h2><p id="publicAddress"></p><p id="gatewayStatus"></p><p>Remove and reinstall an offline background service to restart it.</p></div>
<div class="actions"><button id="installService">Install &amp; start service</button>
<button id="uninstallService" class="secondary">Remove service</button></div></section>
<section><div class="sectionTitle"><div><h2>Registered MCP servers <span id="serviceCount"></span></h2><p>Each server has an independent URL and access credential.</p></div>
<button id="addService">Register MCP</button></div>
<div id="services"></div></section>
<section id="registerPanel" hidden><h2 id="registerTitle">Register MCP</h2>
<form id="registerForm"><label>Service name<input id="serviceName" required maxlength="63" placeholder="desktop"></label>
<label>Local MCP endpoint<input id="endpoint" type="url" required placeholder="http://127.0.0.1:8765/mcp/"></label>
<label>Upstream bearer credential file (optional)<input id="upstreamSecretFile" placeholder="Absolute path to local token file"></label>
<label class="check"><input id="oauthEnabled" type="checkbox"> Enable OAuth (requires configured provider)</label>
<div class="actions"><button id="saveService">Register</button><button id="cancelService" type="button" class="secondary">Cancel</button></div></form></section>
<section id="tokenPanel" hidden><h2>Remote bearer token</h2><p>Copy this credential now. Issuing a new token replaces the previous one.</p>
<input id="issuedToken" readonly aria-label="Issued bearer token"><div class="actions"><button id="copyToken">Copy token</button>
<button id="closeToken" class="secondary">Close</button></div></section>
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
label.check{display:flex;align-items:center;gap:10px}label.check input{width:auto;margin:0}details{margin:18px 0}summary{cursor:pointer}
.service{border-top:1px solid #e2e8f0;padding:18px 0}.service:last-child{padding-bottom:0}.serviceName{font-size:18px;font-weight:700}.status{font-size:13px;font-weight:600;color:#526174}
.url{font:13px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;margin:8px 0;color:#174c86}.local{color:#64748b;font-size:13px;overflow-wrap:anywhere}
#notice:not(:empty){background:#fff;border-left:3px solid #174c86;padding:12px 16px;color:#24354b}#notice.error{border-color:#b42318;color:#b42318}
#serviceCount{color:#64748b;font-size:14px;margin-left:5px}#issuedToken{font-family:monospace;margin-bottom:14px}
@media(max-width:640px){.brand span{display:none}main{padding:16px}section{padding:16px}header{padding:16px}}
"""
    _JS = """'use strict';
class ManagementUI {
    constructor() {
        this.key = sessionStorage.getItem('managementKey') || '';
        this.editing = null;
        this.state = null;
        this.providers = [];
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
            sessionStorage.removeItem('managementKey');
            this.key = '';
            this.element('login').hidden = false;
            this.element('dashboard').hidden = true;
            this.element('refresh').hidden = true;
            throw new Error('Unlock management with the correct key.');
        }

        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Management request failed.');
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
        if (!this.state.configured) {
            return;
        }

        this.element('publicAddress').textContent = this.state.publicURL + ' · local port ' + this.state.port;
        const installed = this.state.installed ? 'Background service installed' : 'Background service not installed';
        const listening = this.state.listening ? 'Local gateway port is listening' : 'Local gateway port is offline';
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
            const option = this.text('option', provider.name);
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

        container.append(this.text('p', this.provider.description));
        for (const field of this.provider.fields) {
            const label = this.text('label', field.label);
            const input = document.createElement('input');
            input.id = 'provider-' + field.id;
            input.type = field.type;
            input.required = field.required;
            input.placeholder = field.placeholder || '';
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
        this.notify('Creating or reconciling tunnel…');
        this.element('tunnelResult').textContent = 'Creating or reconciling tunnel…';
        try {
            const result = await this.request('tunnel-providers/' + encodeURIComponent(this.provider.id) + '/deployment',
                                              'PUT', {fields, ...options});
            this.element('tunnelResult').textContent = result.publicURL + ' · Connector configured; verify public connectivity.';
            await this.refresh();

            if (this.element('startAfterProvision').checked && !this.state.installed && !this.state.listening) {
                await this.background('PUT');
            }

            this.notify('Tunnel and gateway configuration saved.');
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
        this.notify('Copied to clipboard.');
    }

    renderServices() {
        const container = this.element('services');
        container.replaceChildren();
        if (!this.state.services.length) {
            container.append(this.text('p', 'No MCP servers registered yet. Register a running local MCP to get started.'));
            return;
        }

        for (const service of this.state.services) {
            const card = this.text('article', '', 'service');
            const head = this.text('div', '', 'serviceHead');
            head.append(this.text('span', service.name, 'serviceName'),
                        this.text('span', (service.enabled ? 'Enabled' : 'Disabled') +
                                  (service.oauth_enabled ? ' · OAuth' : ' · Bearer'), 'status'));
            const url = this.text('p', service.public_url, 'url');
            const local = this.text('p', 'Upstream: ' + service.upstream_endpoint, 'local');
            const buttons = this.text('div', '', 'actions');
            const path = 'services/' + encodeURIComponent(service.name);
            buttons.append(this.action('Copy URL', () => this.copy(service.public_url)),
                           this.action('Edit', () => this.showRegistration(service)),
                           this.action(service.enabled ? 'Disable' : 'Enable',
                                       () => this.change(path, 'PATCH', {enabled: !service.enabled})),
                           this.action('Issue token', () => this.issueToken(service)),
                           this.action('Revoke token', async () => {
                               if (confirm('Revoke the bearer token for ' + service.name + '?')) {
                                   await this.change(path + '/token', 'DELETE');
                               }
                           }),
                           this.action('Unregister', async () => {
                               if (confirm('Unregister ' + service.name + '? Its name remains reserved.')) {
                                   await this.change(path, 'DELETE');
                               }
                           }, 'danger'));
            card.append(head, url, local, buttons);
            container.append(card);
        }
    }

    showRegistration(service = null) {
        this.editing = service;
        this.element('registerForm').reset();
        this.element('serviceName').readOnly = Boolean(service);
        this.element('oauthEnabled').disabled = Boolean(service) || !this.state.oauthConfigured;
        this.element('registerTitle').textContent = service ? 'Edit MCP' : 'Register MCP';
        this.element('saveService').textContent = service ? 'Save changes' : 'Register';
        if (service) {
            this.element('serviceName').value = service.name;
            this.element('endpoint').value = service.upstream_endpoint;
            this.element('oauthEnabled').checked = service.oauth_enabled;
        }

        this.element('registerPanel').hidden = false;
        this.element('registerPanel').scrollIntoView({block: 'nearest'});
    }

    async change(path, method, data) {
        this.notify('Saving changes…');
        await this.request(path, method, data);
        await this.refresh();
        this.notify('Changes saved.');
    }

    async issueToken(service) {
        if (!confirm('Issue a new token for ' + service.name + '? Any previous token will stop working.')) {
            return;
        }

        const result = await this.request('services/' + encodeURIComponent(service.name) + '/token', 'POST', {days: 90});
        this.element('issuedToken').value = result.token;
        this.element('tokenPanel').hidden = false;
        this.element('tokenPanel').scrollIntoView({block: 'nearest'});
    }

    async background(method) {
        if (method === 'DELETE' && !confirm('Remove the background gateway service? Remote MCP calls will stop.')) {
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

    async start() {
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
        this.bind('addService', 'click', () => this.showRegistration());
        this.bind('cancelService', 'click', () => { this.element('registerPanel').hidden = true; });
        this.bind('registerForm', 'submit', async () => {
            const data = {name: this.element('serviceName').value.trim(),
                          endpoint: this.element('endpoint').value.trim(),
                          upstreamSecretFile: this.element('upstreamSecretFile').value.trim(),
                          oauth: this.element('oauthEnabled').checked};
            if (this.editing) {
                await this.change('services/' + encodeURIComponent(this.editing.name), 'PATCH', data);
            } else {
                await this.change('services', 'POST', data);
            }
            this.element('registerPanel').hidden = true;
        });
        this.bind('installService', 'click', () => this.background('PUT'));
        this.bind('uninstallService', 'click', () => this.background('DELETE'));
        this.bind('copyToken', 'click', () => this.copy(this.element('issuedToken').value));
        this.bind('closeToken', 'click', () => {
            this.element('issuedToken').value = '';
            this.element('tokenPanel').hidden = true;
        });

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
