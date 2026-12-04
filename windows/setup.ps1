# Sales Dashboard - one time setup for Windows.
# Installs Python (if missing), the app libraries, the PDF reader (Poppler),
# asks for the login password and puts a "Sales Dashboard" icon on the Desktop.
param([switch]$PasswordOnly)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$App = Split-Path -Parent $PSScriptRoot
Set-Location $App

function Step($n, $text) { Write-Host ""; Write-Host "[$n] $text" -ForegroundColor Green }

function Set-AppPassword {
    while ($true) {
        $p1 = Read-Host "Choose a login password for the dashboard" -AsSecureString
        $p2 = Read-Host "Type the same password again" -AsSecureString
        $a = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($p1))
        $b = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($p2))
        if ($a.Length -lt 4) { Write-Host "Password must be at least 4 characters." -ForegroundColor Yellow; continue }
        if ($a -ne $b) { Write-Host "The two passwords do not match. Try again." -ForegroundColor Yellow; continue }
        break
    }
    $safe = $a.Replace('\', '\\').Replace('"', '\"')
    New-Item -ItemType Directory -Force -Path "$App\.streamlit" | Out-Null
    [IO.File]::WriteAllText("$App\.streamlit\secrets.toml", "APP_PASSWORD = `"$safe`"`r`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host "Password saved." -ForegroundColor Green
}

if ($PasswordOnly) { Set-AppPassword; exit 0 }

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "   Sales Dashboard - Setup (one time only)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "Internet is needed for this setup. It takes about 5 minutes."

# 1. Python
Step 1 "Checking Python..."
function Find-Python {
    foreach ($c in @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "C:\Program Files\Python313\python.exe",
        "C:\Program Files\Python312\python.exe",
        "C:\Program Files\Python311\python.exe")) {
        if (Test-Path $c) { return $c }
    }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $exe = & py -3 -c "import sys; print(sys.executable if sys.version_info >= (3, 10) else '')" 2>$null
        if ($exe -and (Test-Path $exe)) { return $exe }
    }
    return $null
}
$Python = Find-Python
if (-not $Python) {
    Write-Host "Python not found. Downloading and installing Python 3.12 (about 25 MB)..."
    $inst = "$env:TEMP\python-3.12.10-amd64.exe"
    Invoke-WebRequest "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe" -OutFile $inst
    Start-Process $inst -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0" -Wait
    $Python = Find-Python
    if (-not $Python) { throw "Python could not be installed. Please install Python 3.12 from python.org and run Setup again." }
}
Write-Host "Using Python: $Python"

# 2. App libraries in a private folder (.venv), so nothing else on the PC is touched
Step 2 "Installing the app libraries (this is the longest step)..."
if (-not (Test-Path "$App\.venv\Scripts\python.exe")) { & $Python -m venv "$App\.venv" }
$VPy = "$App\.venv\Scripts\python.exe"
& $VPy -m pip install --upgrade pip --quiet --disable-pip-version-check
& $VPy -m pip install -r "$App\requirements.txt" --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { throw "Library install failed. Check the internet connection and run Setup again." }

# 3. Poppler (reads the PDF reports)
Step 3 "Checking the PDF reader (Poppler)..."
$pdftotext = "$App\tools\poppler\Library\bin\pdftotext.exe"
if (-not (Test-Path $pdftotext)) {
    Write-Host "Downloading Poppler (about 16 MB)..."
    $zip = "$env:TEMP\poppler.zip"; $tmp = "$env:TEMP\poppler_extract"
    Invoke-WebRequest "https://github.com/oschwartz10612/poppler-windows/releases/download/v25.07.0-0/Release-25.07.0-0.zip" -OutFile $zip
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip -DestinationPath $tmp -Force
    $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force -Path "$App\tools" | Out-Null
    if (Test-Path "$App\tools\poppler") { Remove-Item "$App\tools\poppler" -Recurse -Force }
    Move-Item $inner.FullName "$App\tools\poppler"
}
Write-Host "PDF reader ready."

# 4. Password
Step 4 "Login password"
if (Test-Path "$App\.streamlit\secrets.toml") {
    $ans = Read-Host "A password is already set. Change it? (y/n)"
    if ($ans -match '^[yY]') { Set-AppPassword }
} else { Set-AppPassword }

# 5. Desktop icon
Step 5 "Creating the Desktop icon..."
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Sales Dashboard.lnk"))
$lnk.TargetPath = "$App\Start Sales Dashboard.bat"
$lnk.WorkingDirectory = $App
$lnk.IconLocation = "$env:SystemRoot\System32\imageres.dll,144"
$lnk.WindowStyle = 7
$lnk.Description = "Open the Sales Dashboard"
$lnk.Save()

Write-Host ""
Write-Host "Setup complete. Double-click 'Sales Dashboard' on the Desktop to open it." -ForegroundColor Cyan
