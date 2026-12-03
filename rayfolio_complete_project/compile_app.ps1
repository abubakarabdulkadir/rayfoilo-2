# compile_app.ps1
$logoFile = Join-Path $PSScriptRoot "assets\logo_b64.js"
$logoData = Get-Content -Path $logoFile -Raw
if ($logoData -match "'(data:image/[^']+)'") {
    $logoUri = $matches[1]
} else {
    Write-Error "Could not find logo URI in $logoFile"
    exit 1
}

$templatePath = Join-Path $PSScriptRoot "template.html"
$template = Get-Content -Path $templatePath -Raw -Encoding UTF8

$finalHtml = $template.Replace("__RAYFOLIO_LOGO_URI__", $logoUri)

$indexPath = Join-Path $PSScriptRoot "index.html"
[System.IO.File]::WriteAllText($indexPath, $finalHtml, [System.Text.Encoding]::UTF8)

Write-Output "Successfully compiled index.html! Size: $($finalHtml.Length) bytes."
