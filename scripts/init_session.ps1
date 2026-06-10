# init_session.ps1 - Initialisation de l'environnement de travail SIGFOR
# A executer au debut de chaque session PowerShell avant toute commande
# Usage : . D:\SIGFOR\scripts\init_session.ps1

# --- Verification de l'espace disque D: ---
$disque = Get-PSDrive D
$libreGo = [math]::Round($disque.Free / 1GB, 2)
if ($libreGo -lt 5) {
    Write-Warning "ATTENTION : seulement $libreGo Go libres sur D: - verifiez l'espace avant toute operation volumineuse."
} else {
    Write-Host "Espace libre D: ${libreGo} Go" -ForegroundColor Green
}

# --- Variables d'environnement - tout sur D:, jamais sur C: ---
$env:TEMP                = "D:\SIGFOR\tmp"
$env:TMP                 = "D:\SIGFOR\tmp"
$env:PIP_CACHE_DIR       = "D:\SIGFOR\.cache\pip"
$env:PYTHONPYCACHEPREFIX = "D:\SIGFOR\.cache\pycache"

# npm (si utilise ulterieurement)
# npm config set cache D:\SIGFOR\.cache\npm

# --- PostgreSQL bin dans le PATH ---
$pgBin = "D:\PostgreSQL\18\bin"
if (Test-Path $pgBin) {
    if ($env:PATH -notlike "*$pgBin*") {
        $env:PATH = "$pgBin;$env:PATH"
    }
    Write-Host "PostgreSQL 18 bin : $pgBin (dans PATH)" -ForegroundColor Green
} else {
    Write-Warning "PostgreSQL bin introuvable : $pgBin"
}

# --- Activation du virtualenv Python ---
$venv = "D:\SIGFOR\.venv\Scripts\Activate.ps1"
if (Test-Path $venv) {
    . $venv
    Write-Host "Virtualenv active : D:\SIGFOR\.venv" -ForegroundColor Green
} else {
    Write-Warning "Virtualenv introuvable - a creer via : python -m venv D:\SIGFOR\.venv"
}

# --- Verification que rien ne pointe vers C: ---
$varsOK = ($env:TEMP -like "D:\*") -and ($env:TMP -like "D:\*") -and ($env:PIP_CACHE_DIR -like "D:\*")
if ($varsOK) {
    Write-Host "Variables d'environnement : toutes sur D:" -ForegroundColor Green
} else {
    Write-Error "ERREUR : une variable pointe encore vers C: - corrigez avant de continuer."
}

Write-Host ""
Write-Host "Environnement SIGFOR initialise. Repertoire de travail : D:\SIGFOR" -ForegroundColor Cyan
