param(
    [Parameter(Mandatory)][int]$ProcessId,
    [Parameter(Mandatory)][string]$TargetPath,
    [ValidateSet('Save', 'Cancel')][string]$Action = 'Save',
    [int]$TimeoutSeconds = 180
)
# Drive ONLY the PILOT process's native Save As dialog. This never types into or
# activates an unrelated window: the target dialog is located by owning process
# id, window class and title, and the filename/save controls are addressed by
# their dialog control ids.
$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PilotSaveAs {
  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, EnumWindowsProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetClassName(IntPtr hWnd, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr hWnd, uint Msg, IntPtr wParam, string lParam);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
}
'@

function Get-TopWindowsForProcess([int]$procId) {
    $found = New-Object System.Collections.ArrayList
    [PilotSaveAs]::EnumWindows({
        param($h, $l)
        if (-not [PilotSaveAs]::IsWindowVisible($h)) { return $true }
        $owner = 0
        [void][PilotSaveAs]::GetWindowThreadProcessId($h, [ref]$owner)
        if ($owner -ne $procId) { return $true }
        $cls = New-Object System.Text.StringBuilder 128
        [void][PilotSaveAs]::GetClassName($h, $cls, 128)
        $title = New-Object System.Text.StringBuilder 512
        [void][PilotSaveAs]::GetWindowText($h, $title, 512)
        if ($cls.ToString() -eq '#32770' -and $title.ToString() -match 'Save As|Vista sem') {
            [void]$found.Add([pscustomobject]@{ Handle = $h; Title = $title.ToString() })
        }
        return $true
    }, [IntPtr]::Zero) | Out-Null
    return $found
}

$dialog = $null
$deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $deadline) {
    $dialogs = @(Get-TopWindowsForProcess -procId $ProcessId)
    if ($dialogs.Count -eq 1) { $dialog = $dialogs[0]; break }
    if ($dialogs.Count -gt 1) { throw "ambiguous native save dialogs for PILOT: $($dialogs.Count)" }
    Start-Sleep -Milliseconds 400
}
if (-not $dialog) { throw "PILOT native Save As dialog did not appear" }

$script:edit = [IntPtr]::Zero
$script:save = [IntPtr]::Zero
$script:cancel = [IntPtr]::Zero
[PilotSaveAs]::EnumChildWindows($dialog.Handle, {
    param($h, $l)
    $id = [PilotSaveAs]::GetDlgCtrlID($h)
    $cls = New-Object System.Text.StringBuilder 128
    [void][PilotSaveAs]::GetClassName($h, $cls, 128)
    if ($id -eq 1001 -and $cls.ToString() -eq 'Edit') { $script:edit = $h }
    if ($id -eq 1 -and $cls.ToString() -eq 'Button') { $script:save = $h }
    if ($id -eq 2 -and $cls.ToString() -eq 'Button') { $script:cancel = $h }
    return $true
}, [IntPtr]::Zero) | Out-Null

if ($script:edit -eq [IntPtr]::Zero) { throw "filename edit control not found in the PILOT Save As dialog" }
if ($Action -eq 'Save') {
    if ($script:save -eq [IntPtr]::Zero) { throw "Save button not found in the PILOT Save As dialog" }
    $dir = Split-Path -Parent $TargetPath
    if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    [void][PilotSaveAs]::SendMessage($script:edit, 0x000C, [IntPtr]::Zero, $TargetPath)
    Start-Sleep -Milliseconds 500
    [void][PilotSaveAs]::SendMessage($script:save, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
} else {
    if ($script:cancel -eq [IntPtr]::Zero) { throw "Cancel button not found in the PILOT Save As dialog" }
    [void][PilotSaveAs]::SendMessage($script:cancel, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
}

$closeDeadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $closeDeadline -and [PilotSaveAs]::IsWindow($dialog.Handle)) {
    Start-Sleep -Milliseconds 300
}
$closed = -not [PilotSaveAs]::IsWindow($dialog.Handle)
if (-not $closed) { throw "PILOT Save As dialog did not close" }

$result = [ordered]@{
    action = $Action
    target = $TargetPath
    dialog_closed = $closed
    file_exists = $false
    bytes = $null
    sha256 = $null
}
if ($Action -eq 'Save') {
    $fileDeadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $fileDeadline -and -not (Test-Path -LiteralPath $TargetPath)) {
        Start-Sleep -Milliseconds 500
    }
    if (Test-Path -LiteralPath $TargetPath) {
        $result.file_exists = $true
        $result.bytes = (Get-Item -LiteralPath $TargetPath).Length
        $result.sha256 = (Get-FileHash -LiteralPath $TargetPath -Algorithm SHA256).Hash
    }
}
$result | ConvertTo-Json -Depth 4
