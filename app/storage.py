"""Optional S3-compatible archive for authorized original audio and cover files."""
from app.config import settings
class StorageNotConfigured(RuntimeError): pass
def configured(): return bool(settings.s3_endpoint and settings.s3_bucket and settings.s3_access_key and settings.s3_secret_key)
def upload_bytes(data:bytes,key:str,content_type:str)->str|None:
    if not configured(): return None
    import boto3
    client=boto3.client("s3",endpoint_url=settings.s3_endpoint,aws_access_key_id=settings.s3_access_key,aws_secret_access_key=settings.s3_secret_key,region_name=settings.s3_region)
    client.put_object(Bucket=settings.s3_bucket,Key=key,Body=data,ContentType=content_type)
    return f"s3://{settings.s3_bucket}/{key}"
