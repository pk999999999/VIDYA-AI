import hashlib
import os
import uuid

import boto3
from botocore.config import Config

def configured():
    return os.environ.get('SIGNALCUT_OFFLINE') != '1' and all(os.environ.get(k) for k in ('AWS_ENDPOINT_URL_S3', 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_REGION'))

def client():
    return boto3.client('s3', endpoint_url=os.environ['AWS_ENDPOINT_URL_S3'],
                        aws_access_key_id=os.environ['AWS_ACCESS_KEY_ID'],
                        aws_secret_access_key=os.environ['AWS_SECRET_ACCESS_KEY'],
                        region_name=os.environ['AWS_REGION'],
                        config=Config(signature_version='s3v4', s3={'addressing_style': 'path'},
                                      connect_timeout=10, read_timeout=60, retries={'max_attempts': 2}))

def put(data, owner, extension, content_type):
    key = f'recordings/{hashlib.sha256(owner.encode()).hexdigest()}/{uuid.uuid4().hex}{extension}'
    bucket = os.environ.get('SIGNALCUT_STORAGE_BUCKET', 'uploads')
    client().put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
    return {'key': key, 'bucket': bucket, 'content_type': content_type, 'size': len(data)}

def remove(asset):
    client().delete_object(Bucket=asset['bucket'], Key=asset['key'])

def signed_url(asset):
    return client().generate_presigned_url('get_object', Params={'Bucket': asset['bucket'], 'Key': asset['key']}, ExpiresIn=300)
