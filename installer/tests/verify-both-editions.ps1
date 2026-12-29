param(
    [Parameter(Mandatory = $true)][string]$Archive,
    [Parameter(Mandatory = $true)][string]$StockExecutable
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$work = Join-Path ([IO.Path]::GetTempPath()) ('ThrustBothEditions-' + [guid]::NewGuid().ToString('N'))
$package = Join-Path $work 'Installer'
$status = Join-Path $work 'result.txt'

function Get-ItemProperty([string]$LiteralPath) {
    if ($LiteralPath -ne 'HKCU:\Software\Valve\Steam') { throw "Unexpected registry read: $LiteralPath" }
    return @{ SteamPath = $fixtureSteamPath }
}

function Assert-Route([string]$Path, [string]$Edition, [bool]$Launching, [string]$ExpectedRoot = $Path) {
    & (Join-Path $package 'install.ps1') -BaseDirectory $package -GamePath $Path `
        -RuntimeCode 'ru' -StatusFile $status -Launch:$Launching
    if ($LASTEXITCODE -ne 0) { throw ([IO.File]::ReadAllText($status)) }
    $expected = "$Edition|$([IO.Path]::GetFullPath($ExpectedRoot))|ru|$Launching"
    if ([IO.File]::ReadAllText($status) -cne $expected) { throw "Dispatch mismatch: $expected" }
}

function Assert-Rejected([string]$Path, [string]$Reason, [switch]$Launch) {
    & (Join-Path $package 'install.ps1') -BaseDirectory $package -GamePath $Path `
        -RuntimeCode 'ru' -StatusFile $status -Launch:$Launch
    if ($LASTEXITCODE -ne 1 -or !([IO.File]::ReadAllText($status).StartsWith("ERROR`n$Reason"))) {
        throw "Wrong rejection for $Path. Expected $Reason"
    }
}

try {
    Expand-Archive -LiteralPath $Archive -DestinationPath $package
    # Replace only the workers in a disposable extraction. The actual launcher,
    # payloads, stock executable and user installs are untouched.
    $worker = @'
param([string]$BaseDirectory, [string]$RuntimeCode, [string]$StatusFile, [string]$GamePath, [switch]$Launch)
$edition = Split-Path -Leaf $BaseDirectory
[IO.File]::WriteAllText($StatusFile, "$edition|$GamePath|$RuntimeCode|$([bool]$Launch)")
exit 0
'@
    foreach ($name in @('Private', 'SteamDemo')) {
        $path = Join-Path $package "Editions\$name\install.ps1"
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing bundled worker: $name" }
        [IO.File]::WriteAllText($path, $worker)
    }
    $private = Join-Path $work 'Project Thrust Private PC'
    $steam = Join-Path $work 'Steam library'
    $demo = Join-Path $steam 'steamapps\common\Project T.H.R.U.S.T. Demo'
    $both = Join-Path $work 'Ambiguous'
    $wrong = Join-Path $work 'Wrong build'
    $empty = Join-Path $work 'Empty'
    foreach ($root in @($private, $demo, $both, $wrong, $empty)) {
        [void][IO.Directory]::CreateDirectory($root)
    }
    foreach ($root in @($demo, $both, $wrong)) {
        [void][IO.Directory]::CreateDirectory((Join-Path $root 'Project THRUST_Data'))
        Copy-Item -LiteralPath $StockExecutable -Destination (Join-Path $root 'Project THRUST.exe')
    }
    [IO.File]::AppendAllText((Join-Path $wrong 'Project THRUST.exe'), 'changed')
    $fixtureSteamPath = $steam
    Assert-Route '' 'SteamDemo' $false $demo

    foreach ($root in @($private, $both)) {
        [void][IO.Directory]::CreateDirectory((Join-Path $root 'Project T.H.R.U.S.T._Private_0.8.3d_Data'))
        Copy-Item -LiteralPath $StockExecutable -Destination (Join-Path $root 'Project T.H.R.U.S.T._Private_0.8.3d.exe')
    }
    Assert-Rejected '' 'More than one supported installation was found.'
    $fixtureSteamPath = $null
    Assert-Route '' 'Private' $false $private

    Assert-Route $private 'Private' $false
    Assert-Route $demo 'SteamDemo' $false
    # The native launcher appends "\." to safely quote the selected folder.
    Assert-Route (Join-Path $private '.') 'Private' $true $private
    Assert-Route (Join-Path $demo '.') 'SteamDemo' $true $demo
    Assert-Rejected $both 'More than one supported installation was found.'
    Assert-Rejected $wrong 'The game executable does not match'
    Assert-Rejected $empty 'Use Game folder'
    Assert-Rejected '' 'Install the selected language before launching.' -Launch
    "Automatic and explicit edition selection passed on Windows. Install and launch arguments reached the expected workers. Ambiguous, altered, empty and launch-without-folder cases were rejected."
} finally {
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
