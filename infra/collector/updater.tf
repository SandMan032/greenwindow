resource "aws_iam_role" "updater" {
  name = "greenwindow-updater"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "updater_logs" {
  role       = aws_iam_role.updater.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "update_table" {
  name = "update-table"
  role = aws_iam_role.updater.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = "s3:GetObject"
        Resource = [
          "${aws_s3_bucket.data.arn}/raw/merit/*",
          "${aws_s3_bucket.data.arn}/clean/*",
        ]
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${aws_s3_bucket.data.arn}/clean/*"
      },
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.data.arn
      },
    ]
  })
}

resource "aws_cloudwatch_log_group" "updater" {
  name              = "/aws/lambda/greenwindow-updater"
  retention_in_days = 14
}

resource "aws_lambda_function" "updater" {
  function_name    = "greenwindow-updater"
  role             = aws_iam_role.updater.arn
  runtime          = "python3.14"
  architectures    = ["arm64"]
  handler          = "greenwindow.updater.handler"
  filename         = data.archive_file.code.output_path
  source_code_hash = data.archive_file.code.output_base64sha256
  timeout          = 60
  memory_size      = 256

  environment {
    variables = {
      BUCKET = aws_s3_bucket.data.bucket
    }
  }

  depends_on = [aws_cloudwatch_log_group.updater]
}
