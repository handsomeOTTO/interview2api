#requires -Version 7.0
param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
if (-not $env:INTERVIEW_API_KEY) { throw 'Set INTERVIEW_API_KEY to the local gateway key.' }

$ticket = [guid]::NewGuid().ToString('N').Substring(0, 8)
$cases = @(
    @{ Question = "请确认本轮面试编号 $ticket"; Expected = $ticket }
    @{ Question = '请用一句话解释异步调用。'; Expected = '您先回去等通知。' }
    @{ Question = '那回调一定会执行吗？'; Expected = '只有通过的候选人才会收到通知。' }
)

foreach ($case in $cases) {
    $body = @{
        model = 'interviewer-hr-1'
        messages = @(@{ role = 'user'; content = $case.Question })
    } | ConvertTo-Json -Depth 4

    $timer = [Diagnostics.Stopwatch]::StartNew()
    $response = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$Port/v1/chat/completions" `
        -Headers @{ Authorization = "Bearer $env:INTERVIEW_API_KEY" } `
        -ContentType 'application/json; charset=utf-8' -Body $body -TimeoutSec 90
    $timer.Stop()
    $answer = $response.choices[0].message.content
    if (-not $answer.Contains($case.Expected)) { throw "Unexpected answer: $answer" }
    [pscustomobject]@{ Question = $case.Question; Milliseconds = $timer.ElapsedMilliseconds; Answer = $answer }
}
