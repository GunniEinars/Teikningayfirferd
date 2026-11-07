param(
    [Parameter(Mandatory = $true)][string]$Expression,
    [int]$TimeoutSeconds = 30,
    [int]$Port = 9335
)
$ErrorActionPreference = 'Stop'
$targets = Invoke-RestMethod "http://127.0.0.1:$Port/json"
$target = $targets | Where-Object { $_.type -eq 'page' -and $_.url -like 'http://127.0.0.1:1420/*' } | Select-Object -First 1
if (-not $target) { throw 'isolated application WebView2 target not found' }
$ws = [System.Net.WebSockets.ClientWebSocket]::new()
$cts = [System.Threading.CancellationTokenSource]::new([TimeSpan]::FromSeconds($TimeoutSeconds))
$ws.ConnectAsync([Uri]$target.webSocketDebuggerUrl, $cts.Token).GetAwaiter().GetResult()

function Send-Cdp($id, $method, $params) {
    $payload = @{ id = $id; method = $method; params = $params } | ConvertTo-Json -Depth 20 -Compress
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    $ws.SendAsync([ArraySegment[byte]]::new($bytes), [System.Net.WebSockets.WebSocketMessageType]::Text, $true, $cts.Token).GetAwaiter().GetResult()
}

function Receive-Until($wantedId) {
    $buffer = New-Object byte[] 1048576
    while ($true) {
        $segment = [ArraySegment[byte]]::new($buffer)
        $result = $ws.ReceiveAsync($segment, $cts.Token).GetAwaiter().GetResult()
        $text = [System.Text.Encoding]::UTF8.GetString($buffer, 0, $result.Count)
        $message = $text | ConvertFrom-Json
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
    $reply.result.exceptionDetails | ConvertTo-Json -Depth 20
    exit 2
}
$reply.result.result.value | ConvertTo-Json -Depth 20
