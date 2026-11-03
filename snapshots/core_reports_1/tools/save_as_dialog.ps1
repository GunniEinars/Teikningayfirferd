param(
    [Parameter(Mandatory = $false)][string]$Path,
    [switch]$Cancel,
    [int]$TimeoutSeconds = 40
)

# CORE-REPORTS-1 native Save As driver.
#
# The Tauri command uses the platform save dialog, which is not reachable from
# the WebView2 DOM. This helper only types an absolute path into the already-open
# dialog and confirms/cancels it. It refuses a relative path or a path outside a
# disposable root containing "core_reports_1" so it can never write into an
# installed or client directory.

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

if (-not $Cancel) {
    if ([string]::IsNullOrWhiteSpace($Path)) { Write-Output "missing-path"; exit 2 }
    if (-not [System.IO.Path]::IsPathRooted($Path)) { Write-Output "relative-path"; exit 2 }
    $full = [System.IO.Path]::GetFullPath($Path)
    if ($full -notmatch '(?i)core_reports_1') { Write-Output "outside-disposable-root"; exit 2 }
}

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$win = $null
while ((Get-Date) -lt $deadline) {
    $proc = Get-Process -Name 'bim-teikningar' -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle -eq 'Save As' } |
        Select-Object -First 1
    if ($proc) {
        $root = [System.Windows.Automation.AutomationElement]::RootElement
        $cond = New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $proc.Id)
        $win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
        if ($win) { break }
    }
    Start-Sleep -Milliseconds 250
}
if (-not $win) { Write-Output "dialog-timeout"; exit 1 }

$all = $win.FindAll(
    [System.Windows.Automation.TreeScope]::Descendants,
    [System.Windows.Automation.Condition]::TrueCondition)
$nameHost = $null
for ($i = 0; $i -lt $all.Count; $i++) {
    if ($all[$i].Current.AutomationId -eq 'FileNameControlHost') { $nameHost = $all[$i]; break }
}
if (-not $nameHost) { Write-Output "filename-host-missing"; exit 1 }
$nameHost.SetFocus()
Start-Sleep -Milliseconds 250

if ($Cancel) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "cancelled"
    exit 0
}

[System.Windows.Forms.SendKeys]::SendWait("^a")
Start-Sleep -Milliseconds 150
$escaped = $full -replace '([+^%~(){}[\]])', '{$1}'
[System.Windows.Forms.SendKeys]::SendWait($escaped)
Start-Sleep -Milliseconds 250
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Write-Output "saved"
