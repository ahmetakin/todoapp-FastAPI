# test/test_users.py

#Bu dosya “gerçekte neyi test ediyor?”
#Bu dosya integration test gibi çalışıyor çünkü:
#client.get/put ile gerçek endpoint’i çağırıyorsun (FastAPI app içinde)
#Endpoint:
#Depends(get_current_user) çalışıyor (override ile fake user)
#Depends(get_db) çalışıyor (override ile test DB)
#DB’ye gidip user’ı buluyor, update yapıyor, commit ediyor
#Yani “sadece fonksiyon testi” değil; router + dependency + DB birlikte test ediliyor.
#En sık hata sebebi (senin projede de olmuştu)
#override_get_current_user id=2 döndürüyor
#Ama test_user fixture DB’ye id=2 user eklemiyorsa veya hashed_password uyuşmuyorsa
#/user 404/None dönebilir
#/user/password 401 dönebilir
#Senin utils.py şu anda bunu doğru kurmuş: id=2 + bcrypt hash (varsa).


# utils.py'den gelen her şey:
# - client: TestClient(app)
# - override_get_db / override_get_current_user
# - fixture'lar: test_user, test_todo
# - TestingSessionLocal vs.
from .utils import *

# ÖNEMLİ:
# Buradaki get_db ve get_current_user importu,
# users router dosyanın (routers/users.py) içinde Depends ile kullanılan fonksiyonlar olmalı.
# Yoksa override doğru hedefe uygulanmaz.
from ..routers.users import get_db, get_current_user

from fastapi import status


# =========================
# Dependency override
# =========================
# users router endpointleri DB ve auth dependency ister:
# - get_db   -> test DB session verecek şekilde override
# - get_current_user -> JWT olmadan fake user döndürecek şekilde override
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = override_get_current_user


def test_return_user(test_user):
    """
    Bu test neyi doğruluyor?

    /user endpoint'i:
      1) 200 döndürüyor mu?
      2) Dönülen kullanıcı bilgileri beklediğimiz alanlarla uyumlu mu?

    Neden test_user fixture'ı burada var?
    - override_get_current_user sadece "ben giriş yaptım" gibi bir dict döndürür.
      Ama /user endpoint'i genelde DB'ye gidip user_id ile user kaydını okur.
    - FK/gerçek data için users tablosunda gerçekten bir kayıt olmalı.
    - test_user fixture'ı DB'ye id=2 user ekliyor.
    - override_get_current_user da id=2 döndürdüğü için endpoint doğru user'ı DB'den bulur.
    """
    response = client.get("/user")
    assert response.status_code == status.HTTP_200_OK

    # Endpoint JSON body olarak user döndürüyorsa burada alanları kontrol ediyoruz.
    assert response.json()["username"] == "ahmet"
    assert response.json()["email"] == "ahmet@test.com"
    assert response.json()["first_name"] == "ahmet"
    assert response.json()["last_name"] == "akin"
    assert response.json()["role"] == "admin"
    assert response.json()["phone_number"] == "1111111111"


def test_change_password_success(test_user):
    """
    Bu test neyi doğruluyor?

    /user/password endpoint'i:
      - doğru mevcut şifre ("testpassword") gönderilince
        şifreyi güncelleyip 204 dönmeli.

    Burada kritik nokta:
    - test_user fixture'ında hashed_password gerçekten bcrypt ile hashlenmiş olmalı.
      (bcrypt_context yoksa fakehash yazarsan bu test 401 dönebilir.)
    """
    response = client.put(
        "/user/password",
        json={"password": "testpassword", "new_password": "newpassword"},
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT


def test_change_password_invalid_current_password(test_user):
    """
    Bu test neyi doğruluyor?

    /user/password endpoint'i:
      - yanlış mevcut şifre verilince 401 dönmeli
      - body'de beklenen hata mesajı gelmeli

    Not:
    - Buradaki detail metni, users router içinde raise HTTPException(detail=...) ile
      yazdığın string'e birebir uymalı.
    """
    response = client.put(
        "/user/password",
        json={"password": "wrong_password", "new_password": "newpassword"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.json() == {"detail": "Error on password change"}


def test_change_phone_number_success(test_user):
    """
    Bu test neyi doğruluyor?

    /user/phonenumber/{phone} endpoint'i:
      - telefonu değiştirebilmeli ve 204 dönmeli

    Burada phone_number path parametresi:
      - endpoint'in route tanımıyla birebir uyuşmalı (users router'da nasıl yazdıysan)
      - ör: @router.put("/user/phonenumber/{phone_number}")
    """
    response = client.put("/user/phonenumber/2222222222")
    assert response.status_code == status.HTTP_204_NO_CONTENT
