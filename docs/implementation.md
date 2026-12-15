# 實作順序與驗收

本文件將 [整體架構](README.md) 轉換成可交付的開發工作與測試。所有實作契約分別由 [服務註冊與 HTTP 代理](gateway.md)、[認證與安全](security.md) 及 [部署與維運](deployment.md) 維護。以下為目標實作計畫，功能完成以驗收結果為準。

## 1. 開發順序

```mermaid
flowchart TD
    A["本機常駐 Gateway<br/>Registry + 受保護 IPC"]
    B["HTTP Reverse Proxy<br/>Streamable HTTP / SSE"]
    C["服務級授權<br/>OAuth / Bearer / 稽核"]
    D["Cloudflare 部署管理<br/>一台裝置一個 Tunnel"]
    E["端到端驗收<br/>實際 AI Client + 長期運行"]
    A --> B --> C --> D --> E
```

| 工作 | 完成條件 |
|---|---|
| Gateway 核心 | 常駐服務、持久 Registry、CLI/IPC、服務更新與停用 |
| HTTP 資料層 | 任意本機 Streamable HTTP MCP 可透過註冊連線，串流與錯誤語義正確 |
| 認證與授權 | 共用 OAuth 授權、Bearer 存取、跨服務隔離、撤銷、配額與安全日誌 |
| 部署 | 自動配置 Named Tunnel、DNS、cloudflared 與 Gateway 服務；具備恢復與退役流程 |
| 整合 | 以自製與第三方 MCP 驗證通用性，以實際目標雲端 AI 驗證 OAuth 相容性 |

使用成熟的 HTTP 代理、持久儲存、OAuth/Token 驗證函式庫及 Cloudflare API SDK。實作語言、框架和身份提供者由開發時依跨平台部署、可維護性與協定相容性選定；選定後在對應權威文件更新實際契約。

## 2. 驗收測試矩陣

| 領域 | 必要驗收 |
|---|---|
| 註冊 | 兩個無關 HTTP MCP 使用不同 Port；新增、更新、刪除；重複註冊冪等；同名競爭；重啟恢復。 |
| 固定網址 | Port 變更、Gateway 重啟、cloudflared 重啟、網路變更、數日離線後，公開網址保持一致。 |
| 通用性 | 第三方 HTTP MCP 透過 CLI 註冊且原始碼維持不變；自製 MCP 可由受授權 IPC 註冊。 |
| MCP 傳輸 | 支援所測協定版本的初始化、tools/list、tools/call、通知、JSON 回應、SSE、Session ID、GET/POST/DELETE 與錯誤狀態。 |
| 串流 | SSE 事件即時到達；多服務並行；慢速接收端、逾時及取消可釋放資源；Screenshot 與較大回應正常。 |
| OAuth | metadata discovery、Client 註冊、PKCE、resource/audience、同意、Token 到期、Refresh、撤銷；用實際目標 AI Client 驗證。 |
| Bearer | 正確服務 Token 可用；失效、撤銷、跨裝置、跨服務 Token 被拒絕；輪替後舊 Token 失效。 |
| 邊界 | 未授權及偽造 Host/Origin 請求被拒絕；公開路由無法存取管理 IPC；驗證 SSRF、路徑穿越、偽造轉發標頭與本機直接存取風險。 |
| 資源 | 請求、回應及並行配額生效；長 SSE 不阻塞一般呼叫；過載與取消不觸發重複 Tool Call。 |
| 維運 | 新裝置部署、失敗重試、Token 輪替、裝置重裝及退役；確認帳號資源及費用可追蹤。 |

## 3. 交付要求

- 自動化單元測試驗證 Registry、路由、Token 驗證與政策。
- 本機整合測試使用至少兩個獨立的 HTTP MCP，包含 SSE 與故障場景。
- 在獨立測試網域及測試裝置進行 Cloudflare 端到端測試。對真實雲端 AI 完成 OAuth 登入與工具呼叫；將實際支援的 Client / MCP 協定版本加入測試矩陣。
- 安全驗收與客戶存取撤銷流程通過後才公開正式 Endpoint。
- 長期試運行觀察 idle 連線、SSE、重連、資源占用和實際帳單；設定可操作的告警與回復流程。

文件隨可驗證的設計及介面變更更新，依 [文件維護原則](README.md#5-文件閱讀順序) 維持單一權威來源。
