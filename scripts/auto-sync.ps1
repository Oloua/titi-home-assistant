Set-Location "C:\Users\AngeOlou\Projects\titi-home-assistant"
while ($true) {
  Start-Sleep -Seconds 30
  if (git status --porcelain) {
    git add -A
    git commit -m "auto-sync $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-Null
    git push 2>$null
  }
}
