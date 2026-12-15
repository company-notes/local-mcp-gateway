# Local MCP Gateway：專案目的與整體架構

## 1. 專案要解決什麼問題

MCP（Model Context Protocol，模型上下文協定）讓 AI 應用程式以標準方式發現和呼叫外部工具、讀取資源。例如，在電腦上開發一個 MCP Server（提供 MCP 功能的服務程序），就可以將操作 Android 裝置、查詢內部系統或操作本機應用程式的能力提供給 AI。

本機 AI 可以直接連線至同一台電腦的服務；ChatGPT、Claude 等雲端 AI 則需要可從網際網路到達的 HTTPS MCP Endpoint（服務網址）。客戶電腦通常位於 NAT（網路位址轉換）或防火牆後，直接公開本機 Port 需要處理網路、固定網址和存取安全。每個 MCP 重複實作這些功能，會增加開發及維護成本。

Local MCP Gateway 將這些共用工作集中於每台客戶電腦上的一個常駐服務，讓 MCP 開發者專注於自己的工具與業務邏輯。

專案定位是既有服務及客戶部署的附加基礎設施。成功標準是節省整合、交付及長期維護成本；公開獲客、Tunnel 銷售、訂閱收費等屬於本專案範圍之外。

## 2. 整體架構

```mermaid
flowchart TB
    AI["雲端 AI / MCP Client"]
    AS["共用 OAuth 授權伺服器<br/>客戶身份、授權、Token"]
    EDGE["Cloudflare Edge<br/>固定 HTTPS 網址"]
    subgraph Device["一台客戶電腦"]
        CF["cloudflared<br/>常駐 Tunnel 連接器"]
        GW["Local MCP Gateway<br/>身份驗證、授權、限流、HTTP 路由"]
        REG[("Local Registry<br/>持久服務註冊資料")]
        CLI["本機 CLI / 受保護 IPC"]
        M1["Android MCP :3001"]
        M2["內部系統 MCP :3002"]
        M3["其他 MCP :3003"]
        CF --> GW
        CLI --> REG
        REG --> GW
        GW --> M1
        GW --> M2
        GW --> M3
    end
    AI <-->|OAuth 授權流程| AS
    AI -->|HTTPS / Bearer| EDGE
    CF -->|主動建立加密連線| EDGE
    EDGE -->|經既有 Tunnel 轉發| CF
    GW -.->|驗證 Token / 查詢金鑰| AS
```

### 元件與責任

| 元件 | 定義及責任 |
|---|---|
| MCP Client | 發起 MCP 請求的 AI 應用程式或自動化程式。 |
| Local MCP Server | 運行於客戶電腦的業務服務，例如控制 Android 或查詢內部系統。 |
| Gateway（閘道） | 常駐的本機 HTTP Reverse Proxy（反向代理，替外部請求選擇並呼叫本機服務），集中處理認證、授權、限流及轉發。 |
| Local Registry（本機註冊表） | 記錄每個服務的固定名稱、本機 Endpoint、授權政策與啟用狀態。 |
| Cloudflare Named Tunnel | 具備持久身份的反向通道，讓客戶電腦主動向 Cloudflare 建立連線，提供固定 HTTPS 入口。 |
| cloudflared | Cloudflare 提供的 Tunnel 連接器執行程式，在客戶電腦以系統服務運行。 |
| OAuth | 標準化的授權流程，讓使用者授權 AI 代表自己存取特定服務。 |
| Bearer Token | 呼叫端在 HTTP Authorization 標頭中提交的存取憑證；OAuth Access Token 通常也以此方式傳送。 |

## 3. 使用者及開發者的標準體驗

每台受管理的電腦建立一個持久的 Device ID（裝置識別碼）、一個 Named Tunnel 及一個 HTTPS Hostname。例如：

| 本機服務 | 本機 Endpoint | 固定遠端 Endpoint |
|---|---|---|
| Android MCP | http://127.0.0.1:3001/mcp | https://mcp-pc01.example.com/android/mcp |
| 內部系統 MCP | http://127.0.0.1:3002/mcp | https://mcp-pc01.example.com/system/mcp |
| 瀏覽器 MCP | http://127.0.0.1:3003/mcp | https://mcp-pc01.example.com/browser/mcp |

上表使用示意網域、Port 與裝置名稱。部署時採用 [部署與維運](deployment.md) 的命名規則。

客戶端安裝 Gateway 與 cloudflared 後，開發者啟動自己的 HTTP MCP，透過本機 CLI 登記服務並取得固定網址，再將網址設定至雲端 AI。使用者完成一次對應服務的授權，即可由 Gateway 代為保護後續呼叫。

服務重新啟動、更換本機 Port 或裝置的網路 IP 時，保留既有服務名稱及裝置 Hostname，即可維持遠端設定。所有 MCP 共用一條 Named Tunnel；各自具有獨立的服務網址、權限與生命週期。

## 4. 核心設計原則

- **註冊制：** 每項公開服務均經本機 Registry 管理。既有第三方 HTTP MCP 可由外部 CLI 登記；自製 MCP 可呼叫相同的本機管理介面。
- **集中認證：** Gateway 是公開 MCP Endpoint 的安全邊界；每個業務 MCP 只需提供本機協定及業務功能。具備自身認證的服務可另外設定上游憑證。
- **傳輸層獨立：** Gateway 只提供 HTTP 服務，標準部署使用 Cloudflare Named Tunnel。Tunnel 的選型與維護獨立於 Registry、路由及安全邏輯。
- **降低維護成本：** 使用成熟的 Tunnel 及 OAuth 元件，以最小的客製程式完成註冊、路由、授權與維運需求。
- **透明代理：** 保留每個 MCP 的協定與工具清單。Gateway 以 HTTP 層為主要工作範圍，讓各個 MCP 保持獨立。
- **安全預設：** 遠端業務請求預設需要授權，本機管理介面與公開 HTTP 入口隔離。完整規範見 [認證與安全](security.md)。

## 5. 文件閱讀順序

| 文件 | 單一權威來源 |
|---|---|
| 本頁 | 專案目的、概念與整體架構 |
| [服務註冊與 HTTP 代理](gateway.md) | Registry、CLI/IPC、網址契約、HTTP/SSE 相容性 |
| [認證與安全](security.md) | OAuth、Bearer、服務授權、信任邊界 |
| [部署與維運](deployment.md) | Cloudflare、裝置生命週期、成本及營運 |
| [實作順序與驗收](implementation.md) | 開發工作、測試與上線條件 |

文件記錄可長期使用的設計契約及標準作業流程。術語首次出現時解釋，整體架構先於細節。各主題在權威文件維護一次，其他文件連結引用。設計變更同步更新對應文件；實作過程與提交紀錄由 PR 及 Git 歷史保存。

## 6. 參考

- [Model Context Protocol 規格](https://modelcontextprotocol.io/specification/)
- [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/)
