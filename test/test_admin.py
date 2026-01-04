# test/test_admin.py

#✅ 1) “Admin todo listeleme” davranışı doğru mu?
#/admin/todo çağrısı DB’den veri okuyabiliyor mu?
#200 dönüyor mu?
#Dönen listede test fixture ile eklenen todo var mı?
#✅ 2) “Admin todo silme” gerçekten DB’de silme yapıyor mu?
#DELETE 204 dönüyor mu?
#Sonrasında DB’de Todos(id=test_todo.id) artık yok mu?
#✅ 3) Hatalı senaryo doğru mu?
#Olmayan ID için DELETE → 404 + doğru hata mesajı

# utils.py içinden her şeyi alıyoruz:
# - client (TestClient(app))
# - override_get_db / override_get_current_user
# - TestingSessionLocal
# - fixture'lar: test_user, test_todo
# - engine vs.
from .utils import *

# Buradaki get_db ve get_current_user importu KRİTİK:
# Admin router dosyan hangi dependency fonksiyonlarını kullanıyorsa
# override edeceğin hedef de aynen buradan import ettiğin fonksiyon olmalı.
from ..routers.admin import get_db, get_current_user

from fastapi import status
from ..models import Todos  # silme işleminden sonra DB'den kontrol için


# =========================
# Dependency override: Admin endpointler test DB ve fake user ile çalışsın
# =========================
# Uygulama normalde routers/admin.py içinde:
#   db = Depends(get_db)
#   user = Depends(get_current_user)
# gibi dependency'ler bekliyor.
#
# Biz testte bunları değiştiriyoruz:
# - get_db -> override_get_db (test DB session üretir)
# - get_current_user -> override_get_current_user (JWT olmadan admin user döndürür)
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = override_get_current_user


def test_admin_read_all_authenticated(test_todo):
    """
    Bu test neyi doğruluyor?
    - /admin/todo endpoint'i 200 dönüyor mu?
    - JSON list olarak dönüyor mu?
    - Bizim fixture ile DB'ye eklediğimiz todo bu listede var mı?

    Neden test_todo parametresi var?
    - pytest bu fonksiyonu çalıştırmadan önce test_todo fixture'ını çalıştırır.
    - test_todo fixture'ı DB'ye 1 adet todo ekler.
    - Böylece /admin/todo gerçekten DB’den okuduğu için dolu veri görür.
    """
    response = client.get("/admin/todo")  # FastAPI app içine "sanki HTTP isteği" atıyoruz
    assert response.status_code == status.HTTP_200_OK

    data = response.json()                # API'nin döndürdüğü JSON
    assert isinstance(data, list)         # admin endpoint "liste" dönmeli

    # ID auto-increment olduğu için 1 beklemiyoruz.
    # Fixture ile eklenen todo'nun ID'sini biliyoruz: test_todo.id
    # Liste içinde bu id var mı?
    assert any(t["id"] == test_todo.id for t in data)


def test_admin_delete_todo(test_todo):
    """
    Bu test neyi doğruluyor?
    - /admin/todo/{id} DELETE çağrısı 204 dönüyor mu?
    - Silme işlemi gerçekten DB'den kaydı kaldırıyor mu?

    Neden f"/admin/todo/{test_todo.id}" kullanıyoruz?
    - Çünkü MariaDB'de ID'ler testten teste 1,2 diye gitmeyebilir.
    - O yüzden fixture'ın ürettiği gerçek id ile çağırmak en sağlam yöntem.
    """
    response = client.delete(f"/admin/todo/{test_todo.id}")
    assert response.status_code == status.HTTP_204_NO_CONTENT

    # Silindi mi diye DB'den doğrulama
    db = TestingSessionLocal()
    model = db.query(Todos).filter(Todos.id == test_todo.id).first()

    # Silinmişse artık None olmalı
    assert model is None
    db.close()


def test_admin_delete_todo_not_found():
    """
    Bu test neyi doğruluyor?
    - Var olmayan bir todo silmeye kalkınca endpoint 404 döndürmeli
    - Hata mesajı da beklediğimiz detail ile gelmeli

    9999 seçmemizin sebebi:
    - Büyük bir id verip "muhtemelen yoktur" varsayımı yapmak.
    - Daha sağlamı: önce DB’de max id’yi alıp +1000 gibi test etmek olurdu,
      ama eğitimde genelde böyle yapılır.
    """
    response = client.delete("/admin/todo/9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Todo not found."}
