# test/utils.py

#Testler başlamadan test DB’yi hazırlar
#Endpointler DB isterse test DB session verir
#Endpointler “current user” isterse sahte user dict’i verir
#Test boyunca ihtiyaç duyulan user ve todo kayıtlarını oluşturur
#Test bitince DB’yi temizleyerek testlerin birbirine bulaşmasını önler

# =========================
# 1) SQLAlchemy + Test altyapısı importları
# =========================
from sqlalchemy import create_engine, text          # engine oluşturma ve teardown'da raw SQL (DELETE) için
from sqlalchemy.pool import StaticPool              # (SQLite testlerinde kullanılır; MariaDB'de gerekmiyor)
from sqlalchemy.orm import sessionmaker             # DB session üretmek için
import pytest                                       # pytest fixture mekanizması

from fastapi.testclient import TestClient           # FastAPI uygulamasını HTTP gibi test etmeye yarar

# Proje importları
from ..database import Base                         # SQLAlchemy modellerinin bağlı olduğu Base (metadata içerir)
from ..main import app                              # FastAPI app objesi (TestClient bunun üzerinden istek atacak)
from ..models import Todos, Users                   # Testte tabloya kayıt basmak/okumak için model sınıfları


# =========================
# 2) (Opsiyonel) bcrypt_context importu
# =========================
# Users tablosunda hashed_password alanını gerçekçi doldurmak için auth tarafındaki bcrypt_context'i kullanıyoruz.
# Eğer projende yoksa import fail olacak; o durumda bcrypt_context=None ile devam ederiz.
try:
    from ..routers.auth import bcrypt_context
except Exception:
    bcrypt_context = None  # projende bcrypt_context yoksa "fakehash" gibi bir değerle geçeriz


# =========================
# 3) Test DB bağlantısı (MariaDB)
# =========================
# Bu DB kesinlikle "prod" olmamalı; test için ayrı DB.
SQLALCHEMY_DATABASE_URL = "mariadb+pymysql://root:123456@127.0.0.1:3306/fastapi_todo_testdb"

# Engine: SQLAlchemy'nin DB ile konuştuğu ana nesne
engine = create_engine(SQLALCHEMY_DATABASE_URL)

# sessionmaker: DB session üreten fabrika
# autocommit=False -> commit'i elle yaparsın
# autoflush=False  -> otomatik flush kapalı (genelde testte daha kontrollü)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base.metadata: tüm tabloların şeması
# create_all: tablo yoksa oluşturur
# Not: Alembic ile yönetiyorsan testte create_all yerine migration çalıştırmayı da seçebilirsin,
# ama kurstaki yaklaşım hızlı olduğu için create_all kullanıyoruz.
Base.metadata.create_all(bind=engine)


# =========================
# 4) Dependency Overrides (FastAPI'nin Depends'lerini testte değiştirme)
# =========================
def override_get_db():
    """
    Uygulamadaki "get_db" dependency'si yerine kullanılacak fonksiyon.

    Amaç:
      - Gerçek DB yerine test DB session'ı vermek
      - Her request'te yeni bir session açıp request bitince kapatmak

    FastAPI tarafında genelde şöyle kullanılır:
      db: Session = Depends(get_db)

    Testte ise get_db yerine override_get_db veriyoruz.
    """
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_get_current_user():
    """
    Token/JWT olmadan "sanki giriş yapmış kullanıcı var" gibi davranır.

    ÖNEMLİ:
      - Bu fonksiyon DB'ye user kaydı eklemez.
      - Sadece endpoint içinde kullanılan "user" dict'ini sahte olarak döndürür.
      - FK (todos.owner_id -> users.id) için DB'de gerçekten users.id=2 olması gerekir.
        Bu yüzden aşağıda test_user fixture'ı DB'ye user ekliyor.

    Neden hem 'role' hem 'user_role'?
      - Projende bazı yerlerde user.get('role') kullanılır,
        bazı yerlerde user.get('user_role') gibi farklı isimler olabilir.
      - İkisini de koyup uyumluluğu artırıyoruz.
    """
    return {"username": "ahmet", "id": 2, "role": "admin", "user_role": "admin"}


# =========================
# 5) TestClient
# =========================
# TestClient, FastAPI app'i gerçek HTTP varmış gibi test eder:
# client.get("/todo/1"), client.post("/todo", json=...) vs.
# Buradaki istekler internet'e gitmez, direkt app içinde çalışır.
client = TestClient(app)


# =========================
# 6) Fixtures (Test verisi hazırlama / temizleme)
# =========================
@pytest.fixture
def test_user():
    """
    Bu fixture test DB'ye users tablosuna bir user ekler.

    Neden gerekli?
      - todos tablosunda owner_id bir foreign key ise,
        owner_id=2 yazacaksak users tablosunda id=2 olmalı.
      - Aksi halde "Cannot add or update a child row: foreign key constraint fails" hatası alırsın.

    Detach (expunge) neden var?
      - Fixture bittikten sonra session kapanıyor.
      - Test içinde test_user.username gibi attribute okununca SQLAlchemy bazen
        "session yok" diyerek DetachedInstanceError fırlatabiliyor.
      - refresh + expunge ile objenin alanlarını yükleyip session'dan koparıyoruz.
    """
    db = TestingSessionLocal()

    # Şifreyi gerçek gibi hashlemek istiyorsak bcrypt_context kullanırız.
    # Yoksa fakehash yazarız (bazı endpointler şifreyi doğruluyorsa bu önemli olabilir).
    hashed = bcrypt_context.hash("testpassword") if bcrypt_context else "fakehash"

    # Users modelinde zorunlu alanlar nelerse burada doldurman gerekir.
    # Sende first_name/last_name/phone_number/is_active da var gibi.
    user = Users(
        id=2,
        username="ahmet",
        email="ahmet@test.com",
        hashed_password=hashed,
        role="admin",
        first_name="ahmet",
        last_name="akin",
        phone_number="1111111111",
        is_active=True,
    )

    # Aynı user zaten varsa tekrar insert etmeyelim (PK çakışır).
    existing = db.query(Users).filter(Users.id == 2).first()
    if existing is None:
        db.add(user)
        db.commit()
        db.refresh(user)     # DB tarafındaki değerleri (id vs.) objeye geri yükler
        db.expunge(user)     # session'dan kopar (DetachedInstanceError riskini azaltır)
    else:
        # var olan user'ı fixture olarak döndüreceksek alanları yükleyelim
        db.refresh(existing)
        db.expunge(existing)
        user = existing

    db.close()

    # yield: test burada çalışır, test bittikten sonra aşağıdaki teardown çalışır
    yield user

    # teardown: test boyunca eklenen verileri temizle (testler birbirini etkilemesin)
    # önce todos silinir (child), sonra users (parent) silinir
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM todos;"))
        conn.execute(text("DELETE FROM users WHERE id=2;"))
        conn.commit()


@pytest.fixture
def test_todo(test_user):
    """
    Bu fixture test DB'ye bir todo ekler.
    Parametre olarak test_user alıyor çünkü:
      - test_user çalışmadan todo eklersek FK patlar (owner_id -> users.id)
      - pytest fixture dependency: test_todo çağrılınca önce test_user çalışır.
    """
    db = TestingSessionLocal()

    # Bu değerler testlerde beklediğin değerlerle aynı olmalı.
    todo = Todos(
        title="learn to code!",
        description="need to learn everyday",
        priority=5,
        complete=False,
        owner_id=2,   # override_get_current_user() da id=2 dönüyor
    )

    db.add(todo)
    db.commit()
    db.refresh(todo)   # todo.id gibi auto-increment değerini almak için
    db.close()

    yield todo

    # teardown: sadece todos'u temizle
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM todos;"))
        conn.commit()
