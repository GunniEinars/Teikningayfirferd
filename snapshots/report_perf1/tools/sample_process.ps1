param(
  [Parameter(Mandatory = $true)][string]$FilePath,
  [Parameter(Mandatory = $false)][string]$Arguments = "",
  [Parameter(Mandatory = $false)][string]$Out = "",
  [Parameter(Mandatory = $false)][string]$WorkDir = "",
  [Parameter(Mandatory = $false)][int]$TimeoutSeconds = 600
)

# Measures wall clock and peak working set of one explicitly identified child
# process. Qualification tooling only; it never inspects another application.

$start = Get-Date
$spArgs = @{
  FilePath = $FilePath
  PassThru = $true
  NoNewWindow = $true
}
if ($Arguments.Trim().Length -gt 0) { $spArgs.ArgumentList = $Arguments }
if ($WorkDir.Trim().Length -gt 0) { $spArgs.WorkingDirectory = $WorkDir }
$proc = Start-Process @spArgs
$peak = 0L
while (-not $proc.HasExited) {
  try {
    $proc.Refresh()
    if ($proc.PeakWorkingSet64 -gt $peak) { $peak = $proc.PeakWorkingSet64 }
  } catch { }
  if (((Get-Date) - $start).TotalSeconds -gt $TimeoutSeconds) {
    try { $proc.Kill() } catch { }
    break
  }
  Start-Sleep -Milliseconds 50
}
$proc.WaitForExit()
$elapsed = ((Get-Date) - $start).TotalSeconds
$result = [ordered]@{
  file_path = $FilePath
  exit_code = $proc.ExitCode
  wall_seconds = [math]::Round($elapsed, 3)
  peak_working_set_bytes = $peak
  peak_working_set_mb = [math]::Round($peak / 1MB, 1)
}
$json = $result | ConvertTo-Json
if ($Out.Trim().Length -gt 0) { $json | Set-Content -Encoding UTF8 $Out }
$json
