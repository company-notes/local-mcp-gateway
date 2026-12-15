# 認證、授權與安全邊界

本文件定義 [整體架構](README.md) 中 Gateway、授權伺服器及本機服務間的信任契約。公開 MCP 可控制客戶電腦，因此安全要求與一般內部 API 同等重要。

## 1. 三種獨立身份

| 身份 | 責任與憑證 |
|---|---|
| Tunnel Connector（連接器） | 以裝置專屬 Cloudflare Tunnel Token 建立連線。這個 Token 只用於連接 Cloudflare。 |
| 遠端 MCP Client | 使用 OAuth 發放的 Access Token，或管理者發放的服務專屬 Bearer Token，呼叫獲授權的 MCP。 |
| 本機管理者 | 透過受 OS 權限保護的 IPC 執行 Registry 管理、授權配置及憑證操作。 |

每種身份有各自的權限與撤銷機制。Tunnel Token 無法替代 MCP Access Token；知道公開網址也不構成操作授權。

## 2. OAuth 與 Bearer 的共用模型

OAuth 授權伺服器（Authorization Server）負責使用者登入、授權同意和 Token 發放；Gateway 作為 Resource Server（受保護資源伺服器），負責驗證 Access Token 並執行服務級存取政策。

標準架構由共用的雲端 OAuth 授權服務提供身份驗證與 Token 發放。選用成熟的 OAuth/OIDC 實作或既有身份服務，配置完成後由所有 Gateway 共用。OIDC（OpenID Connect）是在 OAuth 之上提供身份資訊的標準。Gateway 驗證 API Access Token，而不是將 ID Token 當成 API 存取憑證。具體身份提供者在實作時選定，須通過本文件的協定及隔離驗收。

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant G as Gateway / Resource Server
    participant A as 共用 Authorization Server
    participant U as 使用者
    C->>G: 請求服務 Endpoint
    G-->>C: 401 + WWW-Authenticate
    C->>G: 讀取 Protected Resource Metadata
    G-->>C: canonical resource + authorization server
    C->>A: 發現授權設定及註冊 Client
    C->>A: Authorization Code + PKCE / resource
    A->>U: 登入及核准服務存取
    U-->>A: 授權
    A-->>C: Authorization Code
    C->>A: Code + verifier 換取 Token
    A-->>C: Access Token / 適用的 Refresh Token
    C->>G: Authorization: Bearer ACCESS_TOKEN
    G->>G: 驗證 Token 和服務權限
    G-->>C: 代理 MCP 回應
```

PKCE（Proof Key for Code Exchange）透過一次性驗證值保護授權碼交換。Protected Resource Metadata 是公開的 JSON 文件，告知 MCP Client 哪個授權伺服器保護目前服務。

### OAuth 實作契約

- 遵循 MCP Authorization 規格與 OAuth 2.1；支援目標 AI Client 所需的 Client 註冊方式（預先註冊、Client ID Metadata Documents 或 Dynamic Client Registration，依實際相容性驗收）。
- 未授權請求回傳 HTTP 401，`WWW-Authenticate: Bearer resource_metadata="..."` 指向該服務的 RFC 9728 Protected Resource Metadata。以 `https://mcp-pc01.example.com/android/mcp` 為例，路徑式 metadata 為 `https://mcp-pc01.example.com/.well-known/oauth-protected-resource/android/mcp`。公開 metadata 只包含協定探索需要的資訊。
- Metadata 使用配置中的 canonical resource URL（唯一標準公開網址），列出可信任的 Authorization Server；授權服務提供 RFC 8414 或 OIDC discovery metadata。
- Authorization Code Flow 使用 PKCE S256、嚴格驗證 redirect URI、state，按 MCP 規格傳遞 resource 參數。Access Token 與指定資源綁定。
- Gateway 按發行者規格驗證簽章或使用 introspection（向授權伺服器查詢 Token 狀態），檢查 issuer、audience/resource、有效期限、scope、使用者及裝置與 Service ID 權限。金鑰更新、撤銷及快取期限須配合身份服務策略。
- 授權服務透過受驗證的管理流程獲得可授權的公開資源與客戶權限；本機 Port 留在 Local Registry。新增服務時同步必要的授權記錄，完成後才啟用遠端授權。撤銷與刪除的效果須涵蓋既有授權。
- 需要互動登入的 AI Client 使用 OAuth。程式化 Client 可使用管理者發放的高熵、服務專屬 Bearer Token，支援期限、輪替及撤銷。靜態 Token 僅以安全雜湊儲存，憑證只在發放時顯示一次。

OAuth Token 與靜態 Bearer Token 最終解析為相同的授權資訊（principal、device、service_id、scope、expiry）。所有業務請求共用同一授權檢查。授權單位預設為單一 MCP 服務；需要 Tool 層級權限或本機操作確認的服務由業務 MCP 執行，確保有副作用的操作得到適當控制。

## 3. 本機信任邊界

```mermaid
flowchart LR
    Internet["遠端 Client"] -->|HTTPS + Access Token| Gateway
    subgraph Local["受管理的客戶電腦"]
        Gateway["Gateway 公開資料入口<br/>僅綁定 loopback"]
        Admin["本機管理者"]
        IPC["受 OS 權限保護的 IPC"]
        R[("Registry")]
        MCP["Local MCP<br/>loopback / 權限隔離"]
        Admin --> IPC --> R
        R --> Gateway
        Gateway -->|已授權的請求| MCP
    end
```

- Gateway 與 Local MCP 預設綁定 loopback（127.0.0.1 或 ::1）。Cloudflare Ingress 只指向 Gateway；管理 IPC 永遠獨立於公開 HTTP Router。
- Loopback 只能隔離外部網路，無法防止不可信本機程序。具備高權限操作的 MCP 應使用 OS 帳號／程序隔離、本機專屬上游憑證或受權限保護的傳輸，並在業務層做必要的操作確認。Gateway 與 MCP 以最小權限執行。
- Registry 只接受明確登記的本機 HTTP Endpoint；解析並驗證 scheme、host、port、path，使用 loopback allowlist，防止任意目標轉發、SSRF（伺服器端請求偽造）、DNS rebinding（利用 DNS 變更跨越本機安全邊界）、路徑穿越及跨服務路由。
- Gateway 根據配置的公開 Hostname 驗證 Host 與 Origin；Origin 存在且不可信時拒絕。上游 Host 依登記的本機服務設定重建；Origin 驗證在 Gateway 和上游保持有效，禁止用關閉驗證解決相容性問題。
- Gateway 消費外部 Access Token；不直接轉交給業務 MCP。需要上游身份驗證的服務使用單獨配置的 upstream credential，避免 Token passthrough（將原本發給 Gateway 的憑證轉送給另一資源）。
- 清理客戶端偽造的代理身份標頭，依受信任代理邊界建立必要標頭。所有未列入 Registry 或系統允許清單的 HTTP 路徑預設拒絕。
- 服務名稱、URL、Session ID 及本機 Port 都是識別或路由資訊；它們不是身份憑證。

## 4. 稽核與撤銷

記錄時間、裝置與服務 ID、呼叫者識別、請求結果、耗時、流量及 request ID。預設不記錄 Authorization、Cookie、完整 Tool payload、Screenshot 或秘密內容。記錄保留期限由客戶的服務政策管理。

服務停用立即阻止新的請求，依安全策略終止既有串流；撤銷 Token 或裝置時使既有授權失效。所有部署提供可操作的撤銷與停用流程，見 [部署與維運](deployment.md)。

## 5. 規格參考

- [MCP Authorization（2025-11-25 基線）](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP Security Best Practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- [RFC 9728: OAuth Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728)
- [RFC 8707: Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707)
