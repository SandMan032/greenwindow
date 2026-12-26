data "archive_file" "code" {
  type        = "zip"
  output_path = "${path.module}/build/collector.zip"

  source {
    content  = file("${path.module}/../../src/greenwindow/__init__.py")
    filename = "greenwindow/__init__.py"
  }

  source {
    content  = file("${path.module}/../../src/greenwindow/collector.py")
    filename = "greenwindow/collector.py"
  }
}

resource "aws_cloudwatch_log_group" "collector" {
  name              = "/aws/lambda/greenwindow-collector"
  retention_in_days = 14
}

resource "aws_lambda_function" "collector" {
  function_name    = "greenwindow-collector"
  role             = aws_iam_role.collector.arn
  runtime          = "python3.14"
  architectures    = ["arm64"]
  handler          = "greenwindow.collector.handler"
  filename         = data.archive_file.code.output_path
  source_code_hash = data.archive_file.code.output_base64sha256
  timeout          = 45
  memory_size      = 256

  environment {
    variables = {
      BUCKET = aws_s3_bucket.data.bucket
    }
  }

  depends_on = [aws_cloudwatch_log_group.collector]
}

resource "aws_lambda_function_event_invoke_config" "collector" {
  function_name                = aws_lambda_function.collector.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 60
}
