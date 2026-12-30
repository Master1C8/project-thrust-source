param(
    [Parameter(Mandatory = $true)][string]$BaseDirectory,
    [Parameter(Mandatory = $true)][string]$RuntimeCode,
    [Parameter(Mandatory = $true)][string]$StatusFile,
    [string]$GamePath,
    [switch]$Launch
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$PackageId = 'VNRevival.ProjectThrust.083d'
$GameExe = 'Project T.H.R.U.S.T._Private_0.8.3d.exe'
$GameData = 'Project T.H.R.U.S.T._Private_0.8.3d_Data'
$GameHash = '0c8e88ffc2644386a721bd42d3e2f7c96fa867b653508ded0c55fa88b447b25c'
$SteamDemo = $false
$StateVersion = '083d'
$ProfileFile = 'persistent.json'
$LanguageFolder = 'Languages'
if ($SteamDemo) {
    $PackageId = 'VNRevival.ProjectThrust.SteamDemo.26630951'
    $GameExe = 'Project THRUST.exe'
    $GameData = 'Project THRUST_Data'
    $StateVersion = 'steam-demo-26630951'
    $ProfileFile = 'persistent-steam-demo.json'
    $LanguageFolder = 'Languages\VNRevival Steam Demo'
}
$Utf8 = New-Object System.Text.UTF8Encoding($false)

function Write-Status([string]$Kind, [string]$Message) {
    [IO.File]::WriteAllText($StatusFile, "$Kind" + [char]10 + $Message, $Utf8)
}

function Get-Sha256([string]$Path) {
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    if (Test-Path -LiteralPath $Path) { throw "Expected a file: $Path" }
    return ''
}

function Get-SafePath([string]$Root, [string]$Relative) {
    $parts = $Relative.Replace('/', '\').Split('\')
    $path = [IO.Path]::GetFullPath($Root)
    foreach ($part in $parts) {
        if (!$part -or $part -eq '.' -or $part -eq '..' -or $part.EndsWith('.') -or
            $part.EndsWith(' ') -or $part.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) {
            throw "Unsafe path in the localization package: $Relative"
        }
        if (Test-Path -LiteralPath $path) {
            if ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "A localization path is a link: $path"
            }
        }
        $path = Join-Path $path $part
    }
    if ((Test-Path -LiteralPath $path) -and
        ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "A localization path is a link: $path"
    }
    return $path
}

function Get-CompatibleExecutable($Installation, $Config) {
    $hash = Get-Sha256 $Installation.Executable
    if ($null -eq $Config.compatibleBuilds -and $hash -ceq $GameHash) { return $hash }
    $approvedBuilds = @($Config.compatibleBuilds | Where-Object { $_.executableSHA256 -ceq $hash })
    if (!$approvedBuilds.Count -or $hash -cnotmatch '^[a-f0-9]{64}$') {
        throw 'This game executable is from an unsupported build. Use a localization installer verified for this build.'
    }
    $playerHash = Get-Sha256 (Get-SafePath $Installation.GameRoot 'UnityPlayer.dll')
    $managersHash = Get-Sha256 (Get-SafePath $Installation.DataRoot 'globalgamemanagers')
    $matchedBuilds = @($approvedBuilds | Where-Object {
        $_.unityPlayerSHA256 -ceq $playerHash -and $_.gameManagersSHA256 -ceq $managersHash
    })
    if ($matchedBuilds.Count -ne 1 -or !$playerHash -or !$managersHash) {
        throw 'The game runtime does not match a verified compatible build.'
    }
    return $hash
}

function Find-GameInstallation {
    $bases = if ($GamePath) { @($GamePath) } else { @($BaseDirectory, (Split-Path -Parent $BaseDirectory)) }
    if ($SteamDemo -and !$GamePath) {
        $steam = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
        if ($steam) { $bases += Join-Path $steam 'steamapps\common\Project T.H.R.U.S.T. Demo' }
    }
    foreach ($folder in $bases) {
        $root = [IO.Path]::GetFullPath($folder)
        foreach ($candidate in @($root, (Join-Path $root 'Project Thrust Private PC'))) {
            $exe = Get-SafePath $candidate $GameExe
            $data = Get-SafePath $candidate $GameData
            if ((Test-Path -LiteralPath $exe -PathType Leaf) -and (Test-Path -LiteralPath $data -PathType Container)) {
                return [pscustomobject]@{ GameRoot = $candidate; DataRoot = $data; Executable = $exe }
            }
        }
    }
    if ($SteamDemo) { throw 'Use Game folder to select the installed Project T.H.R.U.S.T. Demo directory.' }
    throw 'Use Game folder to select the folder with the extracted Private 0.8.3d game.'
}

function Assert-GameClosed {
    if (Get-Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessName -like 'Project T.H.R.U.S.T.*' -or
            ($SteamDemo -and $_.ProcessName -eq 'Project THRUST') }) {
        throw 'T.H.R.U.S.T. is running. Close the game before installing or launching.'
    }
}

function Get-InstallationStateRoot([string]$GameRoot, [string]$LocalData) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = $sha.ComputeHash($Utf8.GetBytes($GameRoot.ToLowerInvariant().TrimEnd('\'))) }
    finally { $sha.Dispose() }
    $installationId = -join ($hash[0..7] | ForEach-Object { $_.ToString('x2') })
    return Get-SafePath $LocalData ("VN Revival\Project THRUST\$StateVersion\" + $installationId)
}

function Read-Json([string]$Path) {
    return [IO.File]::ReadAllText($Path) | ConvertFrom-Json
}

# Replace from the destination volume so the policy also works across drive letters.
function Set-FileAtomic([string]$Source, [string]$Destination) {
    $parent = Split-Path -Parent $Destination
    [void][IO.Directory]::CreateDirectory($parent)
    $temporary = Join-Path $parent ('.vnr-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        [IO.File]::Copy($Source, $temporary)
        if ([IO.File]::Exists($Destination)) {
            [IO.File]::Replace($temporary, $Destination, [NullString]::Value)
        } else {
            [IO.File]::Move($temporary, $Destination)
        }
    } finally { [IO.File]::Delete($temporary) }
}

function Write-JsonAtomic($Value, [string]$Path) {
    $temporary = Join-Path (Split-Path -Parent $Path) ('.vnr-' + [guid]::NewGuid().ToString('N') + '.json')
    try {
        [IO.File]::WriteAllText($temporary, ($Value | ConvertTo-Json -Depth 12), $Utf8)
        Set-FileAtomic $temporary $Path
    } finally { [IO.File]::Delete($temporary) }
}

function Read-Receipt([string]$Path) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    $receipt = Read-Json $Path
    if ($receipt.packageID -ne $PackageId -or $receipt.schemaVersion -ne 1) {
        throw 'The previous localization receipt could not be verified.'
    }
    return $receipt
}

function Get-ProfileSelection([string]$Path, [string]$SelectedPack) {
    $encoded = ConvertTo-Json -InputObject $SelectedPack -Compress
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) {
        return '{ "lastLanguagePack": ' + $encoded + ' }'
    }
    $json = [IO.File]::ReadAllText($Path)
    $object = $json | ConvertFrom-Json
    if ($null -eq $object -or !$json.TrimStart().StartsWith('{') -or !$json.TrimEnd().EndsWith('}')) {
        throw 'The game settings are not a JSON object.'
    }
    $existing = @($object.PSObject.Properties | Where-Object { $_.Name -ieq 'lastLanguagePack' })
    if ($existing.Count -eq 1 -and [string]$existing[0].Value -ceq $SelectedPack) { return $null }
    # The game uses this top-level key. Preserve all unrelated settings as written.
    $tokens = [regex]::Matches($json, '"(?:[^"\\]|\\.)*"|[{}\[\]:,]|null')
    $depth = 0
    $field = -1
    for ($i = 0; $i -lt $tokens.Count; $i++) {
        $token = $tokens[$i].Value
        if ($token -eq '{' -or $token -eq '[') { $depth++; continue }
        if ($token -eq '}' -or $token -eq ']') { $depth--; continue }
        if ($depth -eq 1 -and $token -ieq '"lastLanguagePack"' -and
            $i + 2 -lt $tokens.Count -and $tokens[$i + 1].Value -eq ':') {
            if ($field -ne -1) { throw 'The game settings contain duplicate language keys.' }
            $field = $i + 2
        }
    }
    if ($field -ge 0) {
        $value = $tokens[$field]
        $gap = $json.Substring($tokens[$field-1].Index + 1, $value.Index - $tokens[$field-1].Index - 1)
        if ($gap.Trim() -or (!$value.Value.StartsWith('"') -and $value.Value -ne 'null')) {
            throw 'The game language setting is not a string.'
        }
        return $json.Remove($value.Index, $value.Length).Insert($value.Index, $encoded)
    }
    if ($existing.Count -gt 0) { throw 'The existing game language key could not be located.' }
    $close = $json.LastIndexOf('}')
    $separator = if ($object.PSObject.Properties.Name.Count) { ',' } else { '' }
    return $json.Insert($close, $separator + '"lastLanguagePack": ' + $encoded)
}

function Get-Target($Item, $Roots) {
    if (!$Roots.ContainsKey([string]$Item.root)) { throw 'Invalid transaction destination.' }
    if ($Item.root -eq 'profile' -and $Item.path -ne $ProfileFile) { throw 'Invalid settings destination.' }
    if ($Item.root -eq 'state' -and $Item.path -ne 'receipt.json') { throw 'Invalid receipt destination.' }
    return Get-SafePath $Roots[$Item.root] ([string]$Item.path)
}

function Recover-Transaction([string]$Transaction, $Roots) {
    if (!(Test-Path -LiteralPath $Transaction)) { return }
    $journal = Get-SafePath $Transaction 'state.json'
    if (Test-Path -LiteralPath $journal -PathType Leaf) {
        $state = Read-Json $journal
        if ($state.packageID -ne $PackageId -or $state.schemaVersion -ne 1) {
            throw 'The interrupted installation record could not be verified.'
        }
        if (!$state.committed) {
            foreach ($file in @($state.files)) {
                $target = Get-Target $file $Roots
                $hash = Get-Sha256 $target
                if ($hash -eq [string]$file.before) { continue }
                if ($hash -ne [string]$file.after) { throw "A file changed during recovery: $($file.path)" }
                if ($file.before) {
                    $backup = Get-SafePath $Transaction ("rollback\" + $file.root + "\" + $file.path)
                    if ((Get-Sha256 $backup) -ne $file.before) { throw "The rollback copy is damaged: $($file.path)" }
                    Set-FileAtomic $backup $target
                } else { [IO.File]::Delete($target) }
                if ((Get-Sha256 $target) -ne [string]$file.before) { throw "Rollback verification failed: $($file.path)" }
            }
        }
    }
    Remove-Item -LiteralPath $Transaction -Recurse -Force
}

function Stage-File($Item, [string]$Payload, [string]$Target, [string]$Stage, [string]$Before, [string]$OriginalBackup) {
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $Stage))
    if ($Item.deltas) {
        $deltaSource = $Target
        $delta = @($Item.deltas | Where-Object { $_.sourceSHA256 -eq $Before })
        if ($SteamDemo -and $delta.Count -eq 0 -and $OriginalBackup -and
            $Item.originalSHA256 -match '^[0-9a-f]{64}$') {
            if ((Get-Sha256 $OriginalBackup) -ne $Item.originalSHA256) {
                throw "The original Steam demo backup is missing or damaged: $($Item.path)"
            }
            $delta = @($Item.deltas | Where-Object { $_.sourceSHA256 -eq $Item.originalSHA256 })
            $deltaSource = $OriginalBackup
        }
        if ($delta.Count -ne 1) { throw "No delta exists for this game file: $($Item.path)" }
        $deltaPath = Get-SafePath $Payload $delta[0].path
        $tool = Get-SafePath $Payload 'Tools\xdelta3.exe'
        & $tool -D -d -s $deltaSource $deltaPath $Stage | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "The localized file could not be reconstructed: $($Item.path)" }
    } else {
        [IO.File]::Copy((Get-SafePath $Payload $Item.payloadPath), $Stage)
    }
    if ((Get-Sha256 $Stage) -ne $Item.payloadSHA256) { throw "Staged checksum mismatch: $($Item.path)" }
}

$mutex = New-Object Threading.Mutex($false, "Local\VNRevival.ProjectThrust.$StateVersion")
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another T.H.R.U.S.T. installer is working. Try again when it finishes.' }
    if ($Launch) {
        Write-Status 'WORKING' 'Finding the game and checking the selected language...'
    } else {
        Write-Status 'WORKING' 'Finding the game and validating the payload...'
    }
    $config = Read-Json (Get-SafePath $BaseDirectory 'Resources\PackageConfig.json')
    if ($config.packageID -ne $PackageId -or $config.schemaVersion -ne 1 -or !$config.payloadReady) {
        throw 'The localization package configuration is invalid.'
    }
    $languages = @($config.languages)
    $selected = @($languages | Where-Object { $_.runtimeCode -ceq $RuntimeCode })
    if ($languages.Count -ne 30 -or @($languages | Group-Object runtimeCode | Where-Object Count -ne 1).Count -or
        $selected.Count -ne 1) { throw 'The complete localization package or the selected language is missing.' }
    $sharedFiles = @($config.files)
    $files = @($sharedFiles) + @($languages | ForEach-Object { $_.file })
    if ($sharedFiles.Count -ne 5 -or @($files | Group-Object root,path | Where-Object Count -ne 1).Count) {
        throw 'The localization package file list is incomplete or contains duplicates.'
    }
    $installation = Find-GameInstallation
    $executableHash = Get-CompatibleExecutable $installation $config
    Assert-GameClosed
    $localData = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (!$localData) { throw 'Local application data was not found.' }
    $profile = Get-SafePath (Split-Path -Parent $localData) 'LocalLow\Pinebrook Games\Project THRUST'
    $stateRoot = Get-InstallationStateRoot $installation.GameRoot $localData
    $roots = @{ game=$installation.DataRoot; language=(Get-SafePath $profile $LanguageFolder); profile=$profile; state=$stateRoot }
    [void][IO.Directory]::CreateDirectory($stateRoot)
    $receiptPath = Get-SafePath $stateRoot 'receipt.json'
    $transaction = Get-SafePath $stateRoot 'transaction'
    Recover-Transaction $transaction $roots
    $previous = Read-Receipt $receiptPath
    if ($Launch -and ($null -eq $previous -or $previous.activeLanguage -cne $RuntimeCode)) {
        throw 'Install the selected language before launching.'
    }

    $checkedFiles = if ($Launch) { $sharedFiles + @($selected[0].file) } else { $files }
    $work = @()
    $installed = @()
    foreach ($item in $checkedFiles) {
        if ($item.root -notin @('game','language') -or $item.payloadSHA256 -notmatch '^[0-9a-f]{64}$') {
            throw 'Invalid payload destination or hash.'
        }
        $target = Get-Target $item $roots
        $before = Get-Sha256 $target
        if ($before -ne $item.payloadSHA256) {
            $knownSources = @([string]$item.originalSHA256) + @($item.deltas | ForEach-Object { $_.sourceSHA256 })
            $prior = @($previous.files | Where-Object { $_.root -eq $item.root -and $_.path -eq $item.path })
            if ($Launch) {
                if ($before -notin $knownSources) {
                    throw "An installed file changed and cannot be repaired safely: $($item.path)"
                }
                if ($prior.Count -ne 1 -or $prior[0].installedSHA256 -cne $item.payloadSHA256) {
                    throw "Install the selected language with this installer before launching: $($item.path)"
                }
            } elseif ($before -notin $knownSources -and ($prior.Count -ne 1 -or $before -cne $prior[0].installedSHA256)) {
                throw "A game file is unsupported or belongs to another mod: $($item.path)"
            }
            $work += [pscustomobject]@{ root=$item.root; path=$item.path; before=$before; after=$item.payloadSHA256; item=$item }
        }
        if (!$Launch) {
            $installed += [pscustomobject]@{ root=$item.root; path=$item.path; installedSHA256=$item.payloadSHA256 }
        }
    }

    $repairing = $Launch -and $work.Count -gt 0
    if (!$Launch -or $repairing) {
        $payload = Get-SafePath $BaseDirectory 'Resources\LocalizationPayload'
        foreach ($artifact in @($config.artifacts)) {
            if ((Get-Sha256 (Get-SafePath $payload $artifact.path)) -ne $artifact.sha256) {
                throw "A payload checksum does not match: $($artifact.path)"
            }
        }
    }

    $pack = Get-Target $selected[0].file $roots
    $settingsPath = Get-SafePath $profile $ProfileFile
    $seed = $settingsPath
    if ($SteamDemo -and !(Test-Path -LiteralPath $settingsPath)) {
        $sharedProfile = Get-SafePath $profile 'persistent.json'
        if (Test-Path -LiteralPath $sharedProfile -PathType Leaf) { $seed = $sharedProfile }
    }
    $settings = Get-ProfileSelection $seed $pack
    if ($null -eq $settings -and $seed -ne $settingsPath) { $settings = [IO.File]::ReadAllText($seed) }
    if ($work.Count -or $null -ne $settings -or !$previous -or $previous.activeLanguage -cne $RuntimeCode) {
        [void][IO.Directory]::CreateDirectory($transaction)
        try {
            if ($repairing) {
                Write-Status 'WORKING' 'Restoring localization on the verified game build...'
            } else {
                Write-Status 'WORKING' 'Staging game files and saving the chosen language...'
            }
            $stageRoot = Join-Path $transaction 'stage'
            [void][IO.Directory]::CreateDirectory($stageRoot)
            foreach ($entry in $work) {
                $target = Get-Target $entry $roots
                $stage = Get-SafePath $stageRoot ($entry.root + '\' + $entry.path)
                $originalBackup = if ($SteamDemo -and $entry.root -eq 'game' -and $entry.item.deltas) {
                    Get-SafePath $stateRoot ('original-backup\' + $entry.path)
                }
                Stage-File $entry.item $payload $target $stage $entry.before $originalBackup
                if ($entry.root -eq 'game' -and $entry.before -and $entry.before -eq $entry.item.originalSHA256) {
                    $original = Get-SafePath $stateRoot ('original-backup\' + $entry.path)
                    if (!(Test-Path -LiteralPath $original)) { Set-FileAtomic $target $original }
                    if ((Get-Sha256 $original) -ne $entry.before) { throw "The original backup is damaged: $($entry.path)" }
                }
            }
            if ($null -ne $settings) {
                $stagedProfile = Get-SafePath $stageRoot ('profile\' + $ProfileFile)
                [void][IO.Directory]::CreateDirectory((Split-Path -Parent $stagedProfile))
                [IO.File]::WriteAllText($stagedProfile, $settings, $Utf8)
                if ((Read-Json $stagedProfile).lastLanguagePack -cne $pack) { throw 'Could not stage the selected language.' }
                $work += [pscustomobject]@{ root='profile'; path=$ProfileFile; before=(Get-Sha256 $settingsPath); after=(Get-Sha256 $stagedProfile) }
            }
            if (!$Launch) {
                $stagedReceipt = Get-SafePath $stageRoot 'state\receipt.json'
                [void][IO.Directory]::CreateDirectory((Split-Path -Parent $stagedReceipt))
                Write-JsonAtomic ([pscustomobject]@{schemaVersion=1; packageID=$PackageId;
                    activeLanguage=$RuntimeCode; files=$installed}) $stagedReceipt
                $work += [pscustomobject]@{ root='state'; path='receipt.json'; before=(Get-Sha256 $receiptPath); after=(Get-Sha256 $stagedReceipt) }
            }

            foreach ($entry in $work) {
                $target = Get-Target $entry $roots
                if ((Get-Sha256 $target) -ne [string]$entry.before) { throw "A required file changed while staging: $($entry.path)" }
                if ($entry.before) {
                    $backup = Get-SafePath $transaction ('rollback\' + $entry.root + '\' + $entry.path)
                    Set-FileAtomic $target $backup
                    if ((Get-Sha256 $backup) -ne $entry.before) { throw "Could not verify the rollback copy: $($entry.path)" }
                }
            }
            $journal = Join-Path $transaction 'state.json'
            $state = [pscustomobject]@{schemaVersion=1; packageID=$PackageId; committed=$false;
                files=@($work | Select-Object root,path,before,after)}
            Write-JsonAtomic $state $journal
            Assert-GameClosed
            foreach ($entry in $work) {
                $target = Get-Target $entry $roots
                if ((Get-Sha256 $target) -ne [string]$entry.before) { throw "A required file changed during installation: $($entry.path)" }
                Set-FileAtomic (Get-SafePath $stageRoot ($entry.root + '\' + $entry.path)) $target
                if ((Get-Sha256 $target) -ne $entry.after) { throw "Could not verify the installed file: $($entry.path)" }
            }
            if ($repairing) {
                if ((Get-CompatibleExecutable $installation $config) -cne $executableHash) {
                    throw 'The game executable changed during repair.'
                }
                foreach ($item in $checkedFiles) {
                    if ((Get-Sha256 (Get-Target $item $roots)) -cne $item.payloadSHA256) {
                        throw "An installed file changed during repair: $($item.path)"
                    }
                }
            }
            $state.committed = $true
            Write-JsonAtomic $state $journal
        } finally { Recover-Transaction $transaction $roots }
    }

    if ($Launch) {
        Assert-GameClosed
        if ((Read-Json $settingsPath).lastLanguagePack -cne $pack) { throw 'The game language setting changed. Try launching again.' }
        Start-Process -FilePath $installation.Executable -WorkingDirectory $installation.GameRoot
    }
    Write-Status 'SUCCESS' $installation.GameRoot
    exit 0
} catch {
    try { Write-Status 'ERROR' $_.Exception.Message } catch { }
    exit 1
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
