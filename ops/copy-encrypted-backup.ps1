[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_.@-]+$')]
    [string]$TargetHost = 'nauter@192.168.100.15',

    [string]$Destination = 'C:\Users\t001521\Backups\CalculaSalario'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

foreach ($commandName in 'ssh', 'scp') {
    if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
        throw "Comando ausente: $commandName"
    }
}

$destinationPath = [System.IO.Path]::GetFullPath($Destination)
[System.IO.Directory]::CreateDirectory($destinationPath) | Out-Null

Write-Host 'Será solicitado sudo no terminal remoto. Não envie a senha ao chat.'
& ssh -t $TargetHost 'sudo /usr/local/sbin/calcula-salario-export-backup'
if ($LASTEXITCODE -ne 0) {
    throw 'Falha ao preparar o backup criptografado no srvinfra.'
}

$remoteDirectory = '/var/lib/calcula-salario/exports'
$filename = (& ssh $TargetHost "find $remoteDirectory -maxdepth 1 -type f -name '*.backup.age' -printf '%f\n' | sort | tail -n 1").Trim()
if ($LASTEXITCODE -ne 0 -or $filename -notmatch '^calcula_salario_\d{8}T\d{6}Z_\d+\.\d+\.\d+\.backup\.age$') {
    throw "Nome remoto inválido ou ausente: $filename"
}

$temporaryDirectory = Join-Path $destinationPath ('.transfer-' + [guid]::NewGuid().ToString('N'))
$temporaryPath = [System.IO.Path]::GetFullPath($temporaryDirectory)
if (-not $temporaryPath.StartsWith($destinationPath + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Diretório temporário fora do destino autorizado.'
}

[System.IO.Directory]::CreateDirectory($temporaryPath) | Out-Null
try {
    & scp "${TargetHost}:${remoteDirectory}/${filename}" "${TargetHost}:${remoteDirectory}/${filename}.sha256" $temporaryPath
    if ($LASTEXITCODE -ne 0) {
        throw 'Falha na transferência SCP.'
    }

    $downloadedFile = Join-Path $temporaryPath $filename
    $downloadedChecksum = "$downloadedFile.sha256"
    $expectedHash = ((Get-Content -Raw -Encoding ascii -LiteralPath $downloadedChecksum).Trim() -split '\s+')[0].ToUpperInvariant()
    if ($expectedHash -notmatch '^[0-9A-F]{64}$') {
        throw 'Checksum remoto inválido.'
    }
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $downloadedFile).Hash.ToUpperInvariant()
    if ($actualHash -ne $expectedHash) {
        throw 'Checksum divergente após a transferência.'
    }

    $finalFile = Join-Path $destinationPath $filename
    $finalChecksum = "$finalFile.sha256"
    if (Test-Path -LiteralPath $finalFile) {
        $existingHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $finalFile).Hash.ToUpperInvariant()
        if ($existingHash -ne $expectedHash) {
            throw "Já existe arquivo com o mesmo nome e conteúdo divergente: $finalFile"
        }
        Write-Host "Cópia já validada: $finalFile"
    }
    else {
        Move-Item -LiteralPath $downloadedFile -Destination $finalFile
        Move-Item -LiteralPath $downloadedChecksum -Destination $finalChecksum
        Write-Host "Cópia criptografada validada: $finalFile"
    }
}
finally {
    if (Test-Path -LiteralPath $temporaryPath) {
        Remove-Item -LiteralPath $temporaryPath -Recurse -Force
    }
}
