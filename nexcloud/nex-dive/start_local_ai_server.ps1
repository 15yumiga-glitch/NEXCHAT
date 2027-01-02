$ErrorActionPreference = "Stop"
$ServerPath = if ($env:NEX_DIVE_LLAMA_SERVER) { $env:NEX_DIVE_LLAMA_SERVER } else { Join-Path $PSScriptRoot "llama-server.exe" }
$ModelPath = if ($env:NEX_DIVE_MODEL_PATH) { $env:NEX_DIVE_MODEL_PATH } else { Join-Path $PSScriptRoot "models\model.gguf" }
$GpuLayers = if ($env:NEX_DIVE_GPU_LAYERS) { $env:NEX_DIVE_GPU_LAYERS } else { "99" }
$MmprojPath = $env:NEX_DIVE_MMProj_PATH
$LoraAdapterPath = $env:NEX_DIVE_LORA_ADAPTER

if (-not (Test-Path -LiteralPath $ServerPath)) {
    throw "llama-server.exe를 찾을 수 없어. NEX_DIVE_LLAMA_SERVER를 설정하거나 이 폴더에 llama-server.exe를 넣어 줘."
}
if (-not (Test-Path -LiteralPath $ModelPath)) {
    throw "GGUF 모델을 찾을 수 없어. NEX_DIVE_MODEL_PATH를 모델 파일 경로로 설정해 줘."
}

$argsList = @("-m", $ModelPath, "--host", "127.0.0.1", "--port", "8080", "-c", "8192", "-ngl", $GpuLayers, "--alias", "local-model")
if ($MmprojPath) {
    if (-not (Test-Path -LiteralPath $MmprojPath)) { throw "mmproj 파일을 찾을 수 없어: $MmprojPath" }
    $argsList += @("--mmproj", $MmprojPath)
}
if ($LoraAdapterPath) {
    if (-not (Test-Path -LiteralPath $LoraAdapterPath)) { throw "LoRA GGUF 어댑터를 찾을 수 없어: $LoraAdapterPath" }
    $argsList += @("--lora", $LoraAdapterPath)
}

Write-Host "NEX DIVE 로컬 AI 서버 시작"
Write-Host "모델: $ModelPath"
if ($LoraAdapterPath) { Write-Host "NEX LANGUAGE LoRA: $LoraAdapterPath" }
Write-Host "주소: http://127.0.0.1:8080"
Write-Host "종료하려면 Ctrl+C를 눌러."
& $ServerPath @argsList
