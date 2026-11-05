param(
    [Parameter(Mandatory = $false)][string]$Path,
    [Parameter(Mandatory = $false)][string]$ProcessId,
    [Parameter(Mandatory = $false)][string]$GuardMarker = "bulk_installed",
    [switch]$Cancel,
    [int]$TimeoutSeconds = 60
)

# Installed 0.9.3 native Save As driver for the bulk-review acceptance.
#
# The Tauri command uses the platform file dialog, which is not reachable from
# the WebView2 DOM. This helper:
#   1. finds the dialog owned by the explicitly identified application process;
#   2. navigates the dialog to the verified disposable directory with Ctrl+L;
#   3. verifies the address bar before touching the file name;
#   4. clicks the file-name field, types only the base name, and presses Enter;
#   5. verifies the dialog closed.
#
# It refuses a relative path, a missing process, a path outside the disposable
# guard directory, or a navigation that did not reach that directory. It never
# saves while the dialog is showing a different folder (for example a client
# OneDrive directory remembered by Windows).

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -Name NativeBulkSave -Namespace BimBulk -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extra);
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, System.Text.StringBuilder s, int n);
'@

function Send-Literal([string]$text) {
    $escaped = $text -replace '([+^%~(){}[\]])', '{$1}'
    [System.Windows.Forms.SendKeys]::SendWait($escaped)
}

if (-not $Cancel) {
    if ([string]::IsNullOrWhiteSpace($Path)) { Write-Output "missing-path"; exit 2 }
    if (-not [System.IO.Path]::IsPathRooted($Path)) { Write-Output "relative-path"; exit 2 }
    $full = [System.IO.Path]::GetFullPath($Path)
    if ($full -notmatch ('(?i)' + [regex]::Escape($GuardMarker))) { Write-Output "outside-disposable-root"; exit 2 }
    $targetDir = [System.IO.Path]::GetDirectoryName($full)
    $targetName = [System.IO.Path]::GetFileName($full)
    if ([string]::IsNullOrWhiteSpace($targetDir) -or [string]::IsNullOrWhiteSpace($targetName)) {
        Write-Output "invalid-target"; exit 2
    }
    if (-not (Test-Path -LiteralPath $targetDir -PathType Container)) {
        Write-Output "target-directory-missing"; exit 2
    }
}

$targetPid = 0
if (-not [string]::IsNullOrWhiteSpace($ProcessId)) {
    if (-not [int]::TryParse($ProcessId, [ref]$targetPid)) { Write-Output "invalid-process-id"; exit 2 }
    if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
        Write-Output "process-missing"; exit 2
    }
}

$root = [System.Windows.Automation.AutomationElement]::RootElement

function Find-SaveDialog {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $windows = $root.FindAll(
            [System.Windows.Automation.TreeScope]::Children,
            [System.Windows.Automation.Condition]::TrueCondition)
        for ($i = 0; $i -lt $windows.Count; $i++) {
            $candidate = $windows[$i]
            try {
                if ($candidate.Current.ControlType -ne [System.Windows.Automation.ControlType]::Window) { continue }
                if ($targetPid -ne 0 -and $candidate.Current.ProcessId -ne $targetPid) { continue }
                if ($candidate.Current.ClassName -ne '#32770') { continue }
                $fileHost = $candidate.FindFirst(
                    [System.Windows.Automation.TreeScope]::Descendants,
                    (New-Object System.Windows.Automation.PropertyCondition(
                        [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
                        'FileNameControlHost')))
                if ($fileHost) { return $candidate }
            } catch {
                continue
            }
        }
        Start-Sleep -Milliseconds 250
    }
    return $null
}

function Get-AddressElement($dialog) {
    $elements = $dialog.FindAll(
        [System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    for ($i = 0; $i -lt $elements.Count; $i++) {
        $element = $elements[$i]
        $name = $element.Current.Name
        if ($name -and $name.StartsWith('Address:') -and $element.Current.ClassName -eq 'ToolbarWindow32') {
            return $element
        }
    }
    return $null
}

function Get-AddressText($dialog) {
    $element = Get-AddressElement $dialog
    if ($element) { return $element.Current.Name }
    return ''
}

function Click-Element($element) {
    $rect = $element.Current.BoundingRectangle
    if ($rect.Width -le 2 -or $rect.Height -le 2) { return $false }
    $x = [int]($rect.Left + $rect.Width / 2)
    $y = [int]($rect.Top + $rect.Height / 2)
    [BimBulk.NativeBulkSave]::SetCursorPos($x, $y) | Out-Null
    Start-Sleep -Milliseconds 120
    [BimBulk.NativeBulkSave]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    [BimBulk.NativeBulkSave]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 250
    return $true
}

function Click-DialogTitle($dialog) {
    $rect = $dialog.Current.BoundingRectangle
    if ($rect.Width -le 2 -or $rect.Height -le 2) { return }
    $x = [int]($rect.Left + $rect.Width / 2)
    $y = [int]($rect.Top + 16)
    [BimBulk.NativeBulkSave]::SetCursorPos($x, $y) | Out-Null
    Start-Sleep -Milliseconds 120
    [BimBulk.NativeBulkSave]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    [BimBulk.NativeBulkSave]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 250
}

function Get-FileNameElement($dialog) {
    $fileHost = $dialog.FindFirst(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
            'FileNameControlHost')))
    if (-not $fileHost) { return $null }
    return $fileHost.FindFirst(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
            '1001')))
}

$dialog = Find-SaveDialog
if (-not $dialog) { Write-Output "dialog-timeout"; exit 1 }
# The common dialog can be found before its location/filename controls have
# finished initialising. Let it settle before navigating; otherwise Windows can
# overwrite the address with the remembered (possibly client) folder.
Start-Sleep -Milliseconds 1500
$dialogHandle = [IntPtr]$dialog.Current.NativeWindowHandle
[BimBulk.NativeBulkSave]::SetForegroundWindow($dialogHandle) | Out-Null
Start-Sleep -Milliseconds 400

if ($Cancel) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "cancelled"
    exit 0
}

# Navigate to the verified disposable directory. Do not type a file name or
# press Enter in the Save button until the address bar proves the location.
Click-DialogTitle $dialog
$addressElement = Get-AddressElement $dialog
if (-not $addressElement) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "address-bar-missing"
    exit 1
}
if (-not (Click-Element $addressElement)) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "address-bar-not-clickable"
    exit 1
}
[System.Windows.Forms.SendKeys]::SendWait("^a")
Start-Sleep -Milliseconds 150
Send-Literal $targetDir
Start-Sleep -Milliseconds 200
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Start-Sleep -Milliseconds 1500

$address = Get-AddressText $dialog
$normalizedAddress = ($address -replace '^Address:\s*', '').TrimEnd('\')
$normalizedTarget = $targetDir.TrimEnd('\')
if (-not $normalizedAddress.Equals($normalizedTarget, [System.StringComparison]::OrdinalIgnoreCase)) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output ("navigation-not-confirmed:" + $address)
    exit 3
}

$fileElement = Get-FileNameElement $dialog
if (-not $fileElement) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "filename-host-missing"
    exit 1
}
$rect = $fileElement.Current.BoundingRectangle
if ($rect.Width -le 4 -or $rect.Height -le 4) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output "filename-field-not-visible"
    exit 1
}
$clickX = [int]($rect.Left + $rect.Width / 2)
$clickY = [int]($rect.Top + $rect.Height / 2)
[BimBulk.NativeBulkSave]::SetCursorPos($clickX, $clickY) | Out-Null
Start-Sleep -Milliseconds 120
[BimBulk.NativeBulkSave]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
[BimBulk.NativeBulkSave]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 250
[System.Windows.Forms.SendKeys]::SendWait("^a")
Start-Sleep -Milliseconds 150
Send-Literal $targetName
Start-Sleep -Milliseconds 350

$fileElement = Get-FileNameElement $dialog
$observedName = $fileElement.Current.Name
if ($observedName -ne $targetName) {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output ("filename-not-confirmed:" + $observedName)
    exit 3
}

[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Start-Sleep -Milliseconds 1200

# A remaining dialog is an error/warning prompt. Never report success.
$remaining = Find-SaveDialog
if ($remaining) {
    $content = $remaining.FindFirst(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
            'ContentText')))
    $message = if ($content) { $content.Current.Name } else { 'dialog-remained-open' }
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
    Write-Output ("save-error:" + ($message -replace '\r?\n', ' | '))
    exit 4
}

Write-Output "saved"
