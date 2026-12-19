# AI 產業追蹤工具包

選一個台股產業，讓 Claude 幫你做一份看得懂的「產業入門報告」，之後每天整理一份「產業更新」。每句話都標明是事實還是推論，並附上來源。

> 本工具只整理公開資訊供學習使用，**不構成投資建議**。AI 可能出錯，請自行查證。

## 三步開始

**1. 確認你有這些**
- Claude 付費方案（Pro 以上）
- Claude 桌面版（Windows 或 Mac），使用裡面的 Claude Code

**2. 把下面整段複製，貼給 Claude**

```text
請幫我安裝「AI 產業追蹤工具包」1.0.0 版。我不懂程式，請一步一步帶我。

下載網址（只用這個固定版本，不要改抓最新版）：
https://github.com/nathanhuang950903-hub/ai-industry-tracker/archive/refs/tags/v1.0.0.zip

請照順序做：
1. 下載並解壓縮到暫存資料夾。先讀 README.md、SKILL.md 和 scripts 裡的程式，告訴我它會做什麼、有沒有可疑的地方。
2. 我同意後，安裝成我的個人 skill，資料夾名稱是 industry-tracker。如果已經有同名資料夾，先改名備份，不要直接覆蓋。
3. 確認 VERSION 是 1.0.0，再執行 scripts/setup_check.py --online，用白話告訴我結果。
4. 沒通過就告訴我下一步怎麼做。不要用系統管理員權限，也不要關掉任何安全設定。
5. 不要叫我把密碼或金鑰貼進對話。
```

**3. 重新打開 Claude，說「開始產業追蹤」**

卡住了？看[完整安裝引導](references/安裝引導.md)。沒有 Claude 付費方案，可以用[免費版提示詞](references/免費版提示詞.md)。

## 接上 Wistock 台股數據（選用）
- 開通和教學：**https://www.wistock.ai/mcp/?src=ai** （體驗期限和名額以這一頁為準）
- 頁面打不開：加 Wistock 客服 LINE，ID **@wistock**
- 沒有接也能用，報告會改用證交所等官方資料。

## 安裝後自我檢查
跟 Claude 說「檢查產業追蹤的環境」。看到這幾項就是裝好了：
- 工具包版本：1.0.0
- 檔案：齊全
- 資料夾：可以寫入，中文正常
- 結果：可以開始

## 你的資料會去哪裡
- 報告和設定存在你電腦「文件」裡的「產業追蹤」資料夾。
- 你跟 Claude 的對話和它讀到的內容，會由 Claude 處理。
- 有登入 Codex 或設定 Gemini 金鑰時，草稿和來源資料會送給它們審查；使用 AI 語音時，朗讀稿會送給 Gemini。
- 有接 Wistock 時，你查詢的股票和條件會送到 Wistock。
- 程式只打開[允許名單](references/可連線網域.txt)、來源白名單和你自己同意的網站。

## 授權
程式和文件採 [MIT License](LICENSE)，可以自由使用和修改。股市分析數據由 Wistock 提供；Wistock 的資料與服務依 Wistock 自己的條款，不包含在這份授權裡。版本紀錄見 [CHANGELOG](CHANGELOG.md)。
