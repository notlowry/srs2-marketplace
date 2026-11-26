import os
import pytest
from cryptography.exceptions import InvalidTag
from shared.core import encrypt,decrypt,money,sign,verify,Error

def test_aes_random_nonce_authenticated_roundtrip():
    a,b=encrypt('synthetic secret'),encrypt('synthetic secret')
    assert a!=b and decrypt(a)==decrypt(b)=='synthetic secret'
    import base64
    raw=bytearray(base64.urlsafe_b64decode(a[3:]));raw[-1]^=1
    with pytest.raises(InvalidTag): decrypt('v1:'+base64.urlsafe_b64encode(raw).decode())

def test_decimal_rounding():
    assert money('12.345')=='12.35'
    assert money('0.10')=='0.10'

def test_signature_binds_timestamp_and_raw_bytes():
    import time
    ts=str(int(time.time()));body=b'{"status":"ok"}'
    signature=sign('secret',ts,body)
    verify('secret',ts,body,signature)
    with pytest.raises(Error): verify('secret',ts,body+b' ',signature)
    with pytest.raises(Error): verify('secret','0',body,signature)
