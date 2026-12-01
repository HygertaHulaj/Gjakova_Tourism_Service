param(
    [Parameter(Position = 0)]
    [ValidateSet('up', 'status', 'logs', 'shell', 'migrate', 'alembic-check', 'backend-test',
        'frontend-test', 'lint', 'typecheck', 'build', 'browser-test', 'restart', 'stop', 'stop-checks')]
    [string]$Action = 'up',
    [string]$Service,
    [string]$TestFile,
    [switch]$Smtp
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if ($Smtp -and $Action -in @('up', 'migrate')) {
    $passwordPath = Join-Path $root 'secrets/smtp_pass'
    $message = "Save only the SMTP app password as one line in '$passwordPath' (no .txt extension). Put SMTP settings in the root .env."
    if (-not (Test-Path -LiteralPath $passwordPath -PathType Leaf)) {
        throw $message
    }
    $password = [IO.File]::ReadAllText($passwordPath).Trim()
    if ([string]::IsNullOrWhiteSpace($password) -or $password -match '[\r\n]|^SMTP_\w+\s*=') {
        throw $message
    }
    Remove-Variable password
}

function Invoke-Stack {
    param([string[]]$Arguments, [switch]$Checks)
    $files = @('-f', 'docker-compose.yml', '-f', 'docker-compose.dev.yml')
    if ($Checks) {
        $files += @('-f', 'docker-compose.test.yml', '-f', 'docker-compose.rehearsal.yml', '-p', 'stacknova-rehearsal')
    } else {
        if ($Smtp) { $files += @('-f', 'docker-compose.smtp.dev.yml') }
        $files += @('-p', 'stacknova')
    }
    & docker compose @files @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Docker Compose failed with exit code $LASTEXITCODE."
    }
}

Push-Location -LiteralPath $root
try {
    switch ($Action) {
        'up' { Invoke-Stack @('up', '-d', '--build', '--wait', '--wait-timeout', '120') }
        'status' { Invoke-Stack @('ps', '-a') }
        'logs' {
            $arguments = @('logs', '-f', '--tail', '100')
            if ($Service) { $arguments += $Service }
            Invoke-Stack $arguments
        }
        'shell' { Invoke-Stack @('exec', 'backend', 'python', '/dev-tools/with_database.py', 'sh') }
        'migrate' {
            Invoke-Stack @('stop', 'backend')
            Invoke-Stack @('run', '--rm', 'migrate')
            Invoke-Stack @('up', '-d', '--wait', 'backend', 'frontend')
        }
        'alembic-check' {
            Invoke-Stack @('run', '--rm', 'migrate', 'alembic', 'current', '--check-heads')
            Invoke-Stack @('run', '--rm', 'migrate', 'alembic', 'check')
        }
        'backend-test' {
            $arguments = @('run', '--rm', '--build', 'backend-tests', 'pytest', '-q', '-o', 'cache_dir=/tmp/pytest-cache')
            if ($TestFile) { $arguments += $TestFile }
            Invoke-Stack $arguments -Checks
        }
        'frontend-test' { Invoke-Stack @('exec', '-T', 'frontend', 'npm', 'test') }
        'lint' { Invoke-Stack @('exec', '-T', 'frontend', 'npm', 'run', 'lint') }
        'typecheck' { Invoke-Stack @('exec', '-T', 'frontend', 'npm', 'run', 'type-check') }
        'build' { Invoke-Stack @('exec', '-T', 'frontend', 'npm', 'run', 'build') }
        'browser-test' {
            if (-not (Test-Path -LiteralPath 'tests/browser/node_modules/playwright/package.json')) {
                throw 'Install host browser test dependencies first with npm.cmd ci --prefix tests/browser.'
            }
            Invoke-Stack @('up', '-d', '--build', '--wait', '--wait-timeout', '120') -Checks
            $priorRehearsal = $env:STACKNOVA_REHEARSAL
            try {
                $env:STACKNOVA_REHEARSAL = '1'
                & node tests/browser/smoke.cjs
                if ($LASTEXITCODE -ne 0) { throw "Browser tests failed with exit code $LASTEXITCODE." }
            } finally {
                $env:STACKNOVA_REHEARSAL = $priorRehearsal
            }
        }
        'restart' {
            if ($Service -notin @('db', 'backend', 'frontend')) {
                throw 'Specify -Service db, backend or frontend.'
            }
            Invoke-Stack @('restart', $Service)
        }
        'stop' { Invoke-Stack @('stop') }
        'stop-checks' { Invoke-Stack @('stop') -Checks }
    }
} finally {
    Pop-Location
}
