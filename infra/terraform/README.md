# SmartRegression AI — AWS Multi-AZ Infrastructure (Terraform)

Hạ tầng AWS Multi-AZ trên region **`ap-southeast-1` (Singapore)** được định nghĩa hoàn toàn bằng Terraform (`>= 1.9.0`), ánh xạ 1-1 mọi dịch vụ và luồng mạng trong sơ đồ kiến trúc nhóm C1SE.26:

```text
End User (HTTPS)
  -> Route 53 (DNS) [bật khi có domain]
  -> AWS WAFv2 (us-east-1) + ACM (us-east-1) + Amazon CloudFront (CDN)
       ├─ /*        -> OAC (SigV4) -> Private S3 Bucket Frontend (KMS SSE)
       └─ /api/*, /health -> IGW -> ALB (X-Origin-Verify + CloudFront Prefix List)
                             -> EC2 Auto Scaling Group (AZ1a & AZ1b Private App Subnets)
                                  ├─ -> Multi-AZ Amazon RDS PostgreSQL 17 (AZ1a Primary + AZ1b Standby, sslmode=verify-full, KMS)
                                  ├─ -> 2x NAT Gateways -> IGW -> External Services (GitHub, Gmail SMTP :587, NVIDIA NIM / Gemini, Google OAuth)
                                  └─ -> AWS Secrets Manager + Amazon CloudWatch + Amazon SNS + AWS KMS
```

## Cấu trúc thư mục

- `bootstrap/` — Tạo S3 remote state bucket (KMS + Versioning + Public Access Block) dùng **S3 Native State Locking (`use_lockfile = true`, không cần DynamoDB)** cho Terraform `>= 1.10.0`.
- `modules/network/` — VPC `10.20.0.0/16`, IGW, 6 subnets across `ap-southeast-1a/1b`, 2× NAT Gateways (có toggle `single_nat_gateway`), Route Tables, và 3 Security Groups (`alb`, `ec2`, `rds`).
- `modules/security/` — Customer Managed KMS Key (tự động xoay vòng), AWS Secrets Manager (`database`, `application`, `origin-verify`), IAM Role tối thiểu quyền cho EC2 (SSM + Secrets Manager + KMS + ECR + CloudWatch), CloudWatch Log Groups, Amazon SNS Topic.
- `modules/database/` — Multi-AZ Amazon RDS PostgreSQL 17.4 (`rds.force_ssl = 1`, KMS encryption, automated backups, RDS failover SNS event subscription, có toggle `enable_multi_az_rds`).
- `modules/compute/` — Amazon ECR (KMS + immutable tags), Application Load Balancer (ép buộc header `X-Origin-Verify`, ACM `ap-southeast-1` khi bật custom domain), EC2 Launch Template (IMDSv2, KMS EBS, Docker hardened `--read-only --cap-drop ALL`), Auto Scaling Group (`min=2, desired=2, max=4`), 6 CloudWatch Alarms + Operations Dashboard.
- `modules/edge/` — AWS WAFv2 (`us-east-1`), ACM (`us-east-1`), Amazon CloudFront (SPA CloudFront Function chỉ áp cho S3 để không ảnh hưởng `/api/*` JSON 403/404, Security Headers Policy khớp `deploy/local/Caddyfile`), OAC + Private S3 Frontend Bucket, Route 53 `A`/`AAAA` ALIAS records.
- `environments/prod/` — Root module kết nối toàn bộ 5 module trên.
- `../../deploy/aws/` — `Dockerfile.backend`, `migrate_rds.py` (chạy Alembic + `apply_web_runtime_grants` cho role `smartregression_web_runtime`), và `deploy_release.ps1`.

---

## Yêu cầu trước khi triển khai

1. **AWS CLI v2** đã cấu hình credentials (`aws configure` hoặc AWS SSO) và kiểm tra:
   ```powershell
   aws sts get-caller-identity
   ```
2. **Terraform >= 1.10.0** (`terraform version`).
3. **Docker Desktop** (để build & push image `linux/amd64` lên Amazon ECR) và **Node.js 22** (để build `frontend/dist`).

---

## Hướng dẫn triển khai từng bước

### Bước 1: Tạo Remote State Backend (chạy 1 lần duy nhất)

```powershell
cd D:\smart-regression-ai\infra\terraform\bootstrap
terraform init
terraform apply
```

Ghi lại giá trị output `state_bucket_name`. (Dùng S3 Native Locking `use_lockfile = true`, hoàn toàn không tạo bảng DynamoDB).

### Bước 2: Cấu hình `terraform.tfvars` cho môi trường `prod`

```powershell
cd D:\smart-regression-ai\infra\terraform\environments\prod
Copy-Item terraform.tfvars.example terraform.tfvars
```

Mở `terraform.tfvars` (file này đã được `.gitignore` bỏ qua):
- **Chưa mua domain (chế độ tiết kiệm chi phí để test ngay)**: Giữ **Mode A** (`enable_custom_domain = false`, `single_nat_gateway = true`, `enable_multi_az_rds = false`), điền `alert_email` của bạn.
- **Đã có domain & Route 53 Hosted Zone (100% kiến trúc Production Multi-AZ)**: Dùng **Mode B** (`enable_custom_domain = true`, điền `domain_name`, `route53_zone_id`, đặt `single_nat_gateway = false`, `enable_multi_az_rds = true`).

Mở comment khối `backend "s3"` trong `backend.tf`, sau đó khởi tạo và dựng hạ tầng:

```powershell
terraform init -migrate-state `
  -backend-config="bucket=<state_bucket_name>" `
  -backend-config="key=prod/terraform.tfstate" `
  -backend-config="region=ap-southeast-1" `
  -backend-config="encrypt=true" `
  -backend-config="use_lockfile=true"

terraform plan
terraform apply
```

> **Lưu ý khi dùng Mode A (`enable_custom_domain = false`)**:
> Sau lần `terraform apply` đầu tiên, lấy giá trị `cloudfront_domain_name` (ví dụ `d111111abcdef8.cloudfront.net`), cập nhật vào `terraform.tfvars`:
> ```hcl
> frontend_origin_override = "https://d111111abcdef8.cloudfront.net"
> ```
> rồi chạy lại `terraform apply` để `SMARTREGRESSION_FRONTEND_ORIGIN` trên EC2 khớp chính xác origin HTTPS (yêu cầu bắt buộc của `__Host-*` cookies và OAuth).

### Bước 3: Nạp API Keys / OAuth / SMTP vào AWS Secrets Manager

Mở **AWS Console → Secrets Manager (`ap-southeast-1`) → `smartregression-prod/application`** (hoặc dùng `aws secretsmanager put-secret-value`), điền các key thật (giữ nguyên `SMARTREGRESSION_CSRF_SECRET` đã được tự động sinh 48 ký tự):

- `NVIDIA_API_KEY` (hoặc `GEMINI_API_KEY` nếu đổi `SMARTREGRESSION_AI_PROVIDER = "gemini"`)
- `SMARTREGRESSION_GITHUB_OAUTH_CLIENT_ID`, `SMARTREGRESSION_GITHUB_OAUTH_CLIENT_SECRET`, `SMARTREGRESSION_GITHUB_WEBHOOK_SECRET`
- `SMARTREGRESSION_GOOGLE_OAUTH_CLIENT_ID`, `SMARTREGRESSION_GOOGLE_OAUTH_CLIENT_SECRET`
- `SMARTREGRESSION_SMTP_USERNAME`, `SMARTREGRESSION_SMTP_PASSWORD` (Gmail App Password 16 ký tự)

Đồng thời mở email `alert_email` và bấm **Confirm subscription** từ Amazon SNS để nhận cảnh báo CloudWatch & RDS failover.

> **Cập nhật Callback URL trên GitHub & Google OAuth App**:
> - GitHub OAuth Callback: `<app_url>/api/v1/auth/github/oauth/callback`
> - Google OAuth Callback: `<app_url>/api/v1/auth/google/oauth/callback`

### Bước 4: Build, Migrate RDS và Deploy ứng dụng

Từ thư mục gốc repo `D:\smart-regression-ai`:

```powershell
.\deploy\aws\deploy_release.ps1
```

Script tự động thực hiện đủ 5 bước:
1. Build & push backend image (`deploy/aws/Dockerfile.backend`) lên Amazon ECR.
2. Chạy `deploy/aws/migrate_rds.py` qua AWS SSM trên EC2 private subnet (tạo role `smartregression_web_runtime`, chạy `alembic upgrade head`, cấp quyền tối thiểu `apply_web_runtime_grants`).
3. Khởi động container FastAPI + `repository_sync` trên các EC2 trong ASG.
4. Build `frontend/dist` và sync vào S3 Frontend Bucket (OAC private).
5. Invalidate cache CloudFront (`/*`).

### Bước 5: Chuyển sang Custom Domain sau khi mua tên miền

1. Tạo **Route 53 Hosted Zone** cho domain của nhóm và trỏ Nameserver từ nhà cung cấp tên miền về Route 53.
2. Trong `terraform.tfvars`, chuyển sang **Mode B**:
   ```hcl
   enable_custom_domain     = true
   domain_name              = "app.yourdomain.com"
   route53_zone_id          = "ZXXXXXXXXXXXXX"
   frontend_origin_override = ""
   single_nat_gateway       = false
   enable_multi_az_rds      = true
   ```
3. Chạy `terraform apply` (Terraform tự cấp 2 chứng chỉ ACM ở `us-east-1` & `ap-southeast-1`, xác thực DNS, tạo bản ghi `A`/`AAAA` trên Route 53, chuyển CloudFront -> ALB sang `https-only` port 443).
4. Chạy `.\deploy\aws\deploy_release.ps1 -SkipBackendBuild -SkipMigration -SkipFrontend -RollingRefresh` để EC2 nhận `SMARTREGRESSION_FRONTEND_ORIGIN=https://app.yourdomain.com` mới.

### Bước 6: Hủy hạ tầng sau khi bảo vệ / test xong (tránh phát sinh phí AWS)

```powershell
cd D:\smart-regression-ai\infra\terraform\environments\prod
terraform destroy
```
