# test/test_auth.py


#1) authenticate_user
#DB’den user bulma + şifre doğrulama çalışıyor mu?
#Doğru şifre → user objesi
#Yanlış kullanıcı / yanlış şifre → False
#Bu test DB’ye bağımlı olduğu için “tam unit değil”, “DB’li unit / integration arası” diyebiliriz.
#2) create_access_token
#Token oluşturma fonksiyonunun payload formatı doğru mu?
#Saf unit’e en yakın test bu.
#3) get_current_user
#Token decode edip beklenen dict formatını dönüyor mu?
#Eksik token payload’ında 401 fırlatıyor mu?
#Async olduğu için pytest.mark.asyncio var.


# utils.py'den gelenler:
# - TestingSessionLocal (test DB session üretir)
# - override_get_db / client / fixture'lar (test_user vs)
from .utils import *

# Auth router içindeki fonksiyonları / sabitleri import ediyoruz.
# Burada "endpoint" değil, doğrudan Python fonksiyonlarını test ediyoruz.
from ..routers.auth import (
    get_db,
    authenticate_user,
    create_access_token,
    SECRET_KEY,
    ALGORITHM,
    get_current_user
)

from jose import jwt
from datetime import timedelta
import pytest
from fastapi import HTTPException


# =========================
# Dependency override
# =========================
# auth router içinde endpointler get_db dependency'sini kullanıyorsa,
# test sırasında test DB session'ı vermesi için override ediyoruz.
# (Bu dosyada endpoint çağırmıyoruz ama alışkanlık olarak koymak mantıklı.)
app.dependency_overrides[get_db] = override_get_db


def test_authenticate_user(test_user):
    """
    Bu test neyi doğruluyor?

    authenticate_user(username, password, db) fonksiyonunun:
      1) doğru kullanıcı adı + doğru şifre ile user döndürdüğünü,
      2) olmayan kullanıcı adı ile False döndürdüğünü,
      3) yanlış şifre ile False döndürdüğünü

    Neden test_user fixture'ı var?
    - authenticate_user DB'den kullanıcıyı bulup şifre doğrulaması yapar.
    - Dolayısıyla DB'de gerçekten bir user olmalı.
    - test_user fixture'ı test DB'ye bu user'ı ekliyor.
    """
    db = TestingSessionLocal()

    # 1) Doğru bilgiler => kullanıcı döner
    authenticated_user = authenticate_user(test_user.username, "testpassword", db)
    assert authenticated_user is not None
    assert authenticated_user.username == test_user.username

    # 2) Kullanıcı yok => False
    non_existent_user = authenticate_user("WrongUserName", "testpassword", db)
    assert non_existent_user is False

    # 3) Şifre yanlış => False
    wrong_password_user = authenticate_user(test_user.username, "wrongpassword", db)
    assert wrong_password_user is False

    db.close()


def test_create_access_token():
    """
    Bu test neyi doğruluyor?

    create_access_token fonksiyonunun ürettiği JWT'nin içine
    doğru payload alanlarını yazdığını doğrular.

    Burada verify_signature=False ne demek?
    - Token'ı gerçekten SECRET_KEY ile doğrulamıyoruz,
      sadece "payload içinde doğru alanlar var mı?" diye bakıyoruz.
    - Yani token'ın güvenliği değil, token içeriğinin formatı test ediliyor.
    """
    username = "testuser"
    user_id = 1
    role = "user"
    expires_delta = timedelta(days=1)

    token = create_access_token(username, user_id, role, expires_delta)

    decoded_token = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        options={"verify_signature": False},  # sadece içeriğe bak
    )

    assert decoded_token["sub"] == username
    assert decoded_token["id"] == user_id
    assert decoded_token["role"] == role


@pytest.mark.asyncio
async def test_get_current_user_valid_token():
    """
    Bu test neyi doğruluyor?

    get_current_user(token=...) fonksiyonunun:
      - token decode edince sub/id/role alanlarını okuyabildiğini
      - doğru bir user dict döndürdüğünü doğrular.

    Not:
    - get_current_user normalde Depends(oauth2_bearer) ile header'dan token alır.
    - Ama biz burada direkt token parametresi veriyoruz.
    - Yani bu da "fonksiyon testi" (unit'e yakın).
    """
    encode = {"sub": "testuser", "id": 1, "role": "admin"}
    token = jwt.encode(encode, SECRET_KEY, algorithm=ALGORITHM)

    user = await get_current_user(token=token)

    # DİKKAT:
    # Senin auth.get_current_user fonksiyonun ne döndürüyorsa test onu beklemeli.
    # Sende 'user_role' kullanılıyor gibi.
    assert user == {"username": "testuser", "id": 1, "user_role": "admin"}


@pytest.mark.asyncio
async def test_get_current_user_missing_payload():
    """
    Bu test neyi doğruluyor?

    Token içinde zorunlu alanlar eksikse (ör. sub ve id yoksa),
    get_current_user HTTPException(401) fırlatmalı.

    Burada encode = {'role': 'user'} diyerek eksik payload üretiyoruz.
    Sonra pytest.raises ile exception yakalayıp içeriğini kontrol ediyoruz.
    """
    encode = {"role": "user"}  # sub ve id eksik
    token = jwt.encode(encode, SECRET_KEY, algorithm=ALGORITHM)

    with pytest.raises(HTTPException) as excinfo:
        await get_current_user(token=token)

    assert excinfo.value.status_code == 401
    assert excinfo.value.detail == "Could not validate user."
