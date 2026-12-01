import boto3
from moto import mock_aws

from lambdas.common import ssm_helpers


@mock_aws
def test_spotify_credentials_come_from_xomify(monkeypatch):
    ssm = boto3.client("ssm", region_name="us-east-1")
    ssm.put_parameter(Name="/xomify/spotify/CLIENT_ID", Value="xomify-id", Type="SecureString")
    ssm.put_parameter(Name="/xomify/spotify/CLIENT_SECRET", Value="xomify-secret", Type="SecureString")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setattr(ssm_helpers, "_ssm_cache", {})

    assert ssm_helpers.SPOTIFY_CLIENT_ID == "xomify-id"
    assert ssm_helpers.SPOTIFY_CLIENT_SECRET == "xomify-secret"
