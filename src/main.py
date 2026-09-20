from fastapi import FastAPI, APIRouter 
# from dotenv import load_dotenv
# load_dotenv(".env")
from routes import base
from routes import data
from motor.motor_asyncio import AsyncIOMotorClient
from helpers.config import get_settings  



app = FastAPI()
# from contextlib import asynccontextmanager

# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     # ---- Startup logic (runs before "yield") ----
#     settings = get_settings()
#     app.mongo_conn = AsyncIOMotorClient(settings.MONGODB_URL)
#     app.mongo_client = app.mongo_conn[settings.MONGODB_DATABASE]

#     yield  # <-- app runs while paused here

#     # ---- Shutdown logic (runs after "yield") ----
#     app.mongo_conn.close()

# app = FastAPI(lifespan=lifespan)


@app.on_event("startup")
async def startup_db_clien():
    settings =get_settings()
    app.mongo_conn = AsyncIOMotorClient(settings.MONGODB_URL)
    app.mongo_client = app.mongo_conn[settings.MONGODB_DATABASE]

@app.on_event("shutdown")
async def shutdown_db_client():
    app.mongo_conn.close()




app.include_router(base.router)
app.include_router(data.data_router)
