# Render the as-built diagrams (final report Chapters 4-5) to PNG next to their sources.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$config = Join-Path (Split-Path -Parent $root) 'mermaid-config.json'
$npx = (Get-Command 'npx.cmd' -ErrorAction Stop).Source
foreach ($source in Get-ChildItem -Path $root -Filter '*.mmd') {
    $output = [System.IO.Path]::ChangeExtension($source.FullName, '.png')
    Write-Host "Rendering $($source.BaseName)"
    & $npx -y --package '@mermaid-js/mermaid-cli' mmdc -i $source.FullName -o $output -c $config -b white -s 3
    if ($LASTEXITCODE -ne 0) { throw "Mermaid rendering failed for $($source.BaseName)." }
}
