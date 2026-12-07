import boto3
from app.core.config import settings


def get_boto3_client(service_name: str):
    """Single boto3 factory: uses AWS_ENDPOINT_URL locally, or EKS Pod Identity when unset."""
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
        kwargs["aws_access_key_id"] = "test"
        kwargs["aws_secret_access_key"] = "test"
    return boto3.client(service_name, **kwargs)
