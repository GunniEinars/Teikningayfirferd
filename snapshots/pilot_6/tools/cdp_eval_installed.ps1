param(
    [string]$Expression,
    [string]$ExpressionFile,
    [int]$TimeoutSeconds = 240,
    [int]$Port = 9340
)
# Evaluate one expression in the *installed PILOT* Tauri/WebView2 target.
#
# Safety: the target must be exactly one page whose URL is the Tauri custom
# protocol origin (tauri.localhost). Any other URL (a normal browser tab, a
# development server, an unrelated site) is refused rather than guessed.
$ErrorActionPreference = 'Stop'
if ($ExpressionFile) {
    $Expression = [System.IO.File]::ReadAllText($ExpressionFile, [System.Text.Encoding]::UTF8)
}
if (-not $Expression) { throw 'Expression or ExpressionFile is required' }
$targets = Invoke-RestMethod "http://127.0.0.1:$Port/json"
$pages = @($targets | Where-Object {
    $_.type -eq 'page' -and (
        $_.url -like 'http://tauri.localhost/*' -or
        $_.url -like 'https://tauri.localhost/*'
    )
})
if ($pages.Count -ne 1) {
    throw ("expected exactly one installed Tauri page target; found {0}: {1}" -f $pages.Count, (($targets | ForEach-Object { $_.url }) -join ', '))
}
$target = $pages[0]
$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$cts = [System.Threading.CancellationTokenSource]::new([TimeSpan]::FromSeconds($TimeoutSeconds))
[void]$ws.ConnectAsync([Uri]$target.webSocketDebuggerUrl, $cts.Token).GetAwaiter().GetResult()

function Send-Cdp($id, $method, $params) {
    $payload = @{ id = $id; method = $method; params = $params } | ConvertTo-Json -Depth 40 -Compress
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    [void]$ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $cts.Token).GetAwaiter().GetResult()
}

function Receive-Until($wantedId) {
    while ($true) {
        $builder = [System.Text.StringBuilder]::new()
        do {
            $buffer = New-Object byte[] 8388608
            $segment = [ArraySegment[byte]]::new($buffer)
            $result = $ws.ReceiveAsync($segment, $cts.Token).GetAwaiter().GetResult()
            [void]$builder.Append([System.Text.Encoding]::UTF8.GetString($buffer, 0, $result.Count))
        } while (-not $result.EndOfMessage)
        $message = $builder.ToString() | ConvertFrom-Json
        if ($message.id -eq $wantedId) { return $message }
    }
}

Send-Cdp 1 'Runtime.enable' @{}
Receive-Until 1 | Out-Null
Send-Cdp 2 'Runtime.evaluate' @{
    expression = $Expression
    returnByValue = $true
    awaitPromise = $true
    userGesture = $true
}
$reply = Receive-Until 2
$ws.Dispose()
if ($reply.result.exceptionDetails) {
    $reply.result.exceptionDetails | ConvertTo-Json -Depth 40
    exit 2
}
$reply.result.result.value | ConvertTo-Json -Depth 40
