terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-2"
}

# ── DynamoDB ─────────────────────────────────────────────────────────────
# Provisioned (not on-demand) at 1/1 capacity units, deliberately within the
# AWS Free Tier's permanent 25 RCU/25 WCU allowance so this costs $0, not
# just "usually cheap." Single table, single-item CRUD — no GSIs needed at
# this scale; the API does a full table scan and sorts in Python.
resource "aws_dynamodb_table" "board_items" {
  name         = "meridian-board-items"
  billing_mode = "PROVISIONED"
  read_capacity  = 1
  write_capacity = 1
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }
}

# ── IAM ──────────────────────────────────────────────────────────────────
resource "aws_iam_role" "lambda_exec" {
  name = "meridian-board-lambda-exec"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_basic_logs" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "lambda_dynamodb" {
  name = "meridian-board-dynamodb-access"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Scan",
      ]
      Resource = aws_dynamodb_table.board_items.arn
    }]
  })
}

# ── Lambda ───────────────────────────────────────────────────────────────
resource "aws_lambda_function" "board" {
  function_name = "meridian-board"
  filename      = "${path.module}/../lambda.zip"
  source_code_hash = filebase64sha256("${path.module}/../lambda.zip")
  handler       = "app.main.handler"
  runtime       = "python3.12"
  role          = aws_iam_role.lambda_exec.arn
  timeout       = 10
  memory_size   = 256

  environment {
    variables = {
      TABLE_NAME = aws_dynamodb_table.board_items.name
    }
  }
}

resource "aws_cloudwatch_log_group" "board" {
  name              = "/aws/lambda/${aws_lambda_function.board.function_name}"
  retention_in_days = 14
}

# ── API Gateway (HTTP API — cheaper/simpler than REST API) ────────────────
resource "aws_apigatewayv2_api" "board" {
  name          = "meridian-board"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "lambda" {
  api_id                 = aws_apigatewayv2_api.board.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.board.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "root" {
  api_id    = aws_apigatewayv2_api.board.id
  route_key = "ANY /"
  target    = "integrations/${aws_apigatewayv2_integration.lambda.id}"
}

resource "aws_apigatewayv2_route" "proxy" {
  api_id    = aws_apigatewayv2_api.board.id
  route_key = "ANY /{proxy+}"
  target    = "integrations/${aws_apigatewayv2_integration.lambda.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.board.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.board.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.board.execution_arn}/*/*"
}

output "api_url" {
  value = aws_apigatewayv2_api.board.api_endpoint
}
