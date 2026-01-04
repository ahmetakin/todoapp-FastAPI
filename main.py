from fastapi import FastAPI, Request, status
from .models import Base
from .database import engine # Database engine'i içe aktar
from .routers import auth,todos,admin,users


#frontend:
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

app = FastAPI()

#veritabanı yoksa calıstır
Base.metadata.create_all(bind=engine) #veritabanı olusturacak yoksa

from pathlib import Path

basedir = Path(__file__).resolve().parent

#frontend
app.mount("/static", StaticFiles(directory=basedir/"static"), name="static")

@app.get("/")
def test(request: Request):
    return RedirectResponse(url="/todos/todo-page", status_code=status.HTTP_302_FOUND)

@app.get("/healty")
def health_check():
    return {'status': 'Healty'}


app.include_router(auth.router)
app.include_router(todos.router)
app.include_router(admin.router)
app.include_router(users.router)