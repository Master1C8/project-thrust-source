param(
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
    [string]$SteamApps = 'C:\Program Files (x86)\Steam\steamapps'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$manifest = [IO.File]::ReadAllText((Join-Path $steamapps 'appmanifest_5050020.acf'))
if ($manifest -notmatch '"appid"\s+"5050020"' -or $manifest -notmatch '"buildid"\s+"26630951"' -or $manifest -notmatch '"StateFlags"\s+"4"' -or $manifest -notmatch '"5050021"\s*\{\s*"manifest"\s+"3124116937666337539"') {
    throw 'Expected the verified, fully installed Steam demo build'
}
$game = Join-Path $steamapps 'common\Project T.H.R.U.S.T. Demo'
$data = Join-Path $game 'Project THRUST_Data'
$target = [IO.Path]::GetFullPath($OutputDirectory)
$inputs = Join-Path $target 'stock'
if (Test-Path -LiteralPath $inputs) {throw 'Input snapshot already exists'}
$staging = Join-Path $target 'stock-copying'
if (Test-Path -LiteralPath $staging) {throw 'Input copy already started; reconcile it'}
$null = New-Item -ItemType Directory -Path (Join-Path $staging 'Managed')
$files = @(
    Get-Item -LiteralPath (Join-Path $game 'Project THRUST.exe')
    Get-ChildItem -LiteralPath $data -File | Where-Object { $_.Name -eq 'globalgamemanagers' -or $_.Name -match '^level\d+$|\.assets$' }
    Get-ChildItem -LiteralPath (Join-Path $data 'Managed') -File -Filter '*.dll'
)
$relativeInputs = foreach ($file in $files) {
    $name = if ($file.Directory.Name -eq 'Managed') { 'Managed/' + $file.Name } else { $file.Name }
    $sourceHash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $staging $name)
    $copyHash = (Get-FileHash -LiteralPath (Join-Path $staging $name) -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($copyHash -ne $sourceHash) {throw "Input changed while copying: $name"}
    [ordered]@{path=$name;sha256=$sourceHash;bytes=$file.Length}
}
$report = [ordered]@{steamAppId=5050020;steamBuildId=26630951;depotManifest='3124116937666337539';files=@($relativeInputs)}
$report | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $staging 'steam-inputs.json') -Encoding utf8
Move-Item -LiteralPath $staging -Destination $inputs
"Verified $($files.Count) Steam demo files"
