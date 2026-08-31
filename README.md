# Meridian Board

A standalone work tracker for Meridian only — new / needs refinement / in
progress / completed, with a `blocker` flag on any card. This is a
Meridian-specific copy of the same board feature built into BLECHE
(Austin's personal command center); kept separate on purpose so Meridian's
tracker doesn't share a database with Austin's personal life-tracking data,
and so it's easy to hand off if Meridian ever gets a second person on it.

Per standing rule: no more one-off .docx plans for Meridian — actionable
work becomes a card here instead (`POST /board/items`).

**Live**: `https://ek3y5hrex4.execute-api.us-east-2.amazonaws.com/board`

## Stack
Python 3.12, FastAPI + Mangum, DynamoDB. No LLM key, deterministic CRUD
only. Runs as a single Lambda function behind an API Gateway HTTP API —
no server to patch, no separate database service to pay for. DynamoDB's
25 RCU/25 WCU free-tier allowance is permanent (not a 12-month trial),
so this is $0/month indefinitely at this app's scale, not just "usually
cheap."

## Infra (Terraform)
Everything is defined in `terraform/main.tf`: the DynamoDB table, the
Lambda function + its IAM role/policy, the API Gateway HTTP API + routes,
and the CloudWatch log group. State is local (`terraform/*.tfstate`,
gitignored — don't commit it, it's machine-specific and may contain
sensitive values).

To redeploy after a code change:
```bash
cd infra/board
rm -rf build lambda.zip
mkdir build
pip install -r requirements.txt --target build \
  --platform manylinux2014_x86_64 --implementation cp \
  --python-version 3.12 --only-binary=:all: --upgrade -q
cp -r app build/app
cd build && powershell -Command "Compress-Archive -Path * -DestinationPath ..\lambda.zip -Force" && cd ..
cd terraform
terraform apply
```
The `--platform manylinux2014_x86_64` flags matter — installing without
them on a non-Linux dev machine pulls Windows/macOS wheels for compiled
deps like `pydantic-core`, which will fail at runtime on Lambda.

To tear everything down: `cd terraform && terraform destroy`.

## Local dev
```bash
pip install -r requirements.txt
TABLE_NAME=meridian-board-items uvicorn app.main:app --reload
```
Needs AWS credentials in the environment (same as any boto3 app) pointed
at an account with the `meridian-board-items` table. Then open
`http://localhost:8000/board`.
