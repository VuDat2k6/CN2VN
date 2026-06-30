$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Import-DotEnv($path) {
    if (-not (Test-Path $path)) {
        Write-Host "No .env file found. Using shell environment and built-in defaults." -ForegroundColor Yellow
        return
    }
    Get-Content $path | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
            return
        }
        $parts = $line.Split("=", 2)
        $name = $parts[0].Trim()
        $value = $parts[1].Trim().Trim('"').Trim("'")
        if ($name) {
            Set-Item -Path "Env:$name" -Value $value
        }
    }
}

function Get-EnvInt($name, $fallback) {
    $value = [Environment]::GetEnvironmentVariable($name)
    if ([string]::IsNullOrWhiteSpace($value)) {
        return $fallback
    }
    try {
        return [int]$value
    } catch {
        Write-Host "$name=$value is not a valid port. Using $fallback." -ForegroundColor Yellow
        return $fallback
    }
}

function Assert-Command($name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        throw "$name is not available on PATH."
    }
}

function Assert-DockerReady() {
    Assert-Command "docker"
    docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "Docker daemon is not reachable. Start Docker Desktop, then run .\dev-start.ps1 again."
    }
}

function Get-ListeningProcess($port) {
    $connection = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq $port } |
        Select-Object -First 1
    if (-not $connection) {
        return $null
    }
    return Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
}

function Assert-AppPortFree($port, $name) {
    $process = Get-ListeningProcess $port
    if ($process) {
        throw "$name port $port is already in use by PID $($process.Id) ($($process.ProcessName)). Run .\dev-stop.ps1 or stop that process first."
    }
}

function Get-PortFromUrl($url, $fallback) {
    if ([string]::IsNullOrWhiteSpace($url)) {
        return $fallback
    }
    try {
        $uri = [Uri]$url
        if ($uri.Port -gt 0) {
            return $uri.Port
        }
    } catch {
        return $fallback
    }
    return $fallback
}

function Test-Http($url, $name) {
    try {
        Invoke-RestMethod -Uri $url -TimeoutSec 5 | Out-Null
        Write-Host "  [$name] $url - OK" -ForegroundColor Green
        return $true
    } catch {
        Write-Host "  [$name] $url - DOWN ($($_.Exception.Message))" -ForegroundColor Red
        return $false
    }
}

function Test-Tcp($port, $name, $required = $true) {
    $result = Test-NetConnection -ComputerName localhost -Port $port -WarningAction SilentlyContinue
    $status = if ($result.TcpTestSucceeded) { "UP" } else { "DOWN" }
    $color = if ($result.TcpTestSucceeded) { "Green" } elseif ($required) { "Red" } else { "Yellow" }
    Write-Host "  [$name] port $port - $status" -ForegroundColor $color
    return $result.TcpTestSucceeded
}

Set-Location $root
Import-DotEnv (Join-Path $root ".env")

$FRONTEND_PORT = Get-EnvInt "FRONTEND_PORT" 3001
$GATEWAY_PORT = Get-EnvInt "API_NODE_PORT" 3000
$PYTHON_PORT = Get-EnvInt "API_PYTHON_PORT" 8000

$env:REDIS_URL = if ($env:REDIS_URL) { $env:REDIS_URL } else { "redis://localhost:6379/0" }
$env:CELERY_BROKER_URL = if ($env:CELERY_BROKER_URL) { $env:CELERY_BROKER_URL } else { "redis://localhost:6379/1" }
$env:CELERY_RESULT_BACKEND = if ($env:CELERY_RESULT_BACKEND) { $env:CELERY_RESULT_BACKEND } else { "redis://localhost:6379/2" }
$env:PYTHON_API_URL = "http://localhost:$PYTHON_PORT"
$env:JWT_SECRET = if ($env:JWT_SECRET) { $env:JWT_SECRET } else { "cn2vn-local-dev-secret" }

Write-Host "[0/6] Preflight checks..." -ForegroundColor Cyan
Assert-DockerReady

Get-Job -Name python-api, celery-worker, nest-gateway, frontend -ErrorAction SilentlyContinue |
    Stop-Job -PassThru |
    Remove-Job -Force

Assert-AppPortFree $PYTHON_PORT "Python API"
Assert-AppPortFree $GATEWAY_PORT "Gateway"
Assert-AppPortFree $FRONTEND_PORT "Frontend"

$dbPort = Get-PortFromUrl $env:DATABASE_URL 5433
$postgresProcess = Get-ListeningProcess $dbPort
if ($postgresProcess) {
    Write-Host "PostgreSQL port $dbPort is already in use by PID $($postgresProcess.Id) ($($postgresProcess.ProcessName)). Docker Postgres may not bind this port." -ForegroundColor Yellow
}

Write-Host "[1/6] Starting Redis + Postgres + MinIO..." -ForegroundColor Cyan
docker compose up -d redis postgres minio
Start-Sleep -Seconds 3

$redisCheck = docker compose exec -T redis redis-cli ping 2>&1
if ($redisCheck -notmatch "PONG") {
    Write-Host "Redis is not ready. Stop here." -ForegroundColor Red
    exit 1
}
Write-Host "Redis: OK" -ForegroundColor Green

Write-Host "[2/6] Ensuring MinIO bucket..." -ForegroundColor Cyan
docker compose run --rm minio-setup | Out-Host

if (($env:LLM_PROVIDER -eq "ollama") -or ($env:CN2VN_START_OLLAMA -eq "true")) {
    Write-Host "[3/6] Starting Ollama container..." -ForegroundColor Cyan
    try {
        docker compose up -d ollama
    } catch {
        Write-Host "Ollama did not start: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "You can set LLM_PROVIDER=openai or fix Ollama before running real translation jobs." -ForegroundColor Yellow
    }
} else {
    Write-Host "[3/6] Skipping Ollama because LLM_PROVIDER=$env:LLM_PROVIDER." -ForegroundColor Cyan
}

$jobEnv = @{}
Get-ChildItem Env: | ForEach-Object {
    $jobEnv[$_.Name] = $_.Value
}

Write-Host "[4/6] Starting Python API + Celery worker..." -ForegroundColor Cyan
Start-Job -Name "python-api" -ScriptBlock {
    param($root, $port, $jobEnv)
    foreach ($item in $jobEnv.GetEnumerator()) {
        Set-Item -Path "Env:$($item.Key)" -Value $item.Value
    }
    Set-Location (Join-Path $root "apps\api-python")
    $env:PYTHONPATH = (Get-Location).Path
    python -m uvicorn main:app --host 0.0.0.0 --port $port
} -ArgumentList $root, $PYTHON_PORT, $jobEnv | Out-Null

Start-Job -Name "celery-worker" -ScriptBlock {
    param($root, $jobEnv)
    foreach ($item in $jobEnv.GetEnumerator()) {
        Set-Item -Path "Env:$($item.Key)" -Value $item.Value
    }
    Set-Location (Join-Path $root "apps\api-python")
    $env:PYTHONPATH = (Get-Location).Path
    python -m celery -A worker.celery_app worker --loglevel=info --pool=solo
} -ArgumentList $root, $jobEnv | Out-Null

Write-Host "[5/6] Starting NestJS gateway..." -ForegroundColor Cyan
Start-Job -Name "nest-gateway" -ScriptBlock {
    param($root, $port, $pythonPort, $jobEnv)
    foreach ($item in $jobEnv.GetEnumerator()) {
        Set-Item -Path "Env:$($item.Key)" -Value $item.Value
    }
    Set-Location (Join-Path $root "apps\api-node")
    $env:PORT = $port
    $env:API_NODE_PORT = $port
    $env:PYTHON_API_URL = "http://localhost:$pythonPort"
    npm run start:dev
} -ArgumentList $root, $GATEWAY_PORT, $PYTHON_PORT, $jobEnv | Out-Null

Write-Host "[6/6] Starting Next.js frontend..." -ForegroundColor Cyan
Start-Job -Name "frontend" -ScriptBlock {
    param($root, $port, $gatewayPort, $pythonPort, $jobEnv)
    foreach ($item in $jobEnv.GetEnumerator()) {
        Set-Item -Path "Env:$($item.Key)" -Value $item.Value
    }
    Set-Location (Join-Path $root "apps\frontend")
    $env:PORT = $port
    $env:NEXT_PUBLIC_API_BASE_URL = "http://localhost:$gatewayPort/api/v1"
    $env:NEXT_PUBLIC_WS_BASE_URL = "http://localhost:$gatewayPort/ws/jobs"
    $env:NEXT_PUBLIC_PYTHON_API_BASE_URL = "http://localhost:$pythonPort"
    npm run dev
} -ArgumentList $root, $FRONTEND_PORT, $GATEWAY_PORT, $PYTHON_PORT, $jobEnv | Out-Null

Start-Sleep -Seconds 15

Write-Host "`n=== Healthcheck ===" -ForegroundColor Cyan
$redisOk = Test-Tcp 6379 "Redis"
$minioOk = Test-Tcp 9000 "MinIO" $false
$ollamaOk = Test-Tcp 11434 "Ollama" $false
$pythonOk = Test-Http "http://localhost:$PYTHON_PORT/health" "Python API"
$gatewayOk = Test-Http "http://localhost:$GATEWAY_PORT/api/v1/health" "Gateway"
$frontendOk = Test-Tcp $FRONTEND_PORT "Frontend"

if (-not ($redisOk -and $pythonOk -and $gatewayOk -and $frontendOk)) {
    Write-Host "`nOne or more required services are down. Inspect logs with Receive-Job -Name <name> -Keep." -ForegroundColor Red
} else {
    Write-Host "`nCN2VN local stack is ready:" -ForegroundColor Green
    Write-Host "  Frontend:   http://localhost:$FRONTEND_PORT"
    Write-Host "  Gateway:    http://localhost:$GATEWAY_PORT/api/v1"
    Write-Host "  Python API: http://localhost:$PYTHON_PORT"
}

Write-Host "`nOptional readiness:" -ForegroundColor Cyan
Write-Host "  MinIO:  $minioOk"
Write-Host "  Ollama: $ollamaOk"

Write-Host "`nKeep this terminal open. Logs:" -ForegroundColor Yellow
Write-Host "  Receive-Job -Name python-api -Keep"
Write-Host "  Receive-Job -Name celery-worker -Keep"
Write-Host "  Receive-Job -Name nest-gateway -Keep"
Write-Host "  Receive-Job -Name frontend -Keep"
Write-Host "Stop all: .\dev-stop.ps1" -ForegroundColor Yellow

while ($true) {
    Start-Sleep -Seconds 5
    Get-Job | Where-Object { $_.State -eq "Failed" } | ForEach-Object {
        Write-Host "JOB FAILED: $($_.Name)" -ForegroundColor Red
        Receive-Job -Job $_ -Keep
    }
}
