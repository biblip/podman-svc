# install-docker-wsl.ps1

$ubuntuName = "Ubuntu-24.04"
$dockerCliPath = "$env:LOCALAPPDATA\DockerCLI"
$dockerExeUrl = "https://download.docker.com/win/static/stable/x86_64/docker-28.0.0.zip"
$dockerSock = "unix://\\wsl.localhost\$ubuntuName\var\run\docker.sock"
$dockerExe = "$dockerCliPath\docker.exe"

function Ensure-AdminRights {
    if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
        Write-Host " "
        Write-Host "⚠️  This step requires administrator privileges." -ForegroundColor Yellow
        Write-Host "➡️ Reason: $args\n" -ForegroundColor Gray

        do {
            $response = Read-Host "❓ Do you want to continue and allow the script to request elevation? (y/n)"
        } while ($response -notin @('y', 'Y', 'n', 'N'))

        if ($response -in @('n', 'N')) {
            Write-Host " "
            Write-Host "⛔ Aborted by user." -ForegroundColor Red
            exit 1
        }

        Write-Host " "
        Write-Host "🔐 Requesting elevation..." -ForegroundColor Cyan
        $psArgs = "-ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`""
        Start-Process powershell -Verb runAs -ArgumentList $psArgs
        exit
    }
}

function Is-WSLInstalled {
    try {
        wsl -l | Out-Null
        return $true
    } catch {
        return $false
    }
}

function Enable-WSLFeatures {
    if (-not (Is-WSLInstalled)) {
        Ensure-AdminRights "Enable WSL and VirtualMachinePlatform features using DISM."
        Write-Host "🔧 Enabling WSL and VirtualMachinePlatform..."
        dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart | Out-Null
        dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart | Out-Null
        wsl --set-default-version 2
        Write-Host "✅ WSL features enabled. You may need to reboot."
    } else {
        Write-Host "✅ WSL and VirtualMachinePlatform already enabled."
    }
}

function Ensure-UbuntuInstalled {
    $installed = wsl.exe -l -q | Where-Object { $_ -eq $ubuntuName }
    if (-not $installed) {
        Ensure-AdminRights "Install Ubuntu-24.04 WSL distro."
        Write-Host "⬇️ Installing [$ubuntuName] via WSL..."
        wsl --install -d $ubuntuName
        Write-Host "✅ Ubuntu is now installing. Please reboot and re-run the script."
        exit
    } else {
        Write-Host "✅ [$ubuntuName] is already installed."
    }
}

function Set-UbuntuAsDefaultIfNone {
    $defaultLine = (wsl.exe -l -v | Where-Object { $_ -match '\*' })
    if (-not $defaultLine) {
        Write-Host "ℹ️ No default WSL distro set. Setting [$ubuntuName] as default..."
        wsl --set-default $ubuntuName
    } else {
        $defaultName = ($defaultLine -replace '^\*', '' -replace '\s{2,}', ',' | ConvertFrom-Csv -Header "Name","State","Version").Name
        if ($defaultName -ne $ubuntuName) {
            Write-Host "ℹ️ Current default WSL distro is [$defaultName]. Leaving as-is."
            Write-Host "👉 You may set [$ubuntuName] as default later with:"
            Write-Host "   wsl --set-default $ubuntuName" -ForegroundColor Yellow
        }
    }
}

function Install-DockerCLI-ToUserSpace {
    if (-not (Test-Path $dockerExe)) {
        Write-Host "⬇️ Downloading Docker CLI to $dockerCliPath"
        New-Item -ItemType Directory -Force -Path $dockerCliPath | Out-Null
        $zipPath = "$env:TEMP\docker-cli.zip"
        Invoke-WebRequest -Uri $dockerExeUrl -OutFile $zipPath
        Expand-Archive -Path $zipPath -DestinationPath $dockerCliPath -Force
        Remove-Item $zipPath
        Write-Host "✅ docker.exe installed locally."
    } else {
        Write-Host "✅ Docker CLI already exists at [$dockerExe]."
    }
}

function Copy-BinaryToWSL {
    param (
        [string]$SourceFile,
        [string]$UbuntuDistro,
        [string]$TargetPath
    )

    if (-not (Test-Path $SourceFile)) {
        throw "Source file not found: $SourceFile"
    }

    $bytes = [System.IO.File]::ReadAllBytes($SourceFile)

    $bashCommand = "cat > '$TargetPath'"
    $arguments = "-d $UbuntuDistro -- bash -c ""$bashCommand"""

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "wsl.exe"
    $psi.Arguments = $arguments
    $psi.RedirectStandardInput = $true
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($psi)

    $proc.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length)
    $proc.StandardInput.BaseStream.Flush()
    $proc.StandardInput.Close()
    $proc.WaitForExit()

    if ($proc.ExitCode -ne 0) {
        throw "❌ Failed to copy binary to WSL. Exit code: $($proc.ExitCode)"
    }

    Write-Host "✅ Successfully copied binary to $TargetPath" -ForegroundColor Green
}

function Copy-DockerInstallScriptToWSL {
    $linuxUser = wsl -d $ubuntuName -- bash -c "whoami"
    $targetPath = "/home/$linuxUser/docker-install.sh"
    $targetDir = "/home/$linuxUser"
    $sourceScript = Join-Path $PSScriptRoot "docker-install.sh"

    if (-not (Test-Path $sourceScript)) {
        Write-Host "❌ Could not find docker-install.sh in the script directory." -ForegroundColor Red
        exit 1
    }

    wsl -d $ubuntuName -- bash -c "rm -f $targetPath"

    Write-Host "📄 Copying docker-install.sh to: $targetPath"

    Copy-BinaryToWSL -SourceFile $sourceScript `
                 -UbuntuDistro "Ubuntu-24.04" `
                 -TargetPath $targetPath

    wsl -d $ubuntuName -- chmod +x "$targetPath"

    Write-Host ""
    Write-Host "📦 Docker install script copied to your Ubuntu home directory."
    Write-Host "👉 To finish installation, open Ubuntu and run:" -ForegroundColor Yellow
    Write-Host "   bash ~/docker-install.sh" -ForegroundColor Green
    Write-Host ""
}

function Show-Final-Instructions {
    Write-Host " "
    Write-Host "🎉 Windows-side Docker CLI is ready!"
    Write-Host "💡 To use Docker from PowerShell, run:"
    Write-Host "   `$env:DOCKER_HOST = `"$dockerSock`""
    Write-Host "   & `"$dockerExe`" version" -ForegroundColor Green
    Write-Host "   & `"$dockerExe`" run hello-world" -ForegroundColor Green
}

# -------- MAIN LOGIC --------

if (-not (Is-WSLInstalled)) {
    Ensure-AdminRights "Install WSL runtime."
    wsl --install
    Write-Host "✅ WSL installed. Please reboot and re-run the script."
    exit
}

Enable-WSLFeatures
Ensure-UbuntuInstalled
Set-UbuntuAsDefaultIfNone
Install-DockerCLI-ToUserSpace
Copy-DockerInstallScriptToWSL
Show-Final-Instructions
