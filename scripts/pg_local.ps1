param(
    [ValidateSet("start", "stop", "status")]
    [string]$Action = "status"
)

$PgBase = "C:\Users\NicolasBeltran\.pgsql\17"
$PgCtl = Join-Path $PgBase "pgsql\bin\pg_ctl.exe"
$PgData = Join-Path $PgBase "data"
$PgLog = Join-Path $PgBase "postgresql.log"

if (-not (Test-Path $PgCtl)) {
    Write-Error "No se encontró pg_ctl.exe en $PgCtl"
    exit 1
}

switch ($Action) {
    "start" {
        & $PgCtl -D $PgData status | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Output "PostgreSQL 17 ya está en ejecución."
            exit 0
        }
        & $PgCtl -D $PgData -l $PgLog -o "-p 5432" start
        exit $LASTEXITCODE
    }
    "stop" {
        & $PgCtl -D $PgData stop
        exit $LASTEXITCODE
    }
    "status" {
        & $PgCtl -D $PgData status
        exit $LASTEXITCODE
    }
}
