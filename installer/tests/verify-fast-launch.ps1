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
            Profile='persistent.json'; Folder='Languages'; State='083d' },
        @{ Id='SteamDemo'; Exe='Project THRUST.exe'; Data='Project THRUST_Data'; Profile='persistent-steam-demo.json';
            Folder='Languages/VNRevival Steam Demo'; State='steam-demo-26630951' }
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
        $engine = Join-Path $game 'UnityPlayer.dll'
        $managers = Join-Path $gameData 'globalgamemanagers'
        Write-FixtureFile $engine 'Verified Unity player fixture'
        Write-FixtureFile $managers 'Verified game data fixture'
        $config.compatibleBuilds = @([pscustomobject]@{
            executableSHA256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
            unityPlayerSHA256=(Get-FileHash -LiteralPath $engine -Algorithm SHA256).Hash.ToLowerInvariant()
            gameManagersSHA256=(Get-FileHash -LiteralPath $managers -Algorithm SHA256).Hash.ToLowerInvariant()
        })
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
        $expected = @($exe, $engine, $managers, $selectedPack) + @($config.files | ForEach-Object { Join-Path $gameData $_.path })
        if ($reads.Count -ne 9 -or @(Compare-Object ($expected | Sort-Object) ($reads | Sort-Object)).Count) {
            throw "Unexpected ordinary launch hash reads: $($reads -join ', ')"
        }
        Write-FixtureFile (Join-Path $languages $inactive.path) "Localized fixture $($inactive.path)"
        Write-FixtureFile (Join-Path $payload $inactive.payloadPath) "Localized fixture $($inactive.path)"

        $profilePath = Join-Path $profile $edition.Profile
        Write-FixtureFile $profilePath '{"lastLanguagePack":"another.zip","playerPreference":17}'
        Invoke-Installer $game $true
        $settings = [IO.File]::ReadAllText($profilePath) | ConvertFrom-Json
        if ($settings.lastLanguagePack -cne $selectedPack -or $settings.playerPreference -ne 17 -or
            [IO.File]::ReadAllText($receipt) -cne $receiptText) {
            throw 'Restoring the active language changed unrelated settings or the complete receipt.'
        }

        $common = Join-Path $gameData $config.files[0].path
        $second = Join-Path $gameData $config.files[1].path
        $firstStock = "Original fixture $($config.files[0].path)"
        Write-FixtureFile $common $firstStock
        Write-FixtureFile $second "Original fixture $($config.files[1].path)"
        $lock = [IO.File]::Open($second, 'Open', 'Read', 'Read')
        try {
            Invoke-Installer $game $true 'Exception calling "Replace"'
            if ([IO.File]::ReadAllText($common) -cne $firstStock) {
                throw 'The first game file was not rolled back after the second replacement failed.'
            }
        } finally { $lock.Dispose() }
        [IO.File]::Delete($selectedPack)
        Invoke-Installer $game $true
        foreach ($item in @($config.files[0], $config.files[1], $active)) {
            $target = if ($item.root -eq 'game') { Join-Path $gameData $item.path } else { $selectedPack }
            if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $item.payloadSHA256) {
                throw "Automatic repair did not restore $($item.path)."
            }
        }
        Invoke-Installer $game $true
        if ($reads.Count -ne 9 -or [IO.File]::ReadAllText($receipt) -cne $receiptText) {
            throw 'Repair did not return to the fast launch path or changed the receipt.'
        }

        foreach ($path in @($selectedPack, $common)) {
            $original = [IO.File]::ReadAllBytes($path)
            [IO.File]::AppendAllText($path, 'Changed installed file')
            Invoke-Installer $game $true 'An installed file changed and cannot be repaired safely:'
            if ($path -eq $common) {
                Invoke-Installer $game $false 'A game file is unsupported or belongs to another mod:'
            }
            [IO.File]::WriteAllBytes($path, $original)
        }
        $material = Join-Path $payload $config.files[0].payloadPath
        [IO.File]::AppendAllText($material, 'Changed repair payload')
        Write-FixtureFile $common $firstStock
        Invoke-Installer $game $true 'A payload checksum does not match:'
        if ([IO.File]::ReadAllText($common) -cne $firstStock) { throw 'A rejected repair changed the game file.' }
        Write-FixtureFile $material "Localized fixture $($config.files[0].path)"
        $originalExe = [IO.File]::ReadAllBytes($exe)
        [IO.File]::AppendAllText($exe, 'Changed game executable')
        Invoke-Installer $game $true 'This game executable is from an unsupported build.'
        Invoke-Installer $game $false 'The game executable does not match a compatible build.'

        $config.compatibleBuilds += [pscustomobject]@{
            executableSHA256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
            unityPlayerSHA256=(Get-FileHash -LiteralPath $engine -Algorithm SHA256).Hash.ToLowerInvariant()
            gameManagersSHA256=(Get-FileHash -LiteralPath $managers -Algorithm SHA256).Hash.ToLowerInvariant()
        }
        [IO.File]::WriteAllText($configPath, ($config | ConvertTo-Json -Depth 12))
        Invoke-Installer $game $true
        Invoke-Installer $game $false
        [IO.File]::AppendAllText($engine, 'Different Unity player')
        Invoke-Installer $game $true 'The game runtime does not match a verified compatible build.'
        Invoke-Installer $game $false 'The game runtime does not match a verified compatible build.'
        [IO.File]::WriteAllBytes($exe, $originalExe)
        Invoke-Installer $game $true 'The game runtime does not match a verified compatible build.'
        Write-FixtureFile $engine 'Verified Unity player fixture'
        Invoke-Installer $game $true
        "$($edition.Id) passed fast launch, stock-file repair, rollback, and compatibility guards."
    }
} finally {
    $env:THRUST_TEST_LOCAL_DATA = $previousLocalData
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
