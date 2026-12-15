# 服務註冊與 HTTP 代理

閱讀 [專案目的與整體架構](README.md) 後，依本文件實作本機 Gateway 的服務管理與資料轉發契約。

## 1. 註冊與請求流程

```mermaid
sequenceDiagram
    participant D as 開發者 / 本機應用
    participant G as Gateway
    participant R as Local Registry
    participant M as Local MCP
    participant A as 雲端 AI
    D->>M: 啟動 Streamable HTTP 服務
    D->>G: 經本機管理介面註冊名稱及 Endpoint
    G->>G: 驗證管理權限、目標及名稱
    G->>R: 持久化服務設定
    G-->>D: 固定公開 Endpoint
    D->>A: 設定 MCP 網址並授權
    A->>G: 經 Tunnel 發送已授權的 HTTP 請求
    G->>G: 驗證權限、限流、選擇路由
    G->>M: 轉發至已登記的 Endpoint
    M-->>G: HTTP JSON 或 SSE 回應
    G-->>A: 串流回應
```

## 2. 固定的服務身份

公開 MCP Endpoint 採用 `https://<device-hostname>/<service-name>/mcp`。Device Hostname 由部署端配置，Service Name 由本機管理者選定。Service Name 採小寫 ASCII 英數及連字號（例如 `android`、`system-api`），長度 1–63 字元，首尾為英數；保留系統路徑及名稱。

同一裝置上的服務名稱唯一，URL 由已配置的公開 Hostname 和 Service Name 決定。名稱、身份及路由持久化於 Registry；Port 是可更新的上游連線資訊。服務重新註冊時，由已授權管理者更新原記錄；同名競爭或衝突須明確拒絕。服務刪除後保留身份撤銷資訊，避免舊授權意外適用於新服務。

Registry 每筆記錄至少包含：

| 欄位 | 說明 |
|---|---|
| service_id | Gateway 發配的持久、不重複 ID，用於授權和稽核 |
| name | 公開路徑使用的服務名稱 |
| upstream_endpoint | 完整的本機 HTTP MCP URL，例如 http://127.0.0.1:3001/mcp |
| enabled | 是否接受遠端請求 |
| access_policy | 授權設定參照，見 [認證與安全](security.md) |
| upstream_credential_ref | 需要時引用本機秘密儲存中的上游憑證 |

健康狀態（Online / Offline）由連線結果或低成本的健康檢查反映，與持久註冊分離。停機時保留註冊，恢復後沿用原網址；健康檢查不得觸發有副作用的 MCP Tool。

## 3. 本機管理介面

CLI 為所有開發者及第三方服務提供共同的註冊入口。CLI 與 Gateway 使用 IPC（Inter-Process Communication，程序間通訊），採具備作業系統存取控制的 Unix domain socket 或 Windows named pipe。IPC 註冊、更新及刪除操作須驗證本機管理者權限。

目標 CLI 契約（以下為待實作的介面規格）：

```bash
mcp-gateway start --port 9000

mcp-gateway register android http://127.0.0.1:3001/mcp
mcp-gateway register system http://127.0.0.1:3002/mcp
mcp-gateway list
mcp-gateway update android http://127.0.0.1:5001/mcp
mcp-gateway unregister system
```

Register 回傳 Service ID、Name、Public Endpoint、Enabled 和 Health Status，且提供機器可讀的 JSON 輸出。自製 MCP 可透過相同 IPC 契約自動登記，第三方 MCP 由管理者使用 CLI 登記即可。註冊動作須由授權管理者批准，重複呼叫具備冪等性（同一操作反覆執行，得到一致的結果）。

Registry 採用本機持久儲存，例如 SQLite（內嵌資料庫），以交易確保更新一致性。Gateway 啟動時載入既有記錄；配置更新完成後立即生效。秘密憑證由 OS 安全儲存或限制權限的專用秘密儲存管理。

## 4. HTTP 路由契約

公開路徑 `/android/mcp` 對應 Registry 中的 `http://127.0.0.1:3001/mcp`。Gateway 根據已登記的完整 URL 進行路由，保留合法的 query string（網址查詢參數）。初始範圍為本機 Streamable HTTP MCP Endpoint：目標路徑與 HTTP Method 由該服務的契約決定。

Gateway 使用成熟的 HTTP Server 與反向代理元件，提供以下能力：

- 保留 HTTP Method、JSON-RPC 訊息、Content-Type、Accept、MCP-Protocol-Version 及需要的 MCP Session / SSE 相關標頭。
- 逐段轉發回應內容，維持 SSE（Server-Sent Events，透過長時間 HTTP 回應即時推送事件）的低延遲，避免等待整個回應完成才送出。
- 正確處理 GET、POST 及協定所需的 DELETE；保持上游 HTTP 狀態、必要的回應標頭及 MCP 錯誤語義。
- 清理 hop-by-hop headers（僅屬於當前 HTTP 連線的標頭），正確重建 Host、Content-Length 及必要轉發資訊；依 [認證與安全](security.md) 處理 Origin、Authorization 與可信任標頭。
- 客戶端斷線時取消或釋放對應上游傳輸資源。工具執行可能已產生副作用，Gateway 不得自動重送不確定是否完成的 Tool Call。
- 保持 MCP Session ID 與服務路由一致；Gateway 不合併 Tools、Resources 或 Prompts，不代理協定會話的業務狀態。

Streamable HTTP 是 MCP 的標準 HTTP 傳輸方式，支援一般 JSON 回應及選用的 SSE 串流。stdio 是使用程序標準輸入／輸出傳送 MCP 訊息的另一種傳輸方式。stdio-only MCP 先由獨立的 MCP HTTP Adapter 轉換為 Streamable HTTP，再走相同 Registry 流程。舊式 HTTP+SSE 傳輸若需支援，使用符合該協定的轉接器，保持 SSE 及其訊息 Endpoint 的正確對應。

## 5. 錯誤與資源管理

| 情況 | Gateway 行為 |
|---|---|
| 未知服務 | 404 |
| 已註冊但未啟用／本機服務離線 | 依已授權請求返回 503，固定名稱保留 |
| 缺少或無效憑證 | 401，依安全規範提供授權提示 |
| 憑證有效但權限不足 | 403 |
| 請求超過大小限制 | 413 |
| 超過並行、速率或資源限制 | 429，適用時包含 Retry-After |
| 上游錯誤或逾時 | 502 / 504；已開始串流則結束該串流 |

使用每服務與每裝置的可配置限制：請求速率、並行請求、Request Body 大小、Response Body 大小、串流數及閒置期限。流量統計同時計算雙向實際資料量。長時間 SSE 與普通請求分開計數，保留普通工具呼叫容量；達到限制時明確拒絕新請求或終止超額串流。具體數值依客戶服務負載配置，配額的運行規則見 [部署與維運](deployment.md)。

## 6. 協定參考

- [MCP Transports（2025-11-25 基線）](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP 最新規格與版本](https://modelcontextprotocol.io/specification/)

以實際接入的 MCP Client / Server 所支援的協定版本建立相容性測試。Gateway 保持對版本相關標頭與傳輸語義的透明性。
