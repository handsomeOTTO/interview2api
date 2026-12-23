# interview2api

> **面试官**　请举例说明，你如何在零预算的情况下获得所需的技术资源？  
> **候选人**　我没 API Key 了，所以我投了份简历。

面试临近结束时，AI 面试官通常会问「你还有什么想问我的吗？」

本项目将该环节定义为一个可写入的上游接口。

**interview2api** 是一个本地 HTTP 网关。客户端带 Key 发问，网关通过 ADB 和 UI Automator 操作 Android 前台的文字面试页面，读取无障碍节点中的新回复，按 Chat Completions 格式返回。

| 组件 | 当前状态 |
| --- | --- |
| [本地网关](server.py) | 支持 Bearer 鉴权、非流式文本请求和并发控制 |
| [Android 桥接](android_bridge.py) | 已在 Android 15 模拟器上完成输入、点击和回读 |
| [随附面试官](demo/src/main/java/dev/interview2api/demo/MainActivity.java) | 离线规则程序，无网络权限，无模型推理 |
| 真实 AI 面试平台 | 未接入验证。需要获准操作的文字页面和匹配的控件 ID |

## 1. 接口契约

`POST /v1/chat/completions` · `Authorization: Bearer <本地密钥>`

```json
{
  "model": "interviewer-hr-1",
  "messages": [
    { "role": "user", "content": "请用一句话解释异步调用。" }
  ]
}
```

演示 App 返回的 `choices[0]`

```json
{
  "index": 0,
  "message": { "role": "assistant", "content": "您先回去等通知。" },
  "finish_reason": "stop"
}
```

`finish_reason = stop` 表示本轮文本输出结束。候选人的流程状态仍为「沟通中」。

- **凭据**　Key 由本机网关生成，只能访问这个网关。面试官的回复位于 `choices[0].message.content`。
- **上下文**　只发送 `messages` 最后一条 `user` 文本。历史由手机当前页面持有。同一设备上的客户端共享一场面试。
- **容量**　每个网关进程同时服务一条请求。请为每台设备只启动一个进程。请求体上限 64 KiB，`stream` 仅支持 `false`。
- **交付语义**　发送会改变面试进度。请将 SDK 的自动重试次数设为 0，客户端超时建议 90 秒。重复提问可能被上游解读为沟通能力不足。

## 2. 本地复现

以下命令使用 Windows 上的 PowerShell 7.1+、Python 3.11+ 和已授权调试的 Android 设备或模拟器。构建演示 APK 还需 JDK 21、Android SDK Platform 34、Build-Tools 35.0.1 和 Platform-Tools。请先配置 `ANDROID_HOME` 和 `JAVA_HOME`。

### 终端 A · 启动面试

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

$env:Path = "$env:ANDROID_HOME\platform-tools;$env:Path"
adb devices
$serial = Read-Host '请输入上面状态为 device 的设备序列号'

.\demo\build.ps1
adb -s $serial install -r .\demo\build\interview2api-demo-debug.apk
adb -s $serial shell am start -W -n dev.interview2api.demo/.MainActivity
.\.venv\Scripts\python.exe server.py --serial $serial
```

保持屏幕解锁，停留在「反问环节」。未预设环境变量 `INTERVIEW_API_KEY` 时，网关在终端打印随机临时 Key，重启后失效。默认只监听 `127.0.0.1:8765`。

### 终端 B · 验收

```powershell
$env:INTERVIEW_API_KEY = Read-Host '粘贴终端 A 的 Key' -MaskInput
.\examples\acceptance.ps1
```

[验收脚本](examples/acceptance.ps1)会实际提交三次反问。第一问携带随机面试编号，后两问验证异步调用和回调语义。只在随附演示 App 上运行该脚本。

也可以在终端 B 单独发问。

```powershell
$body = @{
    model = 'interviewer-hr-1'
    messages = @(@{ role = 'user'; content = '贵司的弹性工作制，早上也有弹性吗？' })
} | ConvertTo-Json -Depth 4

$result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8765/v1/chat/completions' `
    -Headers @{ Authorization = "Bearer $env:INTERVIEW_API_KEY" } `
    -ContentType 'application/json; charset=utf-8' -Body $body -TimeoutSec 90
$result.choices[0].message.content
```

### 接入自己的文字面试页面

用自有或已获授权的应用替换演示 App。打开反问页面，确认输入框可编辑、按钮可点击、面试官回复具有独立的文本节点。从应用布局或测试工具读取这三个资源 ID，替换下面的示例值。

```powershell
.\.venv\Scripts\python.exe server.py --serial $serial `
    --package com.example.interview `
    --input-id question --send-id send --reply-id interviewer_answer
```

短名称将展开为 `包名:id/名称`，也接受完整资源 ID。输入框原有草稿会被覆盖。发送期间不要滚动、切换应用或手动操作。语音、视频、纯绘制界面和无法区分发言人的节点不在支持范围内。

## 3. 故障处理

| HTTP | 网关观察到的状态 | 处置 |
| --- | --- | --- |
| 400 | 请求格式、模型名或流式参数不受支持 | 按第 1 节修正请求 |
| 401 | 本地密钥无效 | 检查当前进程的 Key |
| 429 | 同一场面试已有问题在处理 | 等上一条返回，禁止抢答 |
| 502 | 前台包、控件或设备操作异常 | 核对页面和发送记录 |
| 504 | 发送后约 60 秒仍未识别到稳定的新回复 | 人工核对屏幕，避免重复投递 |

**超时只描述网关的观察结果。** 请求可能已经送达。关于迟到回复、重复文本和为何不自动重试，见[设计决策与验收记录](examples/mock-session.md)。

## 4. 测试与数据边界

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

单元测试使用替身设备，无需连接手机。运行网关时，UI Automator 会读取屏幕节点树，问题会实际提交到选定应用。建议使用专用测试设备和虚构数据。请勿向仓库提交真实题库、简历、录屏、密钥或界面转储。

[MITNC-1.0（MIT + NO CLAUDE）](LICENSE) · 本仓库的许可不授予第三方服务或数据的访问权限。
