$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $root
try {
    $flags = @('-std=c++17', '-O2', '-Iexperiment', '-Iexperiment/vendor')
    foreach ($mode in @('frozen','joint')) {
        $executable = Join-Path $env:TEMP "planner_probe_${PID}_$mode.exe"
        $variantFlags = @()
        if ($mode -eq 'joint') { $variantFlags = @('-DJOINT_ENDPOINTS') }
        & g++ @flags @variantFlags 'optimization_review/planner_probe/planner_checks.cpp' -o $executable
        if ($LASTEXITCODE -ne 0) { throw "$mode compilation failed" }
        & $executable
        if ($LASTEXITCODE -ne 0) { throw "$mode regression failed" }
        Remove-Item -LiteralPath $executable
    }
} finally {
    Pop-Location
}
