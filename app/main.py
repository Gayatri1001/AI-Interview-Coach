from fastapi import FastAPI
from app.routers import home, auth
import app.models


app = FastAPI(
    title="AI Interview Coach API",
    version="1.0.0",
)

app.include_router(home.router)
app.include_router(auth.router)