# Publishes a GitHub Release of the SE2 Plugin Hub, so people can download it ready to use.
# The README's download link (releases/latest/download/SE2PluginHub.zip) always points at the
# newest release.
#
# Usage, in PowerShell in this folder:
#   .\publish-release.ps1 -Version 1.0.0              zip and publish release v1.0.0
#   .\publish-release.ps1 -Version 1.0.0 -ZipOnly     only make dist\SE2PluginHub.zip (nothing uploaded)
#   .\publish-release.ps1 -Version 1.0.0 -CreateRepo  first time only: make the public GitHub repo
#                                                     GreenDAS/SE2PluginHub, commit, push, then publish
#
# Commit and push your changes first. The release is tagged on the commit that is on GitHub, so
# the files in the release always match the source there; the script stops if they differ.
#
# What it does:
#   1. Collects only what a user needs in a temporary folder:
#        PluginHub.pyw, PluginHub.cmd   the hub and its double-click starter
#        exclude.txt                    the default exclude list (the hub remakes it if deleted)
#        README.txt                     this repo's README as plain text, including the safety
#                                       warning (users may have nothing that shows Markdown)
#        LICENSE.txt                    the MIT licence
#      Never included: PluginHub-settings.json (your own ticks and folder paths) and backups.
#   2. Zips them into dist\SE2PluginHub.zip (dist\ is git-ignored) and prints its SHA256.
#   3. Creates the release v<Version> on GitHub, with the SHA256 and the safety warning in the
#      release notes, and uploads the zip. It signs in with the GitHub sign-in git already saved
#      on this PC (Git Credential Manager), read through "git credential fill". The token stays
#      in memory and is only sent to GitHub.
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [switch]$ZipOnly,
    [switch]$CreateRepo
)
$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
$name = "SE2PluginHub"
$owner = "GreenDAS"
$files = @("PluginHub.pyw", "PluginHub.cmd", "exclude.txt")

# Notes in the zip are plain .txt files. This turns README.md into readable plain text: headings
# get an underline, links become "text (address)", and Markdown marks (**, `, code fences) are dropped.
function ConvertTo-PlainText([string]$markdown) {
    $lines = foreach ($line in ($markdown -replace "`r`n", "`n") -split "`n") {
        if ($line -match '^\s*```') { continue }
        $line = [regex]::Replace($line, '\[([^\]]+)\]\((#[^)]*)\)', '$1')        # links inside this page
        $line = [regex]::Replace($line, '\[([^\]]+)\]\(([^)]+)\)', '$1 ($2)')    # other links
        $line = $line.Replace('**', '').Replace('`', '')
        if ($line -match '^(#{1,6})\s+(.*)$') {
            $title = $Matches[2]
            $title
            $(if ($Matches[1].Length -eq 1) { '=' } else { '-' }) * $title.Length
        } else { $line }
    }
    # CRLF line endings so old Notepad shows the lines correctly too.
    return ($lines -join "`r`n")
}

# Ask git for the saved GitHub sign-in. The request goes to git from a small temporary file
# (it holds no secret), because text piped from Windows PowerShell reaches git with an
# encoding marker in front, and git then rejects the request.
function Get-GitHubHeaders {
    $request = [IO.Path]::GetTempFileName()
    [IO.File]::WriteAllText($request, "protocol=https`nhost=github.com`n`n", (New-Object Text.ASCIIEncoding))
    $cred = cmd /c "git credential fill < `"$request`""
    Remove-Item $request
    $token = ($cred | Where-Object { $_ -like 'password=*' } | Select-Object -First 1) -replace '^password=', ''
    if (-not $token) { throw "No saved GitHub sign-in found. Push once with git so it signs you in, then try again." }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    return @{ Authorization = "token $token"; Accept = "application/vnd.github+json"; "User-Agent" = "$name-publish-release" }
}

# First time only: make the public repo on GitHub, then commit this folder and push it.
if ($CreateRepo) {
    $headers = Get-GitHubHeaders
    $exists = $true
    try { Invoke-RestMethod -Uri "https://api.github.com/repos/$owner/$name" -Headers $headers | Out-Null }
    catch { $exists = $false }
    if (-not $exists) {
        $body = @{
            name        = $name
            description = "SE2 Plugin Hub: builds the Steam launch line for Space Engineers 2 plugins. Official copy by GreenDAS."
            private     = $false
            has_wiki    = $false
        } | ConvertTo-Json
        Invoke-RestMethod -Method Post -Uri "https://api.github.com/user/repos" -Headers $headers -Body $body -ContentType "application/json" | Out-Null
        Write-Host "Created https://github.com/$owner/$name"
    }
    if (-not (Test-Path (Join-Path $repo ".git"))) {
        git -C $repo init -q -b main
        git -C $repo remote add origin "https://github.com/$owner/$name.git"
    }
    git -C $repo add -A
    if (git -C $repo status --porcelain) { git -C $repo commit -q -m "SE2 Plugin Hub $Version" }
    git -C $repo push -u origin main
    if ($LASTEXITCODE -ne 0) { throw "git push failed" }
}

# Before zipping anything for a release, make sure the files here are exactly what is on GitHub.
if (-not $ZipOnly) {
    if (git -C $repo status --porcelain) { throw "There are uncommitted changes. Commit and push them first." }
    git -C $repo fetch -q origin main
    if ((git -C $repo rev-parse HEAD) -ne (git -C $repo rev-parse origin/main)) {
        throw "This folder and GitHub's main branch differ. Push (or pull) first."
    }
}

# 1. Collect the files in an empty temporary folder, so nothing left over gets zipped.
$dist = Join-Path $repo "dist"
$stage = Join-Path $dist "release-stage"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory $stage -Force | Out-Null
foreach ($f in $files) { Copy-Item (Join-Path $repo $f) $stage }
$readme = ConvertTo-PlainText (Get-Content (Join-Path $repo "README.md") -Raw -Encoding UTF8)
[IO.File]::WriteAllText((Join-Path $stage "README.txt"), $readme, (New-Object Text.UTF8Encoding $false))
Copy-Item (Join-Path $repo "LICENSE") (Join-Path $stage "LICENSE.txt")

# 2. Zip. Entry names are plain file names: Compress-Archive in Windows PowerShell 5.1 writes
#    backslashes, which non-Windows unzip tools treat as part of the file name.
$zip = Join-Path $dist "$name.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::Open($zip, 'Create')
try {
    foreach ($f in Get-ChildItem $stage -File) {
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $f.FullName, $f.Name) | Out-Null
    }
} finally { $archive.Dispose() }
$sha = (Get-FileHash $zip -Algorithm SHA256).Hash
Write-Host "$zip made with:"
Get-ChildItem $stage -File | ForEach-Object { Write-Host ("  {0,-24} {1,9:N0} bytes" -f $_.Name, $_.Length) }
Write-Host "SHA256: $sha"
Remove-Item $stage -Recurse -Force
if ($ZipOnly) { return }

# 3. Publish. "owner/repo" comes from the origin remote, e.g. https://github.com/GreenDAS/SE2PluginHub.git
$remote = git -C $repo remote get-url origin
if ($remote -notmatch 'github\.com[/:]([^/]+/[^/]+?)(\.git)?$') { throw "origin is not a GitHub repo: $remote" }
$slug = $Matches[1]
$headers = Get-GitHubHeaders
$tag = "v$Version"
$notes = @"
Ready to use: download **$name.zip** below, unzip it next to your plugin folders, and follow the steps in README.txt. You need Python 3.

**Be careful.** If you don't trust this, don't install it. If someone sends you a copy, don't just blindly run it. Get it only from this repo (github.com/$slug), not secondhand off the internet.

SHA256 of $name.zip: ``$sha``
Check yours in PowerShell with ``Get-FileHash .\$name.zip``. If it doesn't match, don't run it.
"@
$body = @{
    tag_name         = $tag
    target_commitish = (git -C $repo rev-parse HEAD)
    name             = "SE2 Plugin Hub $tag"
    body             = $notes
} | ConvertTo-Json
$release = Invoke-RestMethod -Method Post -Uri "https://api.github.com/repos/$slug/releases" -Headers $headers -Body $body -ContentType "application/json"
Invoke-RestMethod -Method Post -Uri "https://uploads.github.com/repos/$slug/releases/$($release.id)/assets?name=$name.zip" `
    -Headers $headers -InFile $zip -ContentType "application/zip" | Out-Null
Write-Host "Published $($release.html_url)"
