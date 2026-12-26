resource "aws_scheduler_schedule" "every_five_minutes" {
  name                = "greenwindow-collector"
  schedule_expression = "cron(0/5 * * * ? *)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.collector.arn
    role_arn = aws_iam_role.timer.arn
    input    = "{\"time\": \"<aws.scheduler.scheduled-time>\"}"

    retry_policy {
      maximum_retry_attempts       = 0
      maximum_event_age_in_seconds = 60
    }
  }
}


resource "aws_scheduler_schedule" "every_hour" {
  name                         = "greenwindow-updater"
  schedule_expression          = "cron(5 * * * ? *)"
  schedule_expression_timezone = "Asia/Kolkata"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.updater.arn
    role_arn = aws_iam_role.timer.arn
    input    = "{\"time\": \"<aws.scheduler.scheduled-time>\"}"

    retry_policy {
      maximum_retry_attempts       = 2
      maximum_event_age_in_seconds = 60
    }
  }
}
