# Build a sanitized inventory of the uncommitted CORE-AI / Results / Reports work.
# Read-only with respect to the repository: it hashes files and reads Git state,
# and writes only under snapshots/core_checkpoint_1/.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
Set-Location $repo
$outDir = Join-Path $repo 'snapshots\core_checkpoint_1'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Get-Owner([string]$path) {
    switch -Regex ($path) {
        '^CORE_AI_1_' { return 'CORE-AI-1' }
        '^CORE_AI_2_' { return 'CORE-AI-2' }
        '^CORE_AI_3_' { return 'CORE-AI-3' }
        '^CORE_AI_4_' { return 'CORE-AI-4' }
        '^CORE_AI_5_' { return 'CORE-AI-5' }
        '^CORE_AI_6R_' { return 'CORE-AI-6R' }
        '^CORE_AI_6_' { return 'CORE-AI-6' }
        '^CORE_AI_7_' { return 'CORE-AI-7' }
        '^CORE_AI_8_' { return 'CORE-AI-8' }
        '^CORE_Q8_' { return 'CORE-Q8' }
        '^CORE_Q9_' { return 'CORE-Q9' }
        '^CORE_RESULTS_9_' { return 'CORE-RESULTS-9' }
        '^CORE_REPORTS_1_' { return 'CORE-REPORTS-1' }
        '^snapshots/core_ai_1/' { return 'CORE-AI-1' }
        '^snapshots/core_ai_2/' { return 'CORE-AI-2' }
        '^snapshots/core_ai_3/' { return 'CORE-AI-3' }
        '^snapshots/core_ai_4/' { return 'CORE-AI-4' }
        '^snapshots/core_ai_5/' { return 'CORE-AI-5' }
        '^snapshots/core_ai_6r/' { return 'CORE-AI-6R' }
        '^snapshots/core_ai_6/' { return 'CORE-AI-6' }
        '^snapshots/core_ai_7/' { return 'CORE-AI-7' }
        '^snapshots/core_ai_8/' { return 'CORE-AI-8' }
        '^snapshots/core_q8/' { return 'CORE-Q8' }
        '^snapshots/core_q9/' { return 'CORE-Q9' }
        '^snapshots/core_results_9/' { return 'CORE-RESULTS-9' }
        '^snapshots/core_reports_1/' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/tests/test_core_ai_6' { return 'CORE-AI-6' }
        '^bim_review_engine/tests/test_core_reports_1' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/tests/(test_core_q8|_core_q8)' { return 'CORE-Q8' }
        '^desktop/src/assistant_context\.ts$' { return 'CORE-AI-6' }
        '^desktop/scripts/assistant_context_test\.mjs$' { return 'CORE-AI-6' }
        '^AGENTS\.md$' { return 'CORE-AI-5,CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8,CORE-RESULTS-9,CORE-REPORTS-1' }
        '^ARCHITECTURE\.md$' { return 'CORE-AI-4,CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8,CORE-REPORTS-1' }
        '^README\.md$' { return 'CORE-AI-4,CORE-AI-5,CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8,CORE-RESULTS-9,CORE-REPORTS-1' }
        '^TESTING\.md$' { return 'CORE-AI-5,CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8,CORE-RESULTS-9,CORE-REPORTS-1' }
        '^CHANGELOG\.md$' { return 'CORE-AI-5,CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8,CORE-RESULTS-9,CORE-REPORTS-1' }
        '^BUILD\.md$' { return 'CORE-AI-6' }
        '^build_release\.ps1$' { return 'CORE-AI-6' }
        '^desktop/bridge/bim_bridge\.py$' { return 'CORE-AI-6' }
        '^desktop/package\.json$' { return 'CORE-AI-6' }
        '^desktop/scripts/assistant_contract_test\.mjs$' { return 'CORE-AI-6' }
        '^desktop/scripts/assistant_state_test\.mjs$' { return 'CORE-AI-6' }
        '^desktop/scripts/layout_contract_test\.mjs$' { return 'CORE-AI-6,CORE-AI-7,CORE-AI-8' }
        '^desktop/src-tauri/src/commands\.rs$' { return 'CORE-AI-6' }
        '^desktop/src/api\.ts$' { return 'CORE-AI-6' }
        '^desktop/src/assistant_state\.ts$' { return 'CORE-AI-6' }
        '^desktop/src/i18n\.ts$' { return 'CORE-AI-6,CORE-AI-7,CORE-AI-8' }
        '^desktop/src/styles/components\.css$' { return 'CORE-AI-6' }
        '^desktop/src/types\.ts$' { return 'CORE-AI-6' }
        '^desktop/src/views/nidurstodur\.ts$' { return 'CORE-AI-6,CORE-AI-6R,CORE-AI-7,CORE-AI-8' }
        '^bim_review_engine/bim_engine/report_pdf\.py$' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/bim_engine/review_contract\.py$' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/bim_engine/review_assistant\.py$' { return 'CORE-AI-6' }
        '^bim_review_engine/tests/test_core_q7_comparison_relationship_truth\.py$' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/tests/test_phase23_release_integration\.py$' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/tests/test_stage4b_p1_provenance\.py$' { return 'CORE-REPORTS-1' }
        '^bim_review_engine/tests/test_wp6_review_assistant\.py$' { return 'CORE-AI-6' }
        default { return 'UNATTRIBUTED' }
    }
}

function Get-Role([string]$path) {
    if ($path -match '^snapshots/') {
        if ($path -match '/README\.md$') { return 'evidence_index' }
        if ($path -match '/tools/') { return 'evidence_tool' }
        if ($path -match '/tests/') { return 'test' }
        if ($path -match '\.png$') { return 'rendered_evidence' }
        if ($path -match '\.(txt|log)$') { return 'evidence_text' }
        if ($path -match '\.json$') { return 'evidence_json' }
        return 'evidence'
    }
    if ($path -match '^bim_review_engine/tests/') { return 'regression_test' }
    if ($path -match '^desktop/scripts/') { return 'contract_test' }
    if ($path -match '^(CORE_|README|AGENTS|ARCHITECTURE|BUILD|TESTING|CHANGELOG|DEVELOPMENT|OPERATIONS|SECURITY|RELEASING|GIT_WORKFLOW|ENGINEERING_SKILLS|DEMO)') { return 'documentation' }
    if ($path -match '\.(py|ts|rs|ps1|mjs|css|json)$') { return 'production_source' }
    return 'other'
}

function Get-Confidentiality([string]$path) {
    if ($path -in @(
        'snapshots/core_ai_2/benchmark_manifest.json',
        'snapshots/core_ai_2/task_selection_analysis.json'
    )) { return 'blocked:report-explicitly-forbids-commit' }
    if ($path -match '^snapshots/core_ai_(2|3)/' -and $path -match '\.json$') {
        $text = Get-Content -LiteralPath $path -Raw
        if ($text -match 'C50[0-9]{3}') { return 'review:contains-drawing-derived-identifiers' }
    }
    if ($path -match '^snapshots/.*\.(json|txt|md)$') {
        $text = Get-Content -LiteralPath $path -Raw
        if ($text -match 'C:\\(Users|Users\\goe|Users\\goe\\wp3_vlm_benchmark)') {
            return 'review:contains-local-absolute-paths'
        }
    }
    return 'none'
}

# The checkpoint evidence itself is not part of the pre-existing work inventory.
$statusLines = @(git status --porcelain=v1 -uall | Where-Object { $_ -notmatch 'snapshots/core_checkpoint_1/' -and $_ -notmatch 'CORE_CHECKPOINT_1_UNCOMMITTED_WORK_INVENTORY\.md' })
$items = @()
foreach ($line in $statusLines) {
    $code = $line.Substring(0, 2)
    $path = $line.Substring(3).Replace('\', '/')
    $full = Join-Path $repo ($path.Replace('/', '\'))
    $item = [ordered]@{
        path = $path
        status = $code
        owner = Get-Owner $path
        role = Get-Role $path
        size = if (Test-Path -LiteralPath $full) { (Get-Item -LiteralPath $full).Length } else { 0 }
        sha256 = if (Test-Path -LiteralPath $full -PathType Leaf) { (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash } else { $null }
        confidentiality = if (Test-Path -LiteralPath $full -PathType Leaf) { Get-Confidentiality $path } else { 'none' }
    }
    if ($code -eq ' M') {
        $numstat = @(git diff --numstat -- $path)
        if ($numstat.Count -gt 0 -and $numstat[0] -match '^(\d+)\s+(\d+)\s') {
            $item.added = [int]$Matches[1]
            $item.deleted = [int]$Matches[2]
        }
        $item.shared_file = ($item.owner -match ',')
    }
    $items += [pscustomobject]$item
}

$byOwner = $items | Group-Object owner | Sort-Object Name | ForEach-Object {
    [pscustomobject]@{
        owner = $_.Name
        files = $_.Count
        bytes = ($_.Group | Measure-Object -Property size -Sum).Sum
    }
}

$tmpStatus = Join-Path $env:TEMP 'core_checkpoint_1_status.txt'
$tmpDiff = Join-Path $env:TEMP 'core_checkpoint_1_diff.txt'
$statusLines | Set-Content -LiteralPath $tmpStatus -Encoding UTF8
# `git diff --output` writes the raw diff bytes, so the hash is stable across
# shells and does not depend on PowerShell pipeline encoding.
git diff --output=$tmpDiff
$baseline = [ordered]@{
    generated_at_utc = (Get-Date).ToUniversalTime().ToString('o')
    branch = (git rev-parse --abbrev-ref HEAD).Trim()
    head = (git rev-parse HEAD).Trim()
    head_tree = (git rev-parse 'HEAD^{tree}').Trim()
    head_subject = (git log -1 --format=%s).Trim()
    head_committed_at = (git log -1 --format=%cI).Trim()
    detached = ((git symbolic-ref -q --short HEAD) -eq $null)
    upstream = $null
    tags_at_head = @(git tag --points-at HEAD)
    tracked_modified = @($statusLines | Where-Object { $_.StartsWith(' M') }).Count
    staged = @($statusLines | Where-Object { $_.Substring(0,1) -notin @(' ', '?') }).Count
    untracked = @($statusLines | Where-Object { $_.StartsWith('??') }).Count
    ignored = @(git ls-files --others --ignored --exclude-standard).Count
    working_tree_entries = $statusLines.Count
    untracked_bytes = ($items | Where-Object { $_.status -eq '??' } | Measure-Object -Property size -Sum).Sum
    status_list_sha256 = (Get-FileHash -LiteralPath $tmpStatus -Algorithm SHA256).Hash
    tracked_diff_sha256 = (Get-FileHash -LiteralPath $tmpDiff -Algorithm SHA256).Hash
    toolchain = [ordered]@{
        python = (python --version 2>&1 | Out-String).Trim()
        pytest = (python -m pytest --version 2>&1 | Out-String).Trim()
        node = (node --version 2>&1 | Out-String).Trim()
        npm = (npm --version 2>&1 | Out-String).Trim()
        cargo = (cargo --version 2>&1 | Out-String).Trim()
    }
    by_owner = $byOwner
    operations_not_performed = @(
        'git add', 'git commit', 'git reset', 'git clean', 'git stash', 'git checkout',
        'git push', 'git tag', 'package', 'install', 'distribute'
    )
    installed_data_touched = $false
    provider_or_network_request_made = $false
}
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText(
    (Join-Path $outDir 'repository-baseline.json'),
    ($baseline | ConvertTo-Json -Depth 8),
    $utf8NoBom
)

$inventory = [ordered]@{
    generated_at_utc = (Get-Date).ToUniversalTime().ToString('o')
    total = $items.Count
    by_status = ($items | Group-Object status | Sort-Object Name | ForEach-Object {
        [pscustomobject]@{ status = $_.Name; files = $_.Count }
    })
    items = $items
}
[System.IO.File]::WriteAllText(
    (Join-Path $outDir 'uncommitted-inventory.json'),
    ($inventory | ConvertTo-Json -Depth 6),
    $utf8NoBom
)

Write-Output ("inventory files: {0}; modified: {1}; untracked: {2}" -f $items.Count, $baseline.tracked_modified, $baseline.untracked)
Write-Output ("status hash: {0}" -f $baseline.status_list_sha256)
Write-Output ("diff hash: {0}" -f $baseline.tracked_diff_sha256)
$byOwner | Format-Table -AutoSize
