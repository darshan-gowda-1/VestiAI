param(
  [Parameter(Mandatory=$true)]
  [string]$ComfyRoot
)
$ErrorActionPreference = "Stop"
$ComfyRoot = (Resolve-Path $ComfyRoot).Path
$customNodes = Join-Path $ComfyRoot "ComfyUI\custom_nodes"
if (!(Test-Path $customNodes)) {
  $customNodes = Join-Path $ComfyRoot "custom_nodes"
}
if (!(Test-Path $customNodes)) {
  throw "Could not find custom_nodes under $ComfyRoot."
}
$plugin = Join-Path $customNodes "ComfyUI_CatVTON_Wrapper"
if (!(Test-Path $plugin)) {
  git clone https://github.com/chflame163/ComfyUI_CatVTON_Wrapper.git $plugin
} else {
  Write-Host "Wrapper already exists; pulling latest changes..."
  git -C $plugin pull
}
$py = Join-Path $ComfyRoot "python_embeded\python.exe"
if (!(Test-Path $py)) {
  $py = Join-Path (Split-Path $customNodes -Parent) "python_embeded\python.exe"
}
if (!(Test-Path $py)) {
  throw "ComfyUI embedded Python not found."
}
Write-Host "Installing wrapper requirements into ComfyUI embedded Python..."
& $py -s -m pip install -r (Join-Path $plugin "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip dependency installation failed." }
$modelDir = Join-Path (Split-Path $customNodes -Parent) "models\CatVTON"
New-Item -ItemType Directory -Force -Path $modelDir | Out-Null
Write-Host "ComfyUI_CatVTON_Wrapper ready. Place CatVTON model files in: $modelDir"
