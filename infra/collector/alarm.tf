resource "aws_sns_topic" "alerts" {
  name = "greenwindow-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_metric_alarm" "no_readings" {
  alarm_name          = "greenwindow-no-readings"
  alarm_description   = "No grid reading was saved for 30 minutes."
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  evaluation_periods  = 6
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]

  metric_query {
    id          = "saved"
    expression  = "FILL(runs, 0) - FILL(failures, 0)"
    label       = "Readings saved"
    return_data = true
  }

  metric_query {
    id = "runs"

    metric {
      namespace   = "AWS/Lambda"
      metric_name = "Invocations"
      period      = 300
      stat        = "Sum"
      dimensions = {
        FunctionName = aws_lambda_function.collector.function_name
      }
    }
  }

  metric_query {
    id = "failures"

    metric {
      namespace   = "AWS/Lambda"
      metric_name = "Errors"
      period      = 300
      stat        = "Sum"
      dimensions = {
        FunctionName = aws_lambda_function.collector.function_name
      }
    }
  }
}
