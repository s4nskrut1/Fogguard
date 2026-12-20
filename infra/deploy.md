# FogGuard AWS Deployment Guide

> **Note:** Deploying cloud resources requires an AWS account, configured IAM credentials, and the AWS SAM CLI. Nothing in this repository claims the stack is deployed unless you execute these steps.

## Prerequisites

1. AWS CLI (`aws configure`)
2. AWS SAM CLI (`sam --version`)
3. Python 3.12+ (for SAM build container or matching local runtime)
4. Node.js 20+ (for frontend static build)

## 1. Deploy Serverless Backend (SAM)

```bash
cd infra
sam build --template-file template.yaml --use-container
sam deploy --guided \
  --stack-name fogguard-prod \
  --region ap-south-1 \
  --parameter-overrides \
    StageName=prod \
    AuthSecretKey="REPLACE_WITH_LONG_RANDOM_STRING" \
    AlertNotificationEmail="you@example.com"
```

Confirm the SNS email subscription link sent to your inbox.

## 2. Verify Deployed API

```bash
API_URL="<ApiEndpoint from SAM Outputs>"
curl "${API_URL}/api/health"
```

The response should report `"cloud_mode": { "storage": "aws_dynamodb", "archive": "aws_s3", "notifier": "aws_sns", "metrics": "aws_cloudwatch" }`.

## 3. Trigger First Ingestion

EventBridge runs `fogguard-ingest-prod` every 15 minutes automatically. To test immediately:

```bash
aws lambda invoke --function-name fogguard-ingest-prod --region ap-south-1 response.json
cat response.json
```

## 4. Deploy Frontend (Optional S3 + CloudFront or Static Host)

```bash
cd frontend
VITE_API_BASE_URL="${API_URL}" npm run build
```

Upload `frontend/dist/` to your static hosting bucket/CloudFront distribution or Vercel/Netlify.

## 5. Teardown

```bash
sam delete --stack-name fogguard-prod --region ap-south-1
```
