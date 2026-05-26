$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"
$python = if (Test-Path $venvPython) { $venvPython } else { "python" }
$npmCommand = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source

if (-not $npmCommand) {
  $npmCommand = (Get-Command npm -ErrorAction Stop).Source
}

function Stop-ProcessTree {
  param([System.Diagnostics.Process] $Process)

  if ($Process -and -not $Process.HasExited) {
    taskkill /PID $Process.Id /T /F | Out-Null
  }
}

function Wait-ForBackend {
  param([System.Diagnostics.Process] $Process)

  for ($attempt = 1; $attempt -le 30; $attempt++) {
    if ($Process.HasExited) {
      throw "Backend server stopped before it was ready."
    }

    try {
      $response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 1
      if ($response.StatusCode -eq 200) {
        return
      }
    }
    catch {
      Start-Sleep -Seconds 1
    }
  }

  throw "Backend server did not become ready at http://127.0.0.1:8000/health."
}

function Assert-BackendPortAvailable {
  try {
    $response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 1
    if ($response.StatusCode -eq 200) {
      throw "Backend already appears to be running on http://127.0.0.1:8000. Stop it before running this command again."
    }
  }
  catch [System.Net.WebException] {
    if ($_.Exception.Response) {
      throw "Port 8000 is already used by another server. Stop that process, then run npm run dev again."
    }
  }
}

Assert-BackendPortAvailable

Write-Host "Starting backend on http://127.0.0.1:8000"
$backend = Start-Process `
  -FilePath $python `
  -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
  -WorkingDirectory $backendDir `
  -NoNewWindow `
  -PassThru

try {
  Wait-ForBackend $backend
}
catch {
  Stop-ProcessTree $backend
  throw
}

Write-Host "Starting frontend on http://localhost:5173"
$frontend = Start-Process `
  -FilePath $npmCommand `
  -ArgumentList @("run", "vite") `
  -WorkingDirectory $frontendDir `
  -NoNewWindow `
  -PassThru

try {
  while (-not $backend.HasExited -and -not $frontend.HasExited) {
    Start-Sleep -Seconds 1
  }
}
finally {
  foreach ($process in @($backend, $frontend)) {
    Stop-ProcessTree $process
  }
}
