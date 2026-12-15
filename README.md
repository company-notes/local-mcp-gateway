# Local MCP Gateway

A registration-based local MCP gateway with persistent remote endpoints, centralized OAuth and bearer authentication, and tunnel-agnostic connectivity.

Local MCP Gateway 讓雲端 AI 安全地呼叫使用者電腦上的 MCP 服務。每台電腦共用一個固定 HTTPS 入口，MCP 開發者透過本機註冊介面公開服務，由 Gateway 統一處理路由與遠端存取授權。

本專案作為既有服務及客戶部署的共用基礎設施。以下文件定義目標設計與標準流程。

**閱讀入口：[專案目的與整體架構](docs/README.md)**

授權條款：[Apache License 2.0](LICENSE)。
