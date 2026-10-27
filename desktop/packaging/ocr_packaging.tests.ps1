# Offline, non-destructive tests for the frozen OCR packaging guards.
#
# These tests create a tiny synthetic engine tree in the system temp directory.
# They do not build, install, download or touch production data.

Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot 'ocr_packaging.ps1')

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "ASSERTION FAILED: $Message" }
}

function Assert-Throws {
    param([scriptblock]$Action, [string]$Message)
    $threw = $false
    try { & $Action } catch { $threw = $true }
    if (-not $threw) { throw "ASSERTION FAILED: expected a refusal: $Message" }
}

function New-OcrEngineFixture {
    param([string]$Root)
    $engine = Join-Path $Root 'engine'
    $modelDir = Join-Path $engine '_internal\bim_engine\ocr_models'
    $models = Join-Path $modelDir 'models'
    foreach ($dir in @(
        $engine,
        $models,
        (Join-Path $engine '_internal\rapidocr'),
        (Join-Path $engine '_internal\onnxruntime\capi'),
        (Join-Path $engine '_internal\cv2'),
        (Join-Path $engine '_internal\PIL')
    )) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    [IO.File]::WriteAllText((Join-Path $engine 'bim_bridge.exe'), 'synthetic exe')
    $modelPath = Join-Path $models 'tiny.onnx'
    [IO.File]::WriteAllBytes($modelPath, [Text.Encoding]::UTF8.GetBytes('synthetic-model-bytes'))
    $hash = (Get-FileHash -LiteralPath $modelPath -Algorithm SHA256).Hash
    $size = (Get-Item -LiteralPath $modelPath).Length
    $manifest = [ordered]@{
        manifest_version = '1.0.0'
        manifest_id = 'synthetic-test-manifest'
        engine = [ordered]@{
            id = 'rapidocr'
            version = '3.10.0'
            runtime = 'onnxruntime'
            runtime_version = '1.31.0'
            execution_provider = 'CPUExecutionProvider'
        }
        models = [ordered]@{
            det = [ordered]@{
                model_id = 'synthetic-det'
                file = 'models/tiny.onnx'
                sha256 = $hash
                size_bytes = $size
                task = 'det'
                format = 'onnx'
            }
        }
    }
    [IO.File]::WriteAllText(
        (Join-Path $modelDir 'manifest.json'),
        ($manifest | ConvertTo-Json -Depth 6),
        (New-Object Text.UTF8Encoding($false))
    )
    foreach ($name in @('LICENSE-APACHE-2.0.txt', 'MODEL_LICENSES.md')) {
        [IO.File]::WriteAllText((Join-Path $modelDir $name), 'synthetic notice')
    }
    [IO.File]::WriteAllText((Join-Path $engine '_internal\rapidocr\config.yaml'), 'Global: {}')
    [IO.File]::WriteAllText((Join-Path $engine '_internal\rapidocr\default_models.yaml'), 'model_routes: {}')
    foreach ($name in @('onnxruntime.dll', 'onnxruntime_providers_shared.dll', 'onnxruntime_pybind11_state.pyd')) {
        [IO.File]::WriteAllText((Join-Path $engine ('_internal\onnxruntime\capi\' + $name)), 'synthetic runtime')
    }
    [IO.File]::WriteAllText((Join-Path $engine '_internal\cv2\cv2.pyd'), 'synthetic cv2')
    [IO.File]::WriteAllText((Join-Path $engine '_internal\cv2\opencv_videoio_ffmpeg500_64.dll'), 'synthetic ffmpeg')
    [IO.File]::WriteAllText((Join-Path $engine '_internal\PIL\_imaging.cp312-win_amd64.pyd'), 'synthetic pillow')
    return [pscustomobject]@{
        root = $Root
        engine = $engine
        model_dir = $modelDir
        model_path = $modelPath
    }
}

$root = Join-Path $env:TEMP ("kilo\ocr-packaging-tests-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $root | Out-Null
try {
    Write-Host 'Scenario A: synthetic frozen payload is verified'
    $fixture = New-OcrEngineFixture -Root (Join-Path $root 'valid')
    $payload = Assert-OcrFrozenPayload -EngineDir $fixture.engine
    Assert-True ($payload.models.Count -eq 1) 'one model is verified'
    Assert-True ($payload.execution_provider -eq 'CPUExecutionProvider') 'manifest records CPU execution'
    Assert-True ($payload.runtime_binaries.Count -eq 4) 'the three ONNX Runtime binaries and cv2.pyd are present'
    Assert-True ($payload.opencv_ffmpeg_present) 'the OpenCV ffmpeg payload is present'
    $manifest = Get-OcrModelManifest -EngineDir $fixture.engine
    Assert-True ((Get-OcrCompositeModelSha256 -Manifest $manifest.Raw).Length -eq 64) 'composite digest is SHA-256'

    Write-Host 'Scenario B: the qualification marker is explicit and scoped'
    Assert-NoOcrQualificationMarker -EngineDir $fixture.engine
    $marker = Write-OcrQualificationMarker -EngineDir $fixture.engine `
        -QualificationId 'synthetic-qual' -SourceCommit 'abc1234' -BuildId 'qual-synthetic'
    Assert-True (Test-Path -LiteralPath $marker.path) 'the marker was written'
    Assert-True ($marker.sha256.Length -eq 64) 'the marker has a SHA-256'
    Assert-True ($marker.data.marker_version -eq '1.1.0') 'the marker schema is current'
    Assert-True ($marker.data.engine_executable_sha256.Length -eq 64) 'the marker binds the staged executable'
    $evidence = Get-OcrQualificationEvidence -EngineDir $fixture.engine
    Assert-True ($evidence.marker.qualification_id -eq 'synthetic-qual') 'the marker carries the qualification id'
    Assert-True ($evidence.payload.manifest_id -eq 'synthetic-test-manifest') 'the payload is re-verified'
    Assert-True ((Assert-OcrQualificationMarker -EngineDir $fixture.engine).marker.marker_version -eq '1.1.0') 'the marker matches the payload'
    Assert-Throws { Assert-NoOcrQualificationMarker -EngineDir $fixture.engine } 'a marked engine is refused as normal'

    Write-Host 'Scenario C: missing/corrupt models fail closed'
    $broken = New-OcrEngineFixture -Root (Join-Path $root 'broken')
    Remove-Item -LiteralPath $broken.model_path -Force
    Assert-Throws { Assert-OcrFrozenPayload -EngineDir $broken.engine } 'a missing model is refused'
    $corrupt = New-OcrEngineFixture -Root (Join-Path $root 'corrupt')
    [IO.File]::WriteAllText($corrupt.model_path, 'different-model-bytes')
    Assert-Throws { Assert-OcrFrozenPayload -EngineDir $corrupt.engine } 'a hash-mismatched model is refused'

    Write-Host 'Scenario D: a native-only engine has no marker surface'
    $native = Join-Path $root 'native'
    New-Item -ItemType Directory -Force -Path $native | Out-Null
    [IO.File]::WriteAllText((Join-Path $native 'bim_bridge.exe'), 'synthetic native exe')
    Assert-NoOcrQualificationMarker -EngineDir $native
    Assert-Throws { Assert-OcrFrozenPayload -EngineDir $native } 'a native-only engine is not an OCR payload'
    $nativeEvidence = Assert-NativeOnlyFrozenEngine -EngineDir $native
    Assert-True ($nativeEvidence.mode -eq 'native-only') 'the native package boundary is recorded'
    Assert-True ($nativeEvidence.forbidden_resources.Count -eq 0) 'the native engine has no OCR resources'
    Assert-Throws { Assert-NativeOnlyFrozenEngine -EngineDir $fixture.engine } 'an OCR payload is refused as a native-only engine'

    Write-Host 'Scenario E: a tampered marker is refused'
    [IO.File]::WriteAllText($marker.path, '')
    Assert-Throws { Assert-OcrQualificationMarker -EngineDir $fixture.engine } 'an empty marker is refused'
    [IO.File]::WriteAllText($marker.path, '{"kind":"forged"}')
    Assert-Throws { Assert-OcrQualificationMarker -EngineDir $fixture.engine } 'a forged marker is refused'

    Write-Host 'Scenario F: release and qualification authorities are distinct'
    $release = New-OcrEngineFixture -Root (Join-Path $root 'release')
    $releaseMarker = Write-OcrQualificationMarker -EngineDir $release.engine `
        -QualificationId '0.8.0' -SourceCommit 'abc1234' -BuildId '0.8.0' -Channel release
    Assert-True ($releaseMarker.data.build_switch -eq '-ReleaseOcr') 'the release build switch is recorded'
    Assert-True ((Assert-OcrQualificationMarker -EngineDir $release.engine -Channel release).marker.build_switch -eq '-ReleaseOcr') 'the release marker validates for release'
    Assert-Throws { Assert-OcrQualificationMarker -EngineDir $release.engine -Channel qualification } 'a release marker is refused for qualification'
    $releaseDocument = Get-Content -LiteralPath $releaseMarker.path -Raw -Encoding UTF8 | ConvertFrom-Json
    $releaseDocument.build_switch = '-QualificationOcr'
    [IO.File]::WriteAllText($releaseMarker.path, ($releaseDocument | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding($false)))
    Assert-Throws { Assert-OcrQualificationMarker -EngineDir $release.engine -Channel release } 'a relabelled release marker is refused'
    Assert-Throws { Assert-OcrQualificationMarker -EngineDir $fixture.engine -Channel release } 'a development marker is refused for release'

    Write-Host 'All OCR packaging guard scenarios passed.'
}
finally {
    if (Test-Path -LiteralPath $root) {
        Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
    }
}
