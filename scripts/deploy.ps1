# Builds the container, deploys the Cloud Run Job and the daily 12:00 (Istanbul) Cloud Scheduler trigger.
# Usage (PowerShell):  .\scripts\deploy.ps1
$ErrorActionPreference = "Continue"
$g = "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
$env:Path = "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin;" + $env:Path  # for docker-credential-gcloud
$root = Split-Path $PSScriptRoot -Parent
# Non-secret settings (GCP_PROJECT, GCS_BUCKET) are read from .env
$cfg = @{}; Get-Content "$root\.env" | Where-Object { $_ -match '^(GCP_PROJECT|GCS_BUCKET)=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $cfg[$k] = $v.Trim() }
$p = $cfg.GCP_PROJECT; $bucket = $cfg.GCS_BUCKET
if (-not $p -or -not $bucket) { throw "GCP_PROJECT / GCS_BUCKET missing in .env" }
$r = "us-central1"
$sa = "pinkworld-runner@$p.iam.gserviceaccount.com"
$image = "$r-docker.pkg.dev/$p/pinkworld/daily:latest"

& $g auth configure-docker "$r-docker.pkg.dev" --quiet
docker build -t $image $root
if ($LASTEXITCODE) { throw "docker build failed" }
docker push $image
if ($LASTEXITCODE) { throw "docker push failed" }

& $g run jobs deploy pinkworld-daily --image $image --region $r --project $p `
  --service-account $sa --task-timeout 45m --max-retries 1 --memory 1Gi `
  --set-env-vars "GCP_PROJECT=$p,GCS_BUCKET=$bucket" `
  --set-secrets "ANTHROPIC_API_KEY=ANTHROPIC_API_KEY:latest,IG_ACCESS_TOKEN=IG_ACCESS_TOKEN:latest,IG_USER_ID=IG_USER_ID:latest,TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest,TELEGRAM_CHAT_ID=TELEGRAM_CHAT_ID:latest"
if ($LASTEXITCODE) { throw "job deploy failed" }

$uri = "https://run.googleapis.com/v2/projects/$p/locations/$r/jobs/pinkworld-daily:run"
& $g scheduler jobs describe pinkworld-daily-12 --location $r --project $p *> $null
$verb = if ($LASTEXITCODE -eq 0) { "update" } else { "create" }
& $g scheduler jobs $verb http pinkworld-daily-12 --location $r --project $p `
  --schedule "0 12 * * *" --time-zone "Europe/Istanbul" --http-method POST --uri $uri `
  --oauth-service-account-email $sa
if ($LASTEXITCODE) { throw "scheduler failed" }
"Deploy tamam: her gün 12:00 (Europe/Istanbul)."
