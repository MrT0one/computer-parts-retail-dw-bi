param(
    [string]$PgHost = "localhost",
    [int]$PgPort = 5432,
    [string]$PgUser = "postgres",
    [string]$DbName = "retail_dw"
)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

foreach ($p in @("C:\Program Files\PostgreSQL\19\bin","C:\Program Files\PostgreSQL\18\bin","C:\Program Files\PostgreSQL\17\bin","C:\Program Files\PostgreSQL\16\bin","C:\Program Files\PostgreSQL\15\bin")) {
    if (Test-Path (Join-Path $p "psql.exe")) { $env:PATH = "$p;$env:PATH"; break }
}
if (-not (Get-Command psql -ErrorAction SilentlyContinue)) { throw "Khong tim thay psql.exe." }

$envFile = Join-Path $ProjectRoot ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match "^\s*([^#][^=]+)=(.*)$") {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim().Trim('"').Trim("'"), "Process")
        }
    }
}
if (-not $env:PGPASSWORD) {
    $sec = Read-Host "Nhap mat khau PostgreSQL (user $PgUser)" -AsSecureString
    $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    @("PGHOST=$PgHost","PGPORT=$PgPort","PGUSER=$PgUser","PGPASSWORD=$($env:PGPASSWORD)","PGDATABASE=$DbName") | Set-Content -Path $envFile -Encoding UTF8
}
$PgHost = if ($env:PGHOST) { $env:PGHOST } else { $PgHost }
$PgPort = if ($env:PGPORT) { [int]$env:PGPORT } else { $PgPort }
$PgUser = if ($env:PGUSER) { $env:PGUSER } else { $PgUser }
$DbName = if ($env:PGDATABASE) { $env:PGDATABASE } else { $DbName }

$exists = & psql -h $PgHost -p $PgPort -U $PgUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DbName'"
if ($exists -ne "1") { & psql -h $PgHost -p $PgPort -U $PgUser -d postgres -c "CREATE DATABASE `"$DbName`";" }

$venvPy = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { python -m venv (Join-Path $ProjectRoot ".venv") }
& $venvPy -m pip install -q -r (Join-Path $ProjectRoot "requirements.txt")
& $venvPy (Join-Path $ProjectRoot "scripts\download_olist.py")
