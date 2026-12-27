[CmdletBinding()]
param(
    [string]$InputPath = "data/sample_data.xlsx",
    [string]$OutputDir = "outputs",
    [ValidateRange(1, 520)]
    [int]$Horizon = 13,
    [ValidateRange(1, 520)]
    [int]$SeasonalLag = 4,
    [ValidateRange(1, 520)]
    [int]$CvSplits = 8,
    [ValidateSet("keep", "interpolate")]
    [string]$OutlierMode = "interpolate"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv não foi encontrado. Instale o uv e execute 'uv sync --locked' na raiz do projeto."
}

if ([System.IO.Path]::IsPathRooted($InputPath)) {
    $ResolvedInput = $InputPath
} else {
    $ResolvedInput = Join-Path $ProjectRoot $InputPath
}

if (-not (Test-Path -LiteralPath $ResolvedInput -PathType Leaf)) {
    throw "Planilha de entrada não encontrada: $ResolvedInput"
}

if ([System.IO.Path]::IsPathRooted($OutputDir)) {
    $ResolvedOutputDir = $OutputDir
} else {
    $ResolvedOutputDir = Join-Path $ProjectRoot $OutputDir
}

$Arguments = @(
    "run", "--locked", "logistics-forecast",
    "--input", $ResolvedInput,
    "--output-dir", $ResolvedOutputDir,
    "--horizon", $Horizon,
    "--seasonal-lag", $SeasonalLag,
    "--cv-splits", $CvSplits,
    "--outlier-mode", $OutlierMode
)

Push-Location $ProjectRoot
try {
    & uv @Arguments
    $ExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

exit $ExitCode
