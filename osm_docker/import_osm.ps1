param(
    [Parameter(Mandatory=$true)]
    [string]$Name,  # e.g., "japan"
    
    [Parameter(Mandatory=$true)]
    [string]$File   # e.g., "japan-latest.osm.pbf"
)

$DbName = "${Name}_osm"
$NetworkName = "osm_docker_default" 
$ContainerName = "osm_importer_${Name}"

# Load .env file variables
$EnvPath = Join-Path $PSScriptRoot ".env"
if (Test-Path $EnvPath) {
    Write-Host "Loading environment variables from $EnvPath..."
    Get-Content $EnvPath | ForEach-Object {
        if ($_ -match "^\s*([^#=]+)\s*=\s*(.*)$") {
            [Environment]::SetEnvironmentVariable($matches[1], $matches[2], "Process")
        }
    }
} else {
    Write-Warning ".env file not found at $EnvPath. Using default or relying on existing environment variables."
}

# Retrieve credentials from environment
$PostgresUser = $env:POSTGRES_USER
$PostgresPass = $env:POSTGRES_PASSWORD
$PostgresDb   = $env:POSTGRES_DB

if (-not $PostgresUser -or -not $PostgresPass) {
    Write-Error "Missing required environment variables (POSTGRES_USER, POSTGRES_PASSWORD) in .env file."
    exit 1
}


Write-Host "=== Starting Import Process for '$Name' ==="
Write-Host "Target Database: $DbName"
Write-Host "Source File: $File"

# 1. Check if the file exists
if (-not (Test-Path $File)) {
    Write-Error "File '$File' not found in current directory!"
    exit 1
}

# 2. Setup Database (Create if not exists)
Write-Host "`n---> [Step 1/3] Preparing Database '$DbName'..."
# Check if DB exists (using PGPASSWORD env var and host 127.0.0.1 for TCP)
$DbExists = docker-compose exec -T -e PGPASSWORD=$PostgresPass db psql -h 127.0.0.1 -U $PostgresUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DbName'"
if ($DbExists -ne "1") {
    Write-Host "Creating database '$DbName'..."
    docker-compose exec -T -e PGPASSWORD=$PostgresPass db psql -h 127.0.0.1 -U $PostgresUser -d postgres -c "CREATE DATABASE $DbName;"
} else {
    Write-Host "Database '$DbName' already exists."
}

# 3. Enable Extensions
Write-Host "`n---> [Step 2/3] Enabling PostGIS Extensions..."
docker-compose exec -T -e PGPASSWORD=$PostgresPass db psql -h 127.0.0.1 -U $PostgresUser -d $DbName -c "CREATE EXTENSION IF NOT EXISTS postgis;"
docker-compose exec -T -e PGPASSWORD=$PostgresPass db psql -h 127.0.0.1 -U $PostgresUser -d $DbName -c "CREATE EXTENSION IF NOT EXISTS hstore;"
docker-compose exec -T -e PGPASSWORD=$PostgresPass db psql -h 127.0.0.1 -U $PostgresUser -d $DbName -c "CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;"

# 4. Run Importer Container
Write-Host "`n---> [Step 3/3] Running osm2pgsql Importer..."
# Note: We use the current directory ($PWD) to mount the file
$WorkDir = Get-Location

docker run --rm `
  --name $ContainerName `
  --network $NetworkName `
  -e PGPASSWORD=$PostgresPass `
  -v "${WorkDir}/${File}:/data/source.pbf" `
  iboates/osm2pgsql:latest `
  -c -d $DbName -U $PostgresUser -H db `
  --slim --hstore -C 2000 `
  /data/source.pbf

Write-Host "`n=== Import for '$Name' Completed! ==="
Write-Host "You can now connect to database '$DbName' in your application."
