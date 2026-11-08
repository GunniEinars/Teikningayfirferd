# Offline OCR packaging guards and qualification-marker handling.
#
# The normal engine freeze is native-only. OCR is collected only when
# ``build_release.ps1 -QualificationOcr`` sets ``BIM_OCR_PACKAGING=1`` for the
# PyInstaller spec. The frozen engine refuses OCR unless the staged engine
# contains the explicit ``QUALIFICATION_AUTHORIZED`` marker; that marker is
# written only into the staged qualification engine, never into the source tree
# or an ordinary release.
#
# Dot-sourced by build_release.ps1 and exercised by ocr_packaging.tests.ps1.

Set-StrictMode -Version Latest

$script:OcrMarkerFileName = 'QUALIFICATION_AUTHORIZED'
$script:OcrMarkerVersion = '1.1.0'
$script:OcrMarkerKind = 'bim-ocr-qualification-authorization'
$script:OcrBuildSwitch = '-QualificationOcr'
$script:OcrReleaseBuildSwitch = '-ReleaseOcr'
$script:OcrBuildSwitchByChannel = @{
    qualification = $script:OcrBuildSwitch
    pilot         = $script:OcrBuildSwitch
    release       = $script:OcrReleaseBuildSwitch
}
$script:OcrModelManifestName = 'manifest.json'
$script:OcrPackagingEnvName = 'BIM_OCR_PACKAGING'

function Get-OcrModelDir {
    param([Parameter(Mandatory)][string]$EngineDir)
    # PyInstaller 6 onedir uses an ``_internal`` contents directory; older
    # layouts placed data beside the executable. Support both without guessing
    # outside the engine tree.
    $candidates = @(
        (Join-Path $EngineDir "_internal\bim_engine\ocr_models"),
        (Join-Path $EngineDir "bim_engine\ocr_models")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath (Join-Path $candidate $script:OcrModelManifestName)) {
            return $candidate
        }
    }
    throw ("REFUSED: the frozen engine has no bundled OCR model directory " +
           "(expected _internal\bim_engine\ocr_models or bim_engine\ocr_models).")
}

function Get-OcrMarkerPath {
    param([Parameter(Mandatory)][string]$EngineDir)
    return (Join-Path (Get-OcrModelDir -EngineDir $EngineDir) $script:OcrMarkerFileName)
}

function Get-OcrModelManifest {
    param([Parameter(Mandatory)][string]$EngineDir)
    $modelDir = Get-OcrModelDir -EngineDir $EngineDir
    $manifestPath = Join-Path $modelDir $script:OcrModelManifestName
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    return [pscustomobject]@{
        Path     = $manifestPath
        ModelDir = $modelDir
        Raw      = $manifest
    }
}

function Get-OcrCompositeModelSha256 {
    param([Parameter(Mandatory)] $Manifest)
    $parts = @(
        [string]$Manifest.manifest_id,
        [string]$Manifest.engine.id,
        [string]$Manifest.engine.version,
        [string]$Manifest.engine.runtime,
        [string]$Manifest.engine.runtime_version
    )
    $names = @($Manifest.models.PSObject.Properties.Name | Sort-Object)
    foreach ($name in $names) {
        $parts += ("{0}:{1}" -f $name, [string]$Manifest.models.$name.sha256)
    }
    $payload = ($parts -join '|')
    $sha = [Security.Cryptography.SHA256]::Create()
    $digest = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($payload))
    return (($digest | ForEach-Object { $_.ToString('x2') }) -join '').ToUpperInvariant()
}

function Assert-OcrFrozenPayload {
    param([Parameter(Mandatory)][string]$EngineDir)
    if (-not (Test-Path -LiteralPath (Join-Path $EngineDir "bim_bridge.exe"))) {
        throw "REFUSED: frozen engine executable is missing: $EngineDir\bim_bridge.exe"
    }
    $manifest = Get-OcrModelManifest -EngineDir $EngineDir
    $models = @()
    foreach ($name in @($manifest.Raw.models.PSObject.Properties.Name | Sort-Object)) {
        $spec = $manifest.Raw.models.$name
        $path = Join-Path $manifest.ModelDir ([string]$spec.file)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "REFUSED: bundled OCR model is missing: $path"
        }
        $item = Get-Item -LiteralPath $path
        if ([long]$item.Length -ne [long]$spec.size_bytes) {
            throw "REFUSED: bundled OCR model size mismatch: $path"
        }
        $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
        if ($hash -ne ([string]$spec.sha256).ToUpperInvariant()) {
            throw "REFUSED: bundled OCR model SHA-256 mismatch: $path"
        }
        $models += [pscustomobject]@{
            key        = [string]$name
            model_id   = [string]$spec.model_id
            file       = [string]$spec.file
            bytes      = [long]$item.Length
            sha256     = $hash
            path       = $path
        }
    }
    foreach ($name in @('LICENSE-APACHE-2.0.txt', 'MODEL_LICENSES.md')) {
        if (-not (Test-Path -LiteralPath (Join-Path $manifest.ModelDir $name) -PathType Leaf)) {
            throw "REFUSED: bundled OCR licence/notice is missing: $name"
        }
    }
    $config = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'config.yaml' |
        Where-Object { $_.FullName -match '[\\/]rapidocr[\\/]config\.yaml$' })
    if ($config.Count -lt 1) {
        throw "REFUSED: rapidocr config.yaml is not bundled in the frozen engine."
    }
    $defaultModels = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'default_models.yaml' |
        Where-Object { $_.FullName -match '[\\/]rapidocr[\\/]default_models\.yaml$' })
    if ($defaultModels.Count -lt 1) {
        throw "REFUSED: rapidocr default_models.yaml is not bundled in the frozen engine."
    }
    $requiredDlls = @(
        'onnxruntime.dll',
        'onnxruntime_providers_shared.dll',
        'onnxruntime_pybind11_state.pyd',
        'cv2.pyd'
    )
    $dllEvidence = @()
    foreach ($name in $requiredDlls) {
        $found = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter $name)
        if ($found.Count -lt 1) {
            throw "REFUSED: required frozen runtime binary is missing: $name"
        }
        $dllEvidence += [pscustomobject]@{
            name  = $name
            path  = $found[0].FullName
            bytes = [long]$found[0].Length
            sha256 = (Get-FileHash -LiteralPath $found[0].FullName -Algorithm SHA256).Hash
        }
    }
    $pillow = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter '_imaging*.pyd')
    if ($pillow.Count -lt 1) {
        throw "REFUSED: Pillow _imaging extension is not bundled in the frozen engine."
    }
    $ffmpeg = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'opencv_videoio_ffmpeg*.dll')
    $engineExe = Join-Path $EngineDir "bim_bridge.exe"
    return [pscustomobject]@{
        engine_dir                 = $EngineDir
        engine_executable          = $engineExe
        engine_executable_sha256   = (Get-FileHash -LiteralPath $engineExe -Algorithm SHA256).Hash
        model_dir                  = $manifest.ModelDir
        manifest_path              = $manifest.Path
        manifest_version           = [string]$manifest.Raw.manifest_version
        manifest_id                = [string]$manifest.Raw.manifest_id
        engine_version             = [string]$manifest.Raw.engine.version
        runtime_version            = [string]$manifest.Raw.engine.runtime_version
        execution_provider         = [string]$manifest.Raw.engine.execution_provider
        composite_model_sha256     = Get-OcrCompositeModelSha256 -Manifest $manifest.Raw
        models                     = $models
        runtime_binaries           = $dllEvidence
        pillow_extension           = $pillow[0].FullName
        opencv_ffmpeg_present      = ($ffmpeg.Count -gt 0)
        rapidocr_config            = $config[0].FullName
        rapidocr_default_models    = $defaultModels[0].FullName
    }
}

function Write-OcrQualificationMarker {
    param(
        [Parameter(Mandatory)][string]$EngineDir,
        [Parameter(Mandatory)][string]$QualificationId,
        [Parameter(Mandatory)][string]$SourceCommit,
        [Parameter(Mandatory)][string]$BuildId,
        [ValidateSet('qualification', 'pilot', 'release')][string]$Channel = 'qualification'
    )
    $payload = Assert-OcrFrozenPayload -EngineDir $EngineDir
    $markerPath = Get-OcrMarkerPath -EngineDir $EngineDir
    if (Test-Path -LiteralPath $markerPath) {
        throw "REFUSED: an OCR qualification marker already exists: $markerPath"
    }
    $buildSwitch = $script:OcrBuildSwitchByChannel[$Channel]
    $marker = [ordered]@{
        kind                     = $script:OcrMarkerKind
        marker_version           = $script:OcrMarkerVersion
        qualification_id         = $QualificationId
        build_id                 = $BuildId
        source_commit            = $SourceCommit
        created_at_utc           = (Get-Date).ToUniversalTime().ToString('o')
        build_switch             = $buildSwitch
        manifest_version         = $payload.manifest_version
        manifest_id              = $payload.manifest_id
        composite_model_sha256   = $payload.composite_model_sha256
        engine                   = 'rapidocr'
        engine_version           = $payload.engine_version
        runtime                  = 'onnxruntime'
        runtime_version          = $payload.runtime_version
        execution_provider       = $payload.execution_provider
        engine_executable_sha256 = $payload.engine_executable_sha256
        models                   = @($payload.models | ForEach-Object {
            [ordered]@{
                key        = $_.key
                model_id   = $_.model_id
                file       = $_.file
                size_bytes = $_.bytes
                sha256     = $_.sha256
            }
        })
    }
    $temporary = $markerPath + '.tmp'
    $json = $marker | ConvertTo-Json -Depth 6
    [IO.File]::WriteAllText($temporary, $json, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temporary -Destination $markerPath
    return [pscustomobject]@{
        path   = $markerPath
        sha256 = (Get-FileHash -LiteralPath $markerPath -Algorithm SHA256).Hash
        data   = $marker
    }
}

function Assert-NoOcrQualificationMarker {
    param([Parameter(Mandatory)][string]$EngineDir)
    $candidates = @(
        (Join-Path $EngineDir "_internal\bim_engine\ocr_models"),
        (Join-Path $EngineDir "bim_engine\ocr_models")
    )
    foreach ($modelDir in $candidates) {
        $markerPath = Join-Path $modelDir $script:OcrMarkerFileName
        if (Test-Path -LiteralPath $markerPath) {
            throw ("REFUSED: a normal (non-OCR-qualification) engine contains the " +
                   "OCR qualification marker: $markerPath")
        }
    }
}

function Get-OcrQualificationEvidence {
    param([Parameter(Mandatory)][string]$EngineDir)
    $markerPath = Get-OcrMarkerPath -EngineDir $EngineDir
    if (-not (Test-Path -LiteralPath $markerPath -PathType Leaf)) {
        throw "REFUSED: the OCR qualification marker is missing: $markerPath"
    }
    $marker = Get-Content -LiteralPath $markerPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $payload = Assert-OcrFrozenPayload -EngineDir $EngineDir
    return [pscustomobject]@{
        marker_path              = $markerPath
        marker_sha256            = (Get-FileHash -LiteralPath $markerPath -Algorithm SHA256).Hash
        marker                   = $marker
        payload                  = $payload
    }
}

# Validate the marker that was just written against the staged payload and the
# packaged-build contract. This is the build-time counterpart of the runtime
# validator; it is not the independent trust anchor (that is the source-
# controlled Python approval record checked by the frozen runtime).
function Assert-OcrQualificationMarker {
    param(
        [Parameter(Mandatory)][string]$EngineDir,
        [ValidateSet('', 'qualification', 'pilot', 'release')][string]$Channel = ''
    )
    $evidence = Get-OcrQualificationEvidence -EngineDir $EngineDir
    $marker = $evidence.marker
    $payload = $evidence.payload
    if ([string]$marker.kind -ne $script:OcrMarkerKind) {
        throw "REFUSED: OCR qualification marker kind is invalid."
    }
    if ([string]$marker.marker_version -ne $script:OcrMarkerVersion) {
        throw "REFUSED: OCR qualification marker version is invalid."
    }
    if ([string]::IsNullOrWhiteSpace($Channel)) {
        if ($script:OcrBuildSwitchByChannel.Values -notcontains [string]$marker.build_switch) {
            throw "REFUSED: OCR qualification marker build switch is invalid."
        }
    } else {
        $expectedSwitch = $script:OcrBuildSwitchByChannel[$Channel]
        if ([string]$marker.build_switch -ne $expectedSwitch) {
            throw ("REFUSED: OCR qualification marker build switch '$($marker.build_switch)' " +
                   "does not match the requested '$Channel' channel ('$expectedSwitch').")
        }
    }
    if ([string]$marker.manifest_version -ne [string]$payload.manifest_version) {
        throw "REFUSED: OCR qualification marker manifest version does not match the payload."
    }
    if ([string]$marker.manifest_id -ne [string]$payload.manifest_id) {
        throw "REFUSED: OCR qualification marker manifest id does not match the payload."
    }
    if (([string]$marker.composite_model_sha256).ToUpperInvariant() -ne
        ([string]$payload.composite_model_sha256).ToUpperInvariant()) {
        throw "REFUSED: OCR qualification marker composite digest does not match the payload."
    }
    if ([string]$marker.engine_executable_sha256 -ne [string]$payload.engine_executable_sha256) {
        throw "REFUSED: OCR qualification marker engine executable digest does not match the staged engine."
    }
    if (@($marker.models).Count -ne @($payload.models).Count) {
        throw "REFUSED: OCR qualification marker model count does not match the payload."
    }
    $markerModels = @{}
    foreach ($entry in @($marker.models)) {
        $key = [string]$entry.key
        if ($markerModels.ContainsKey($key)) {
            throw "REFUSED: OCR qualification marker repeats model '$key'."
        }
        $markerModels[$key] = $entry
    }
    foreach ($model in @($payload.models)) {
        if (-not $markerModels.ContainsKey([string]$model.key)) {
            throw "REFUSED: OCR qualification marker is missing model '$($model.key)'."
        }
        $entry = $markerModels[[string]$model.key]
        if ([string]$entry.model_id -ne [string]$model.model_id) {
            throw "REFUSED: OCR qualification marker model id mismatch for '$($model.key)'."
        }
        if ([string]$entry.file -ne [string]$model.file) {
            throw "REFUSED: OCR qualification marker model file mismatch for '$($model.key)'."
        }
        if ([string]$entry.sha256 -ne [string]$model.sha256) {
            throw "REFUSED: OCR qualification marker model digest mismatch for '$($model.key)'."
        }
        if ([long]$entry.size_bytes -ne [long]$model.bytes) {
            throw "REFUSED: OCR qualification marker model size mismatch for '$($model.key)'."
        }
    }
    return $evidence
}

# A native-only frozen engine must not contain the OCR runtime, model payload,
# marker or OCR-only configuration even when the freeze interpreter has those
# packages installed. The spec's explicit excludes are the primary control;
# this is the post-freeze package-boundary assertion.
function Assert-NativeOnlyFrozenEngine {
    param([Parameter(Mandatory)][string]$EngineDir)
    Assert-NoOcrQualificationMarker -EngineDir $EngineDir
    if (-not (Test-Path -LiteralPath (Join-Path $EngineDir "bim_bridge.exe") -PathType Leaf)) {
        throw "REFUSED: native frozen engine executable is missing: $EngineDir\bim_bridge.exe"
    }
    $forbiddenPackageNames = @(
        'rapidocr', 'onnxruntime', 'cv2', 'PIL', 'pyclipper', 'omegaconf',
        'yaml', 'colorlog', 'tqdm', 'networkx', 'tabulate', 'flatbuffers',
        'requests', 'urllib3', 'certifi', 'charset_normalizer', 'idna', 'six'
    )
    $hits = @()
    foreach ($name in $forbiddenPackageNames) {
        $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -Directory -Filter $name -ErrorAction SilentlyContinue |
            ForEach-Object { $_.FullName })
        $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter "$name.py" -ErrorAction SilentlyContinue |
            ForEach-Object { $_.FullName })
        $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter "$name.pyd" -ErrorAction SilentlyContinue |
            ForEach-Object { $_.FullName })
        $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter "$name.dll" -ErrorAction SilentlyContinue |
            ForEach-Object { $_.FullName })
    }
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -Directory -Filter 'ocr_models' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter '*.onnx' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'default_models.yaml' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'opencv_videoio_ffmpeg*.dll' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter '_imaging*.pyd' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits += @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File -Filter 'onnxruntime_providers_shared.dll' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
    $hits = @($hits | Sort-Object -Unique)
    if ($hits.Count -gt 0) {
        throw ("REFUSED: native-only frozen engine contains OCR runtime/model resources: " +
               ($hits -join '; '))
    }
    $files = @(Get-ChildItem -LiteralPath $EngineDir -Recurse -File)
    $bytes = ($files | Measure-Object -Property Length -Sum).Sum
    return [pscustomobject]@{
        mode                 = 'native-only'
        engine_dir           = $EngineDir
        files                = $files.Count
        uncompressed_bytes   = [long]$bytes
        forbidden_resources  = @()
        checked_package_names = $forbiddenPackageNames
        marker_present       = $false
        ocr_models_present   = $false
    }
}
