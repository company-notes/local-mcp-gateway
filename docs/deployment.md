# 部署與維運

標準部署採用 Cloudflare Remotely-managed Named Tunnel（由服務方集中配置的持久 Tunnel）。每台客戶電腦只需一個 Named Tunnel 及一個 Gateway，所有註冊的服務共享這個入口。架構見 [專案目的與整體架構](README.md)。

## 1. 雲端與本機責任

```mermaid
flowchart LR
    subgraph Control["服務方管理端"]
        Provision["裝置部署管理"]
        API["Cloudflare API<br/>Tunnel / DNS / Ingress"]
        Auth["共用 OAuth 授權服務"]
        Provision --> API
        Provision --> Auth
    end
    subgraph Device["客戶裝置"]
        CF["cloudflared 系統服務"]
        GW["Gateway 常駐服務"]
        CF -->|HTTP loopback| GW
    end
    Provision -->|安全交付裝置設定及 Tunnel Token| CF
    Provision -->|公開 Hostname / issuer / 裝置身份| GW
```

服務方持有 Cloudflare 帳號及網域，負責建立、維護與撤銷裝置 Tunnel。客戶端只取得本裝置的 Tunnel Token 及 Gateway 設定，直接連線即可。Cloudflare 管理 API Token（用於建立與配置雲端資源）保存在服務方管理端的秘密儲存。

## 2. 一次性準備

- 選定由服務方控制、已加入 Cloudflare 的 DNS Zone（網域管理範圍）及共用 OAuth 授權服務。
- 建立僅具所需 Tunnel 及 DNS 管理權限的 Cloudflare API Token，限制可操作的帳號與 Zone。
- 確定 Gateway 內部 Port，標準設定為 9000，且僅綁定 127.0.0.1。部署管理器為每台裝置記錄穩定 Device ID、公開 Hostname、Tunnel UUID、客戶歸屬與部署狀態。
- 公開 Hostname 使用 Zone 下的一層子網域，例如 `mcp-<device-id>.example.com`。Cloudflare Universal SSL 在完整 DNS 設定下通常覆蓋根網域與一層子網域；多層子網域須先準備對應憑證。正式啟用前驗證 DNS 與 HTTPS。

## 3. 新裝置標準部署流程

1. 在服務方管理端建立客戶與裝置記錄，生成不含個資且持久的 Device ID。以 deterministic name（由固定裝置 ID 決定的名稱）查詢／建立該裝置專屬的 Remotely-managed Tunnel。
2. 設定 Tunnel 的公開 Hostname，將 Ingress（進站路由配置）指向 `http://127.0.0.1:9000`，以 catch-all HTTP 404 作為結尾規則。建立對應的 proxied DNS CNAME 至該 Tunnel 的 `<tunnel-uuid>.cfargotunnel.com`。Cloudflare API 操作的詳細格式以 [官方 API 部署指引](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel-api/) 為準。
3. 安裝 Gateway，寫入 Device ID、公開 Hostname、OAuth issuer、限制政策與本機儲存位置，依 [安全規範](security.md) 初始化。以適合該 OS 的常駐服務方式啟動，設定開機啟動與失敗重啟。
4. 從 Cloudflare 取得該 Tunnel 專屬 Token，安全交付客戶裝置。安裝對應平台的 cloudflared，使用官方的系統服務命令（需該平台的適當管理權限）：

   ```bash
   cloudflared service install <TUNNEL_TOKEN>
   ```

   Token 是秘密，不寫入公開配置、安裝輸出或 Git；安裝工具須避免把實際 Token 記錄至命令歷史及日誌，並保護服務憑證儲存。每個裝置獨立保存 Token。Windows、Linux、macOS 的服務或啟動代理配置依 [Cloudflare 官方安裝說明](https://developers.cloudflare.com/tunnel/get-started/) 執行；重複安裝時以既有服務狀態進行更新。

5. 確認 Gateway 本機可用、Tunnel 已連線、公開 HTTPS 入口可達。透過 [服務註冊流程](gateway.md) 註冊第一個測試 MCP；驗證無憑證請求受到保護，授權後可完成 MCP 初始化及工具呼叫。
6. 交付固定 MCP URL 與適用的授權方式。後續新增服務僅使用本機註冊流程及必要授權同步，共用既有 Hostname 和 Tunnel。

所有部署步驟具備冪等性。網路或 API 暫時性失敗採有上限的指數退避及 jitter（隨機延遲），重試前核對已建立的資源，避免重複消耗 Tunnel 配額。

## 4. 長期運行與裝置撤銷

| 操作 | 標準處理 |
|---|---|
| 客戶端重啟／換網路 | cloudflared 自動重連，Gateway 恢復 Registry |
| 本機服務更換 Port | 更新 Registry，保持原遠端網址 |
| 暫時離線 | 保留裝置記錄、DNS、Tunnel 與服務註冊 |
| Token 外洩或例行輪替 | 依 [Tunnel tokens 官方文件](https://developers.cloudflare.com/tunnel/reference/tunnel-tokens/) 更新 Token、重新部署並驗證舊連線已被撤銷 |
| 裝置重裝 | 經客戶身份驗證恢復原裝置記錄及配置，重新發放必要憑證 |
| 客戶終止服務／裝置退役 | 停用遠端存取、撤銷 MCP 授權及 Token、終止舊 Connector、刪除 DNS 及不再使用的 Tunnel |

配置及日誌的備份、恢復與刪除依客戶安全政策執行。Gateway 的 Registry 備份不包含明文秘密。

## 5. 成本及容量

本專案的經濟目標是控制既有服務的邊際成本及維護工時。Cloudflare Named Tunnel 已提供傳輸、固定網址、HTTPS 及重連；採用它可省去自建 Relay、WebSocket Lane Pool、Backpressure（流量反壓）及 Durable Object（Cloudflare 的具狀態運算元件）持續運行的管理成本。

每台裝置一個 Tunnel，成本與已配置裝置數量相關，而不是本機 MCP 數量。新增 MCP 不增加 Cloudflare Tunnel 數量。Cloudflare 的 [Tunnels for Platforms 官方計價](https://developers.cloudflare.com/tunnel/features/tunnels-for-platforms/) 為容量與價格的權威來源；依該頁，目前帳號包含 1,000 個 Tunnel，新增容量以每個每月 US$4.50 計價。所有既有 Tunnel（包括離線裝置）均計入額度，達到上限須擴充容量或刪除退役 Tunnel。

已配置的客戶裝置維持數月在線，不會因為常駐連線本身導致自建 Durable Object 的 Duration 計費；其餘 Cloudflare 服務、授權服務、日誌、網域及適用條款仍需納入部署成本。以官方價格與實際帳單確認容量，避免將免費 Tunnel 理解為所有流量與附加服務均無限制。

Gateway 的限制由 [HTTP 代理契約](gateway.md) 定義，實際部署設定應考慮正常 MCP 請求量及 Screenshot、Base64 等較大的回應。先採保守且可配置的每裝置及服務級配額，再根據觀測調整。持續監測請求速率、同時串流數、傳輸量、錯誤率、延遲和裝置在線狀態。

## 6. 傳輸層替換

Gateway 對外提供標準 HTTP Endpoint，並以配置中的公開 URL 為授權資源身份。未來若需切換至 FastFileLink（FFL，既有檔案分享專案）的 Web Tunnel、自管反向代理或其他成熟通道，維持 Gateway HTTP 介面、公開網址與安全契約即可。FFL 的 Web Tunnel Client 可參考 [nuwainfo/ffl / bases/tunnels/Web.py](https://github.com/nuwainfo/ffl/blob/main/bases/tunnels/Web.py)。目前的標準部署只需要 cloudflared；替換傳輸層時需先驗證路由、TLS、OAuth 與串流相容性。
