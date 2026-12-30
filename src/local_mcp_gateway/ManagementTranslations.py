# SPDX-License-Identifier: Apache-2.0
import json

from aiohttp import web


class ManagementTranslations:
    @classmethod
    async def script(cls, request):
        return web.Response(text='const managementTranslations = ' + json.dumps(cls._CATALOG) + ';\n' + cls._SCRIPT,
                            content_type='application/javascript')

    _CATALOG = json.loads(r'''{
  "en": {
    "administration": "LOCAL ADMINISTRATION",
    "refresh": "Refresh",
    "unlockTitle": "Unlock management",
    "unlockHelp": "Open the installed Local MCP Gateway shortcut to unlock automatically, or enter the management key from your private data directory.",
    "managementKey": "Management key",
    "unlock": "Unlock",
    "overview": "Overview",
    "overviewHelp": "Manage remote access to MCP servers on this computer.",
    "gatewayOptions": "Gateway options",
    "gatewayPort": "Gateway port",
    "oauthProvider": "OAuth provider (optional)",
    "issuerURL": "Issuer URL",
    "introspectionURL": "Introspection URL",
    "clientID": "Client ID",
    "secretFile": "Client secret file",
    "publicTunnel": "Public tunnel",
    "tunnelHelp": "Create a stable HTTPS endpoint using an installed tunnel provider, or configure an existing endpoint below.",
    "tunnelProvider": "Tunnel provider",
    "autoStart": "Install and start the gateway automatically",
    "createTunnel": "Create tunnel & configure gateway",
    "existingEndpoint": "Use an existing HTTPS endpoint",
    "existingHelp": "Enter the HTTPS hostname configured for your tunnel. The gateway listens on a separate local port.",
    "cloudflareGuide": "Cloudflare provisioning guide",
    "publicURL": "Public HTTPS URL",
    "saveConfiguration": "Save configuration",
    "backgroundGateway": "Background gateway",
    "restartHelp": "Remove and reinstall an offline background service to restart it.",
    "installService": "Install & start service",
    "removeService": "Remove service",
    "registeredServers": "Registered MCP servers",
    "registeredHelp": "Each server has an independent URL and access credential.",
    "registerMCP": "Register MCP",
    "serviceName": "Service name",
    "transport": "Transport",
    "httpChoice": "HTTP · Existing endpoint",
    "stdioChoice": "stdio · Local program",
    "fileChoice": "stdio · Existing file",
    "executable": "Absolute executable path",
    "launchHelp": "Only launch trusted programs. The gateway runs them as your local user. Add each argument separately, without shell quotes.",
    "arguments": "Arguments",
    "addArgument": "Add argument",
    "argumentValue": "Argument",
    "environment": "Environment variables",
    "addVariable": "Add variable",
    "variableName": "Name",
    "variableValue": "Value",
    "keepValue": "Leave blank to keep the saved value",
    "variableHelp": "Values are stored in the local database without encryption. Remove a row to delete a variable. Use the program’s credential store for passwords.",
    "removeRow": "Remove",
    "duplicateVariable": "Variable names must be unique.",
    "localEndpoint": "Local MCP endpoint",
    "upstreamSecret": "Upstream bearer credential file (optional)",
    "upstreamPlaceholder": "Absolute path to local token file",
    "enableOAuth": "Enable OAuth (requires configured provider)",
    "register": "Register",
    "cancel": "Cancel",
    "remoteToken": "Remote bearer token",
    "tokenHelp": "Copy this credential now. Issuing a new token replaces the previous one.",
    "issuedToken": "Issued bearer token",
    "copyToken": "Copy token",
    "close": "Close",
    "unlockError": "Unlock management with the correct key.",
    "requestFailed": "Management request failed.",
    "localPort": " · local port {port}",
    "installed": "Background service installed",
    "notInstalled": "Background service not installed",
    "listening": "Local gateway port is listening",
    "offline": "Local gateway port is offline",
    "creating": "Creating or reconciling tunnel…",
    "connectorConfigured": " · Connector configured; verify public connectivity.",
    "tunnelSaved": "Tunnel and gateway configuration saved.",
    "copied": "Copied to clipboard.",
    "emptyServices": "No MCP servers registered yet. Register a running local MCP to get started.",
    "enabled": "Enabled",
    "disabled": "Disabled",
    "upstream": "Upstream: {endpoint}",
    "copyURL": "Copy URL",
    "edit": "Edit",
    "disable": "Disable",
    "enable": "Enable",
    "issueToken": "Issue token",
    "revokeToken": "Revoke token",
    "confirmRevoke": "Revoke the bearer token for {name}?",
    "unregister": "Unregister",
    "confirmUnregister": "Unregister {name}? Its name remains reserved.",
    "publishPath": "Publish API path",
    "publishPathHelp": "The gateway forwards this path to the service as the caller sent it, without the gateway credential. The service checks any credential it requires.",
    "publicPath": "Public path",
    "upstreamPath": "Service path (optional)",
    "requestsPerMinute": "Requests per minute (optional)",
    "publish": "Publish",
    "publicRoute": "Public: {url} → {upstream}",
    "rateLimit": " · {count}/min",
    "unpublish": "Unpublish",
    "confirmUnpublish": "Unpublish {path}?",
    "editMCP": "Edit MCP",
    "saveChanges": "Save changes",
    "saving": "Saving changes…",
    "saved": "Changes saved.",
    "confirmIssue": "Issue a new token for {name}? Any previous token will stop working.",
    "confirmRemove": "Remove the background gateway service? Remote MCP calls will stop.",
    "language": "Language",
    "errorDetail": "Operation failed: {detail}",
    "connectorLog": "Connector log",
    "connectorLogHelp": "Connector output is written to Connector.log in the provider's private data directory.",
    "displayName": "Display name",
    "displayNamePlaceholder": "Desktop intervention",
    "routeSlug": "URL slug (optional)",
    "routeSlugHelp": "Use 1–63 lowercase letters, digits or hyphens; begin and end with a letter or digit. Leave blank to generate a permanent route.",
    "copyHeaderKey": "Copy Header Key",
    "copyHeaderValue": "Copy Header Value",
    "copyHeader": "Copy full Header"
  },
  "zh-TW": {
    "administration": "本機管理",
    "refresh": "重新整理",
    "unlockTitle": "解鎖管理介面",
    "unlockHelp": "從已安裝的 Local MCP Gateway 捷徑開啟即可自動解鎖，或輸入私人資料目錄中的管理金鑰。",
    "managementKey": "管理金鑰",
    "unlock": "解鎖",
    "overview": "總覽",
    "overviewHelp": "管理此電腦上 MCP 伺服器的遠端存取。",
    "gatewayOptions": "閘道設定",
    "gatewayPort": "閘道連接埠",
    "oauthProvider": "OAuth 提供者（選填）",
    "issuerURL": "發行者網址",
    "introspectionURL": "Token 驗證網址",
    "clientID": "用戶端 ID",
    "secretFile": "用戶端密鑰檔案",
    "publicTunnel": "公開 Tunnel",
    "tunnelHelp": "透過已安裝的 Tunnel 提供者建立固定 HTTPS 網址，或在下方設定既有網址。",
    "tunnelProvider": "Tunnel 提供者",
    "autoStart": "自動安裝並啟動閘道",
    "createTunnel": "建立 Tunnel 並設定閘道",
    "existingEndpoint": "使用既有 HTTPS 網址",
    "existingHelp": "輸入 Tunnel 已設定的 HTTPS 主機名稱。閘道使用獨立的本機連接埠。",
    "cloudflareGuide": "Cloudflare 部署指南",
    "publicURL": "公開 HTTPS 網址",
    "saveConfiguration": "儲存設定",
    "backgroundGateway": "背景閘道服務",
    "restartHelp": "若背景服務離線，可移除並重新安裝以啟動。",
    "installService": "安裝並啟動服務",
    "removeService": "移除服務",
    "registeredServers": "已註冊的 MCP 伺服器",
    "registeredHelp": "每個伺服器都有獨立的網址與存取憑證。",
    "registerMCP": "註冊 MCP",
    "serviceName": "服務名稱",
    "transport": "連線方式",
    "httpChoice": "HTTP · 現有端點",
    "stdioChoice": "stdio · 本機程式",
    "fileChoice": "stdio · 既有設定檔",
    "executable": "執行檔完整路徑",
    "launchHelp": "請只使用信任的程式。Gateway 會以本機使用者身分執行。每個參數請分開填寫，不需加上引號。",
    "arguments": "啟動參數",
    "addArgument": "新增參數",
    "argumentValue": "參數",
    "environment": "環境變數",
    "addVariable": "新增變數",
    "variableName": "名稱",
    "variableValue": "值",
    "keepValue": "留空保留原值",
    "variableHelp": "變數值會以明文儲存在本機資料庫。移除該列即可刪除變數。密碼請使用程式本身的憑證管理功能。",
    "removeRow": "移除",
    "duplicateVariable": "環境變數名稱不可重複。",
    "localEndpoint": "本機 MCP 網址",
    "upstreamSecret": "上游 Bearer 憑證檔案（選填）",
    "upstreamPlaceholder": "本機 Token 檔案的絕對路徑",
    "enableOAuth": "啟用 OAuth（需要已設定的提供者）",
    "register": "註冊",
    "cancel": "取消",
    "remoteToken": "遠端 Bearer Token",
    "tokenHelp": "請立即複製此憑證。發放新 Token 將取代舊 Token。",
    "issuedToken": "已發放的 Bearer Token",
    "copyToken": "複製 Token",
    "close": "關閉",
    "unlockError": "請使用正確的金鑰解鎖管理介面。",
    "requestFailed": "管理操作失敗。",
    "localPort": " · 本機連接埠 {port}",
    "installed": "背景服務已安裝",
    "notInstalled": "背景服務未安裝",
    "listening": "本機閘道連接埠正在監聽",
    "offline": "本機閘道連接埠離線",
    "creating": "正在建立或更新 Tunnel…",
    "connectorConfigured": " · 連接器已設定；請驗證公開連線。",
    "tunnelSaved": "Tunnel 與閘道設定已儲存。",
    "copied": "已複製到剪貼簿。",
    "emptyServices": "尚未註冊 MCP 伺服器。請先啟動並註冊一個本機 MCP。",
    "enabled": "已啟用",
    "disabled": "已停用",
    "upstream": "上游：{endpoint}",
    "copyURL": "複製網址",
    "edit": "編輯",
    "disable": "停用",
    "enable": "啟用",
    "issueToken": "發放 Token",
    "revokeToken": "撤銷 Token",
    "confirmRevoke": "撤銷 {name} 的 Bearer Token？",
    "unregister": "取消註冊",
    "confirmUnregister": "取消註冊 {name}？服務名稱將保留。",
    "publishPath": "公開 API 路徑",
    "publishPathHelp": "閘道會把這個路徑的請求原樣轉發給服務，不需要也不附加閘道憑證；服務需要的憑證由服務自己檢查。",
    "publicPath": "公開路徑",
    "upstreamPath": "服務路徑（選填）",
    "requestsPerMinute": "每分鐘請求上限（選填）",
    "publish": "公開",
    "publicRoute": "公開：{url} → {upstream}",
    "rateLimit": " · 每分鐘 {count} 次",
    "unpublish": "取消公開",
    "confirmUnpublish": "取消公開 {path}？",
    "editMCP": "編輯 MCP",
    "saveChanges": "儲存變更",
    "saving": "正在儲存變更…",
    "saved": "變更已儲存。",
    "confirmIssue": "為 {name} 發放新 Token？舊 Token 將失效。",
    "confirmRemove": "移除背景閘道服務？遠端 MCP 呼叫將停止。",
    "language": "語言",
    "errorDetail": "操作失敗：{detail}",
    "connectorLog": "連接器日誌",
    "connectorLogHelp": "連接器輸出會寫入外掛私人資料目錄中的 Connector.log。",
    "displayName": "顯示名稱",
    "displayNamePlaceholder": "本機干擾",
    "routeSlug": "URL 識別碼（選填）",
    "routeSlugHelp": "使用 1–63 個小寫英文字母、數字或連字號，開頭及結尾須為字母或數字。留空自動產生固定網址。",
    "copyHeaderKey": "複製 Header Key",
    "copyHeaderValue": "複製 Header Value",
    "copyHeader": "複製完整 Header"
  },
  "zh-CN": {
    "administration": "本地管理",
    "refresh": "刷新",
    "unlockTitle": "解锁管理界面",
    "unlockHelp": "通过已安装的 Local MCP Gateway 快捷方式打开即可自动解锁，或输入私有数据目录中的管理密钥。",
    "managementKey": "管理密钥",
    "unlock": "解锁",
    "overview": "概览",
    "overviewHelp": "管理此计算机上 MCP 服务器的远程访问。",
    "gatewayOptions": "网关设置",
    "gatewayPort": "网关端口",
    "oauthProvider": "OAuth 提供方（可选）",
    "issuerURL": "签发方网址",
    "introspectionURL": "令牌验证网址",
    "clientID": "客户端 ID",
    "secretFile": "客户端密钥文件",
    "publicTunnel": "公共 Tunnel",
    "tunnelHelp": "通过已安装的 Tunnel 提供方创建固定 HTTPS 地址，或在下方配置现有地址。",
    "tunnelProvider": "Tunnel 提供方",
    "autoStart": "自动安装并启动网关",
    "createTunnel": "创建 Tunnel 并配置网关",
    "existingEndpoint": "使用现有 HTTPS 地址",
    "existingHelp": "输入 Tunnel 已配置的 HTTPS 主机名。网关使用独立的本地端口。",
    "cloudflareGuide": "Cloudflare 部署指南",
    "publicURL": "公共 HTTPS 地址",
    "saveConfiguration": "保存配置",
    "backgroundGateway": "后台网关服务",
    "restartHelp": "若后台服务离线，可移除并重新安装以启动。",
    "installService": "安装并启动服务",
    "removeService": "移除服务",
    "registeredServers": "已注册的 MCP 服务器",
    "registeredHelp": "每个服务器都有独立的地址和访问凭据。",
    "registerMCP": "注册 MCP",
    "serviceName": "服务名称",
    "transport": "连接方式",
    "httpChoice": "HTTP · 现有端点",
    "stdioChoice": "stdio · 本地程序",
    "fileChoice": "stdio · 现有配置文件",
    "executable": "可执行文件完整路径",
    "launchHelp": "请只使用可信程序。Gateway 会以本地用户身份运行。每个参数请分开填写，无需添加引号。",
    "arguments": "启动参数",
    "addArgument": "添加参数",
    "argumentValue": "参数",
    "environment": "环境变量",
    "addVariable": "添加变量",
    "variableName": "名称",
    "variableValue": "值",
    "keepValue": "留空保留原值",
    "variableHelp": "变量值将以明文保存在本地数据库。移除该行即可删除变量。密码请使用程序自身的凭据管理功能。",
    "removeRow": "移除",
    "duplicateVariable": "环境变量名称不能重复。",
    "localEndpoint": "本地 MCP 地址",
    "upstreamSecret": "上游 Bearer 凭据文件（可选）",
    "upstreamPlaceholder": "本地 Token 文件的绝对路径",
    "enableOAuth": "启用 OAuth（需要已配置的提供方）",
    "register": "注册",
    "cancel": "取消",
    "remoteToken": "远程 Bearer Token",
    "tokenHelp": "请立即复制此凭据。签发新 Token 将替换旧 Token。",
    "issuedToken": "已签发的 Bearer Token",
    "copyToken": "复制 Token",
    "close": "关闭",
    "unlockError": "请使用正确的密钥解锁管理界面。",
    "requestFailed": "管理操作失败。",
    "localPort": " · 本地端口 {port}",
    "installed": "后台服务已安装",
    "notInstalled": "后台服务未安装",
    "listening": "本地网关端口正在监听",
    "offline": "本地网关端口离线",
    "creating": "正在创建或更新 Tunnel…",
    "connectorConfigured": " · 连接器已配置；请验证公共连接。",
    "tunnelSaved": "Tunnel 与网关配置已保存。",
    "copied": "已复制到剪贴板。",
    "emptyServices": "尚未注册 MCP 服务器。请先启动并注册一个本地 MCP。",
    "enabled": "已启用",
    "disabled": "已停用",
    "upstream": "上游：{endpoint}",
    "copyURL": "复制地址",
    "edit": "编辑",
    "disable": "停用",
    "enable": "启用",
    "issueToken": "签发 Token",
    "revokeToken": "撤销 Token",
    "confirmRevoke": "撤销 {name} 的 Bearer Token？",
    "unregister": "取消注册",
    "confirmUnregister": "取消注册 {name}？服务名称将保留。",
    "publishPath": "公开 API 路径",
    "publishPathHelp": "网关会把这个路径的请求原样转发给服务，不需要也不附加网关凭据；服务需要的凭据由服务自己检查。",
    "publicPath": "公开路径",
    "upstreamPath": "服务路径（可选）",
    "requestsPerMinute": "每分钟请求上限（可选）",
    "publish": "公开",
    "publicRoute": "公开：{url} → {upstream}",
    "rateLimit": " · 每分钟 {count} 次",
    "unpublish": "取消公开",
    "confirmUnpublish": "取消公开 {path}？",
    "editMCP": "编辑 MCP",
    "saveChanges": "保存更改",
    "saving": "正在保存更改…",
    "saved": "更改已保存。",
    "confirmIssue": "为 {name} 签发新 Token？旧 Token 将失效。",
    "confirmRemove": "移除后台网关服务？远程 MCP 调用将停止。",
    "language": "语言",
    "errorDetail": "操作失败：{detail}",
    "connectorLog": "连接器日志",
    "connectorLogHelp": "连接器输出写入插件私有数据目录中的 Connector.log。",
    "displayName": "显示名称",
    "displayNamePlaceholder": "本地干预",
    "routeSlug": "URL 标识符（可选）",
    "routeSlugHelp": "使用 1–63 个小写英文字母、数字或连字符，开头和结尾须为字母或数字。留空自动生成固定地址。",
    "copyHeaderKey": "复制 Header Key",
    "copyHeaderValue": "复制 Header Value",
    "copyHeader": "复制完整 Header"
  }
}''')
    _SCRIPT = r"""class ManagementLocalization {
    constructor() {
        this.language = localStorage.getItem('managementLanguage') || this.detectLanguage(navigator.languages);
        if (!managementTranslations[this.language]) {
            this.language = 'en';
        }
    }

    detectLanguage(languages) {
        for (const language of languages) {
            const tag = language.toLowerCase();
            if (tag.startsWith('zh')) {
                return /(?:^|-)hant(?:-|$)|-(tw|hk|mo)(?:-|$)/.test(tag) ? 'zh-TW' : 'zh-CN';
            }
            if (tag === 'en' || tag.startsWith('en-')) {
                return 'en';
            }
        }
        return 'en';
    }

    translate(key, values = {}) {
        const template = managementTranslations[this.language][key] || managementTranslations.en[key];
        if (template === undefined) {
            throw new Error('Unknown translation key: ' + key);
        }
        let result = template;
        for (const [name, value] of Object.entries(values)) {
            result = result.replaceAll('{' + name + '}', () => String(value));
        }

        return result;
    }

    providerText(descriptor, property) {
        return descriptor.translations?.[this.language]?.[property] || descriptor[property] || '';
    }

    apply(language = this.language) {
        if (!managementTranslations[language]) {
            return;
        }
        this.language = language;
        document.documentElement.lang = language;
        document.getElementById('languageSelect').value = language;

        for (const element of document.querySelectorAll('[data-i18n]')) {
            element.textContent = this.translate(element.dataset.i18n);
        }
        for (const element of document.querySelectorAll('[data-i18n-placeholder]')) {
            element.placeholder = this.translate(element.dataset.i18nPlaceholder);
        }
        for (const element of document.querySelectorAll('[data-i18n-aria]')) {
            element.setAttribute('aria-label', this.translate(element.dataset.i18nAria));
        }
    }

    select(language) {
        this.apply(language);
        localStorage.setItem('managementLanguage', this.language);
    }
}
"""
