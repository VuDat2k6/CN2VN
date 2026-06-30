$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Set-Location $root

$jobNames = @("python-api", "celery-worker", "nest-gateway", "frontend")
$jobs = Get-Job -Name $jobNames -ErrorAction SilentlyContinue
if ($jobs) {
    $jobs | Stop-Job
    $jobs | Remove-Job -Force
    Write-Host "Stopped PowerShell background jobs." -ForegroundColor Green
} else {
    Write-Host "No CN2VN PowerShell background jobs found in this session." -ForegroundColor Yellow
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker info *> $null
    if ($LASTEXITCODE -eq 0) {
        docker compose stop redis postgres minio ollama | Out-Host
        Write-Host "Stopped Docker Compose services." -ForegroundColor Green
    } else {
        Write-Host "Docker daemon is not reachable; skipped Docker Compose stop." -ForegroundColor Yellow
    }
} else {
    Write-Host "Docker CLI is not available; skipped Docker Compose stop." -ForegroundColor Yellow
}

Write-Host "CN2VN local stack stop command finished." -ForegroundColor Green
