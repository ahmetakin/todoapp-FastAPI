from sqlalchemy import create_engine # SQLAlchemy database engine
from sqlalchemy.orm import sessionmaker # SQLAlchemy session maker
from sqlalchemy.ext.declarative import declarative_base # Base class for declarative models

SQLALCHEMY_DATABASE_URL ="mariadb+pymysql://root:123456@127.0.0.1:3306/fastapi_todo" # 'sqlite:///./todos.db' #burada SQLite veritabanı URL'si tanımlanıyor

engine = create_engine(SQLALCHEMY_DATABASE_URL) #burada database engine oluşturuluyor //, connect_args={'check_same_thread': False}

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) #burada session maker oluşturuluyor

Base = declarative_base() #burada Base sınıfı oluşturuluyor
