import json
from app.core.aws import get_boto3_client
from app.core.config import settings

BUCKET = settings.s3_bucket_name
QUEUE = settings.sqs_queue_name
DLQ = "rag-ingestion-dlq"

s3 = get_boto3_client("s3")
sqs = get_boto3_client("sqs")
sm = get_boto3_client("secretsmanager")

print(f">>> Creating S3 bucket: {BUCKET}")
try:
    s3.create_bucket(Bucket=BUCKET)
except Exception as e:
    print(f"Bucket note: {e}")

print(f">>> Creating SQS DLQ: {DLQ}")
dlq_url = sqs.create_queue(QueueName=DLQ)["QueueUrl"]
dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]

print(f">>> Creating SQS Queue: {QUEUE} (maxReceiveCount=3 -> DLQ)")
redrive = json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"})
q_url = sqs.create_queue(QueueName=QUEUE, Attributes={"RedrivePolicy": redrive})["QueueUrl"]
q_arn = sqs.get_queue_attributes(QueueUrl=q_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]

print(">>> Configuring S3 ObjectCreated -> SQS notification...")
s3.put_bucket_notification_configuration(
    Bucket=BUCKET,
    NotificationConfiguration={"QueueConfigurations": [{"QueueArn": q_arn, "Events": ["s3:ObjectCreated:*"]}]},
)

print(">>> Creating Secrets Manager entry...")
try:
    sm.create_secret(
        Name="rag-platform/app-secrets",
        SecretString=json.dumps({"LITELLM_API_KEY": settings.litellm_api_key, "DATABASE_URL": settings.database_url}),
    )
except Exception as e:
    print(f"Secret note: {e}")

print(">>> LocalStack initialization complete.")
