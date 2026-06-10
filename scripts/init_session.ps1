# init_session.ps1 — Initialisation de l'environnement de travail SIGFOR
# À exécuter au début de chaque session PowerShell avant toute commande
# Usage : . D:\SIGFOR\scripts\init_session.ps1

# --- Vérification de l'espace disque D: ---
$disque = Get-PSDrive D
$libreGo = [math]::Round($disque.Free / 1GB, 2)
if ($libreGo -lt 5) {
    Write-Warning "ATTENTION : moins de $libreGo Go libres sur D: — vérifiez l'espace avant toute opération volumineuse."
} else {
    Write-Host "Espace libre D: ${libreGo} Go" -ForegroundColor Green
}

# --- Variables d'environnement — tout sur D:, jamais sur C: ---
$env:TEMP                = "D:\SIGFOR\tmp"
$env:TMP                 = "D:\SIGFOR\tmp"
$env:PIP_CACHE_DIR       = "D:\SIGFOR\.cache\pip"
$env:PYTHONPYCACHEPREFIX = "D:\SIGFOR\.cache\pycache"

# npm (si utilisé ultérieurement)
# npm config set cache D:\SIGFOR\.cache\npm

# --- Activation du virtualenv Python ---
$venv = "D:\SIGFOR\.venv\Scripts\Activate.ps1"
if (Test-Path $venv) {
    . $venv
    Write-Host "Virtualenv activé : D:\SIGFOR\.venv" -ForegroundColor Green
} else {
    Write-Warning "Virtualenv introuvable — à créer via : python -m venv D:\SIGFOR\.venv"
}

# --- Vérification que rien ne pointe vers C: ---
$varsOK = ($env:TEMP -like "D:\*") -and ($env:TMP -like "D:\*") -and ($env:PIP_CACHE_DIR -like "D:\*")
if ($varsOK) {
    Write-Host "Variables d'environnement : toutes sur D:" -ForegroundColor Green
} else {
    Write-Error "ERREUR : une variable pointe encore vers C: — corrigez avant de continuer."
}

Write-Host ""
Write-Host "Environnement SIGFOR initialisé. Répertoire de travail : D:\SIGFOR" -ForegroundColor Cyan
