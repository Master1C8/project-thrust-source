param(
    [Parameter(Mandatory = $true)][string]$BaseDirectory,
    [Parameter(Mandatory = $true)][string]$RuntimeCode,
    [Parameter(Mandatory = $true)][string]$StatusFile,
    [string]$GamePath,
    [switch]$Launch
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Find-GameEdition {
    if ($GamePath) {
        $folders = @($GamePath)
    } else {
        $folders = @($BaseDirectory, (Split-Path -Parent $BaseDirectory))
        $steam = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
        if ($steam) { $folders += Join-Path $steam 'steamapps\common\Project T.H.R.U.S.T. Demo' }
    }

    $editions = @(
        @{ Id = 'Private'; Exe = 'Project T.H.R.U.S.T._Private_0.8.3d.exe'; Data = 'Project T.H.R.U.S.T._Private_0.8.3d_Data' },
        @{ Id = 'SteamDemo'; Exe = 'Project THRUST.exe'; Data = 'Project THRUST_Data' }
    )
    # The two stock executables are byte-identical. Use the edition's layout
    # to route to its worker, which also checks its managed files and font asset.
    $gameHash = '0c8e88ffc2644386a721bd42d3e2f7c96fa867b653508ded0c55fa88b447b25c'
    $candidates = foreach ($folder in $folders) {
        $root = [IO.Path]::GetFullPath($folder)
        $root
        Join-Path $root 'Project Thrust Private PC'
    }
    $layouts = @(foreach ($root in ($candidates | Sort-Object -Unique)) {
        foreach ($edition in $editions) {
            $exe = Join-Path $root $edition.Exe
            $data = Join-Path $root $edition.Data
            if ((Test-Path -LiteralPath $exe -PathType Leaf) -and (Test-Path -LiteralPath $data -PathType Container)) {
                [pscustomobject]@{ Edition = $edition.Id; GameRoot = $root; Executable = $exe }
            }
        }
    })
    # With one unambiguous layout, the worker checks the executable before launch.
    if ($Launch -and $layouts.Count -eq 1) { return $layouts[0] }
    $installations = @($layouts | Where-Object {
        $hash = (Get-FileHash -LiteralPath $_.Executable -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($hash -ceq $gameHash) { return $true }
        $configPath = Join-Path $BaseDirectory ('Editions\' + $_.Edition + '\Resources\PackageConfig.json')
        $config = [IO.File]::ReadAllText($configPath) | ConvertFrom-Json
        @($config.compatibleBuilds | Where-Object { $_.executableSHA256 -ceq $hash }).Count -gt 0
    })

    if ($installations.Count -gt 1) {
        throw 'More than one supported installation was found. Use Game folder to select the exact game directory.'
    }
    if ($installations.Count -eq 1) { return $installations[0] }
    if ($layouts.Count) {
        throw 'The game executable does not match a compatible build. Use a localization installer verified for this build.'
    }
    throw 'Use Game folder to select the installed Steam Demo or extracted Private 0.8.3d game directory.'
}

try {
    $installation = Find-GameEdition
    $editionDirectory = Join-Path (Join-Path $BaseDirectory 'Editions') $installation.Edition
    $worker = Join-Path $editionDirectory 'install.ps1'
    & $worker -BaseDirectory $editionDirectory -RuntimeCode $RuntimeCode -StatusFile $StatusFile `
        -GamePath $installation.GameRoot -Launch:$Launch
    exit $LASTEXITCODE
} catch {
    [IO.File]::WriteAllText($StatusFile, "ERROR`n" + $_.Exception.Message, (New-Object Text.UTF8Encoding($false)))
    exit 1
}
