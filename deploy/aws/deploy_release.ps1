<#
.SYNOPSIS
    End-to-end AWS release deployment script for SmartRegression AI.
.DESCRIPTION
    Reads Terraform outputs from infra/terraform/environments/prod and performs:
      1. Build & push hardened backend Docker image (linux/amd64) to Amazon ECR
      2. Execute forward-only RDS PostgreSQL migration + runtime grants via AWS SSM
      3. Roll out new backend container across EC2 Auto Scaling Group (SSM or ASG Instance Refresh)
      4. Build React/Vite frontend and sync to private S3 bucket (served via CloudFront OAC)
      5. Invalidate Amazon CloudFront distribution cache (/*)
.EXAMPLE
    .\deploy\aws\deploy_release.ps1
.EXAMPLE
    .\deploy\aws\deploy_release.ps1 -ImageTag "v1.0.0" -RollingRefresh
#>
[CmdletBinding()]
param(
    [string]$TerraformDir = (Join-Path $PSScriptRoot "..\..\infra\terraform\environments\prod"),
    [string]$AwsRegion = "ap-southeast-1",
    [string]$ImageTag = "",
    [switch]$SkipBackendBuild,
    [switch]$SkipMigration,
    [switch]$SkipFrontend,
    [switch]$RollingRefresh
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$TfPath = (Resolve-Path $TerraformDir).Path

function Assert-LastExitCode([string]$StepName) {
    if ($LASTEXITCODE -ne 0) {
        throw "Step '$StepName' failed with exit code $LASTEXITCODE."
    }
}

Write-Host "==> Reading Terraform outputs from $TfPath" -ForegroundColor Cyan
$TfJson = terraform -chdir="$TfPath" output -json
Assert-LastExitCode "terraform output"
$Outputs = $TfJson | ConvertFrom-Json

$EcrRepo        = $Outputs.ecr_repository_url.value
$FrontendBucket = $Outputs.frontend_bucket_name.value
$DistributionId = $Outputs.cloudfront_distribution_id.value
$AsgName        = $Outputs.asg_name.value
$DbSecretArn    = $Outputs.db_secret_arn.value
$RdsEndpoint    = $Outputs.rds_endpoint.value
$AppUrl         = $Outputs.app_url.value

$RdsParts   = $RdsEndpoint.Split(":")
$RdsHost    = $RdsParts[0]
$RdsPort    = if ($RdsParts.Length -gt 1) { $RdsParts[1] } else { "5432" }
$EcrRegistry = $EcrRepo.Split("/")[0]

if ([string]::IsNullOrWhiteSpace($ImageTag)) {
    $GitSha = (git -C $RepoRoot rev-parse --short HEAD).Trim()
    Assert-LastExitCode "git rev-parse"
    $ImageTag = "git-$GitSha"
}

Write-Host "    Target App URL : $AppUrl" -ForegroundColor Green
Write-Host "    ECR Repository : $EcrRepo ($ImageTag)" -ForegroundColor Green
Write-Host "    S3 Frontend    : $FrontendBucket" -ForegroundColor Green
Write-Host "    CloudFront ID  : $DistributionId" -ForegroundColor Green

# 1. Build and Push Backend Docker Image to Amazon ECR
if (-not $SkipBackendBuild) {
    Write-Host "`n==> [1/5] Authenticating to Amazon ECR and building backend image..." -ForegroundColor Cyan
    $EcrPassword = aws ecr get-login-password --region $AwsRegion
    Assert-LastExitCode "aws ecr get-login-password"
    $EcrPassword | docker login --username AWS --password-stdin $EcrRegistry
    Assert-LastExitCode "docker login"

    Push-Location $RepoRoot
    try {
        docker build --platform linux/amd64 --provenance=false `
            -f deploy/aws/Dockerfile.backend `
            -t "${EcrRepo}:${ImageTag}" `
            .
        Assert-LastExitCode "docker build"

        docker push "${EcrRepo}:${ImageTag}"
        Assert-LastExitCode "docker push tagged"
    }
    finally {
        Pop-Location
    }
}

# Discover InService EC2 instances in Auto Scaling Group
$InstanceIdsRaw = aws autoscaling describe-auto-scaling-groups `
    --region $AwsRegion `
    --auto-scaling-group-names $AsgName `
    --query "AutoScalingGroups[0].Instances[?LifecycleState=='InService'].InstanceId" `
    --output text
Assert-LastExitCode "describe-auto-scaling-groups"
$InstanceIds = @($InstanceIdsRaw -split "\s+" | Where-Object { $_ -ne "" })

if ($InstanceIds.Count -eq 0) {
    throw "No InService EC2 instances found in Auto Scaling Group '$AsgName'."
}

# 2. Run Forward-Only RDS Migration via AWS SSM on a single EC2 instance
if (-not $SkipMigration) {
    Write-Host "`n==> [2/5] Running Alembic RDS migration + runtime grants via SSM on $($InstanceIds[0])..." -ForegroundColor Cyan

    $MigrateScript = @(
        "set -euo pipefail",
        "DB_JSON=`$(aws secretsmanager get-secret-value --region '$AwsRegion' --secret-id '$DbSecretArn' --query SecretString --output text)",
        "MASTER_USER=`$(echo `"`$DB_JSON`" | jq -r '.master_username')",
        "MASTER_PASS=`$(echo `"`$DB_JSON`" | jq -r '.master_password')",
        "RUNTIME_USER=`$(echo `"`$DB_JSON`" | jq -r '.runtime_username')",
        "RUNTIME_PASS=`$(echo `"`$DB_JSON`" | jq -r '.runtime_password')",
        "DB_NAME=`$(echo `"`$DB_JSON`" | jq -r '.database_name')",
        "MASTER_PASS_ENC=`$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=`"`"))' `"`$MASTER_PASS`")",
        "MIGRATION_URL=`"postgresql+psycopg://`${MASTER_USER}:`${MASTER_PASS_ENC}@${RdsHost}:${RdsPort}/`${DB_NAME}?sslmode=verify-full&sslrootcert=/run/tls/rds-ca.pem`"",
        "aws ecr get-login-password --region '$AwsRegion' | docker login --username AWS --password-stdin '$EcrRegistry'",
        "docker pull '${EcrRepo}:${ImageTag}'",
        "umask 0077",
        "MIG_ENV=`$(mktemp /run/smartregression/migrate.XXXXXX.env)",
        "trap 'rm -f `"`$MIG_ENV`"' EXIT",
        "printf 'SMARTREGRESSION_MIGRATION_DATABASE_URL=%s\nSMARTREGRESSION_RUNTIME_DB_USER=%s\nSMARTREGRESSION_RUNTIME_DB_PASSWORD=%s\n' `"`$MIGRATION_URL`" `"`$RUNTIME_USER`" `"`$RUNTIME_PASS`" > `"`$MIG_ENV`"",
        "docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges:true --env-file `"`$MIG_ENV`" -v /opt/smartregression/tls/rds-ca.pem:/run/tls/rds-ca.pem:ro '${EcrRepo}:${ImageTag}' /app/.venv/bin/python /app/deploy/aws/migrate_rds.py"
    )

    $ParamsJson = (@{ commands = $MigrateScript } | ConvertTo-Json -Compress)
    $ParamsFile = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($ParamsFile, $ParamsJson, (New-Object System.Text.UTF8Encoding($false)))
        $CommandId = aws ssm send-command `
            --region $AwsRegion `
            --instance-ids $InstanceIds[0] `
            --document-name "AWS-RunShellScript" `
            --comment "SmartRegression AI RDS Alembic migration ($ImageTag)" `
            --parameters "file://$ParamsFile" `
            --query "Command.CommandId" `
            --output text
        Assert-LastExitCode "ssm send-command migrate"
    }
    finally {
        Remove-Item -Path $ParamsFile -Force -ErrorAction SilentlyContinue
    }

    Write-Host "    Waiting for SSM migration command $CommandId ..."
    aws ssm wait command-executed --region $AwsRegion --command-id $CommandId --instance-id $InstanceIds[0]
    Assert-LastExitCode "ssm wait migrate"

    $MigrationOut = aws ssm get-command-invocation `
        --region $AwsRegion `
        --command-id $CommandId `
        --instance-id $InstanceIds[0] `
        --query "StandardOutputContent" `
        --output text
    Write-Host "    Migration Output: $MigrationOut" -ForegroundColor Green
}

# 3. Roll out backend containers to all EC2 instances in ASG
Write-Host "`n==> [3/5] Rolling out backend image '${ImageTag}' to ASG '$AsgName'..." -ForegroundColor Cyan
if ($RollingRefresh) {
    $RefreshId = aws autoscaling start-instance-refresh `
        --region $AwsRegion `
        --auto-scaling-group-name $AsgName `
        --preferences '{"MinHealthyPercentage":50,"InstanceWarmup":120}' `
        --query "InstanceRefreshId" `
        --output text
    Assert-LastExitCode "start-instance-refresh"
    Write-Host "    Started ASG Instance Refresh: $RefreshId" -ForegroundColor Green
}
else {
    $RolloutParams = (@{ commands = @("/usr/local/bin/smartregression-start.sh $ImageTag") } | ConvertTo-Json -Compress)
    $RolloutFile = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($RolloutFile, $RolloutParams, (New-Object System.Text.UTF8Encoding($false)))
        $RolloutCmdId = aws ssm send-command `
            --region $AwsRegion `
            --instance-ids $InstanceIds `
            --document-name "AWS-RunShellScript" `
            --comment "SmartRegression AI backend rollout ($ImageTag)" `
            --parameters "file://$RolloutFile" `
            --query "Command.CommandId" `
            --output text
        Assert-LastExitCode "ssm send-command rollout"
    }
    finally {
        Remove-Item -Path $RolloutFile -Force -ErrorAction SilentlyContinue
    }

    foreach ($InstId in $InstanceIds) {
        aws ssm wait command-executed --region $AwsRegion --command-id $RolloutCmdId --instance-id $InstId
        Assert-LastExitCode "ssm wait rollout ($InstId)"
    }
    Write-Host "    Updated $($InstanceIds.Count) EC2 instance(s) cleanly." -ForegroundColor Green
}

# 4. Build and Sync Frontend SPA to Private S3 Bucket
if (-not $SkipFrontend) {
    Write-Host "`n==> [4/5] Building frontend and syncing dist/ to private S3 bucket '$FrontendBucket'..." -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "frontend")
    try {
        npm ci
        Assert-LastExitCode "npm ci"

        npm run build
        Assert-LastExitCode "npm run build"

        # Sync assets/ with --delete to prune old hashed bundles, then enforce explicit MIME types
        # so Windows Registry (.js -> text/plain) never breaks strict X-Content-Type-Options: nosniff.
        aws s3 sync dist/assets "s3://${FrontendBucket}/assets" `
            --region $AwsRegion `
            --delete `
            --cache-control "public,max-age=31536000,immutable"
        Assert-LastExitCode "s3 sync assets"

        aws s3 cp dist/assets "s3://${FrontendBucket}/assets" `
            --recursive `
            --region $AwsRegion `
            --exclude "*" --include "*.js" `
            --content-type "application/javascript; charset=utf-8" `
            --cache-control "public,max-age=31536000,immutable"
        Assert-LastExitCode "s3 cp assets js"

        aws s3 cp dist/assets "s3://${FrontendBucket}/assets" `
            --recursive `
            --region $AwsRegion `
            --exclude "*" --include "*.css" `
            --content-type "text/css; charset=utf-8" `
            --cache-control "public,max-age=31536000,immutable"
        Assert-LastExitCode "s3 cp assets css"

        # Root files (index.html, theme-init.js, favicon.svg) revalidated immediately on every release
        aws s3 sync dist "s3://${FrontendBucket}" `
            --region $AwsRegion `
            --exclude "assets/*" `
            --delete `
            --cache-control "no-cache,no-store,must-revalidate"
        Assert-LastExitCode "s3 sync root"

        aws s3 cp dist "s3://${FrontendBucket}" `
            --recursive `
            --region $AwsRegion `
            --exclude "*" --include "*.html" --exclude "assets/*" `
            --content-type "text/html; charset=utf-8" `
            --cache-control "no-cache,no-store,must-revalidate"
        Assert-LastExitCode "s3 cp root html"

        aws s3 cp dist "s3://${FrontendBucket}" `
            --recursive `
            --region $AwsRegion `
            --exclude "*" --include "*.js" --exclude "assets/*" `
            --content-type "application/javascript; charset=utf-8" `
            --cache-control "no-cache,no-store,must-revalidate"
        Assert-LastExitCode "s3 cp root js"

        aws s3 cp dist "s3://${FrontendBucket}" `
            --recursive `
            --region $AwsRegion `
            --exclude "*" --include "*.svg" --exclude "assets/*" `
            --content-type "image/svg+xml" `
            --cache-control "no-cache,no-store,must-revalidate"
        Assert-LastExitCode "s3 cp root svg"
    }
    finally {
        Pop-Location
    }

    # 5. Invalidate CloudFront Edge Cache
    Write-Host "`n==> [5/5] Creating Amazon CloudFront cache invalidation (/*)..." -ForegroundColor Cyan
    $InvalidationId = aws cloudfront create-invalidation `
        --distribution-id $DistributionId `
        --paths "/*" `
        --query "Invalidation.Id" `
        --output text
    Assert-LastExitCode "cloudfront create-invalidation"
    Write-Host "    Invalidation ID: $InvalidationId" -ForegroundColor Green
}

Write-Host "`nDeployment complete!" -ForegroundColor Green
Write-Host "Verify health: curl.exe -sS ${AppUrl}/health" -ForegroundColor Yellow
Write-Host "Open app     : ${AppUrl}" -ForegroundColor Yellow
