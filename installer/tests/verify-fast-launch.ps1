param(
    [Parameter(Mandatory = $true)][string]$Archive,
    [Parameter(Mandatory = $true)][string]$StockExecutable
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$work = Join-Path ([IO.Path]::GetTempPath()) ('ThrustFastLaunch-' + [guid]::NewGuid().ToString('N'))
$package = Join-Path $work 'Installer'
$status = Join-Path $work 'result.txt'
$previousLocalData = $env:THRUST_TEST_LOCAL_DATA
$env:THRUST_TEST_LOCAL_DATA = Join-Path $work 'Local'
$profile = Join-Path $work 'LocalLow/Pinebrook Games/Project THRUST'
$reads = New-Object 'System.Collections.Generic.List[string]'
$launches = New-Object 'System.Collections.Generic.List[string]'

function Get-FileHash([string]$LiteralPath, [string]$Algorithm) {
    $reads.Add([IO.Path]::GetFullPath($LiteralPath))
    Microsoft.PowerShell.Utility\Get-FileHash -LiteralPath $LiteralPath -Algorithm $Algorithm
}

function Start-Process([string]$FilePath, [string]$WorkingDirectory) {
    if ((Split-Path -Parent $FilePath) -cne $WorkingDirectory) {
        throw 'The game executable and working directory disagree.'
    }
    $launches.Add($FilePath)
}

function Write-FixtureFile([string]$Path, [string]$Text) {
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $Path))
    [IO.File]::WriteAllText($Path, $Text)
}

function Invoke-Installer([string]$GamePath, [bool]$Launch, [string]$ExpectedError = '') {
    $reads.Clear()
    $launches.Clear()
    & (Join-Path $package 'install.ps1') -BaseDirectory $package -GamePath $GamePath `
        -RuntimeCode 'ru' -StatusFile $status -Launch:$Launch
    $code = $LASTEXITCODE
    $message = [IO.File]::ReadAllText($status)
    if ($ExpectedError) {
        if ($code -ne 1 -or !$message.StartsWith("ERROR`n$ExpectedError") -or $launches.Count) {
            throw "Wrong rejection. Expected '$ExpectedError'; got '$message'."
        }
    } elseif ($code -ne 0 -or !$message.StartsWith("SUCCESS`n") -or $launches.Count -ne [int]$Launch) {
        throw "Unexpected worker result: $message"
    }
}

try {
    Expand-Archive -LiteralPath $Archive -DestinationPath $package
    foreach ($edition in @(
        @{ Id='Private'; Exe='Project T.H.R.U.S.T._Private_0.8.3d.exe'; Data='Project T.H.R.U.S.T._Private_0.8.3d_Data';
            Profile='persistent.json'; Folder='Languages'; State='083d'; VersionError='This game executable is not Windows Private' },
        @{ Id='SteamDemo'; Exe='Project THRUST.exe'; Data='Project THRUST_Data'; Profile='persistent-steam-demo.json';
            Folder='Languages/VNRevival Steam Demo'; State='steam-demo-26630951'; VersionError='This game executable does not match Steam Demo' }
    )) {
        $base = Join-Path $package "Editions/$($edition.Id)"
        $worker = Join-Path $base 'install.ps1'
        $source = [IO.File]::ReadAllText($worker)
        $resolveProfile = '$localData = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)'
        if ([regex]::Matches($source, [regex]::Escape($resolveProfile)).Count -ne 1) {
            throw 'The worker profile lookup changed. Check the fixture isolation before running it.'
        }
        # Redirect only the OS profile lookup in this extracted copy. The dispatcher
        # and transaction logic run as shipped. Start-Process records the handoff.
        [IO.File]::WriteAllText($worker, $source.Replace($resolveProfile, '$localData = $env:THRUST_TEST_LOCAL_DATA'))

        $game = Join-Path $work $edition.Id
        $gameData = Join-Path $game $edition.Data
        $exe = Join-Path $game $edition.Exe
        [void][IO.Directory]::CreateDirectory($gameData)
        Copy-Item -LiteralPath $StockExecutable -Destination $exe
        $payload = Join-Path $base 'Resources/LocalizationPayload'
        $configPath = Join-Path $base 'Resources/PackageConfig.json'
        $config = [IO.File]::ReadAllText($configPath) | ConvertFrom-Json
        $files = @($config.files) + @($config.languages | ForEach-Object { $_.file })
        $artifacts = foreach ($item in $files) {
            if (!$item.payloadPath) {
                $item | Add-Member -NotePropertyName payloadPath -NotePropertyValue "Fixture/$($item.path)" -Force
            }
            $material = Join-Path $payload $item.payloadPath
            Write-FixtureFile $material "Localized fixture $($item.path)"
            $item.payloadSHA256 = (Get-FileHash -LiteralPath $material -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($item.root -eq 'game') {
                $target = Join-Path $gameData $item.path
                Write-FixtureFile $target "Original fixture $($item.path)"
                $item.originalSHA256 = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
                $item.PSObject.Properties.Remove('deltas')
            }
            [pscustomobject]@{path=$item.payloadPath; sha256=$item.payloadSHA256}
        }
        $config.artifacts = @($artifacts)
        [IO.File]::WriteAllText($configPath, ($config | ConvertTo-Json -Depth 12))
        Invoke-Installer $game $false

        $stateRoot = Join-Path $env:THRUST_TEST_LOCAL_DATA "VN Revival/Project THRUST/$($edition.State)"
        $receipts = @(Get-ChildItem -LiteralPath $stateRoot -Recurse -Filter 'receipt.json')
        if ($receipts.Count -ne 1) { throw 'Expected one installation receipt.' }
        $receipt = $receipts[0].FullName
        $receiptText = [IO.File]::ReadAllText($receipt)
        if (($receiptText | ConvertFrom-Json).files.Count -ne 35) {
            throw 'Installation did not record all 35 destinations.'
        }

        $active = ($config.languages | Where-Object runtimeCode -eq 'ru').file
        $inactive = ($config.languages | Where-Object runtimeCode -eq 'ar').file
        $languages = Join-Path $profile $edition.Folder
        $selectedPack = Join-Path $languages $active.path
        [IO.File]::AppendAllText((Join-Path $languages $inactive.path), 'Changed inactive language')
        [IO.File]::AppendAllText((Join-Path $payload $inactive.payloadPath), 'Changed unused payload')
        Invoke-Installer $game $true
        $expected = @($exe, $selectedPack) + @($config.files | ForEach-Object { Join-Path $gameData $_.path })
        if ($reads.Count -ne 7 -or @(Compare-Object ($expected | Sort-Object) ($reads | Sort-Object)).Count) {
            throw "Unexpected ordinary launch hash reads: $($reads -join ', ')"
        }

        $profilePath = Join-Path $profile $edition.Profile
        Write-FixtureFile $profilePath '{"lastLanguagePack":"another.zip","playerPreference":17}'
        Invoke-Installer $game $true
        $settings = [IO.File]::ReadAllText($profilePath) | ConvertFrom-Json
        if ($settings.lastLanguagePack -cne $selectedPack -or $settings.playerPreference -ne 17 -or
            [IO.File]::ReadAllText($receipt) -cne $receiptText) {
            throw 'Restoring the active language changed unrelated settings or the complete receipt.'
        }

        $common = Join-Path $gameData $config.files[0].path
        foreach ($path in @($selectedPack, $common)) {
            $original = [IO.File]::ReadAllBytes($path)
            [IO.File]::AppendAllText($path, 'Changed installed file')
            Invoke-Installer $game $true 'Install the selected language again. An installed file changed:'
            [IO.File]::WriteAllBytes($path, $original)
        }
        Invoke-Installer $game $false 'A payload checksum does not match:'
        [IO.File]::AppendAllText($exe, 'Changed game executable')
        Invoke-Installer $game $true $edition.VersionError
        "$($edition.Id) passed. Seven hashes on launch; complete install and receipt checks, profile recovery and modified-file rejections passed."
    }
} finally {
    $env:THRUST_TEST_LOCAL_DATA = $previousLocalData
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
