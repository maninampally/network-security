import os
import sys

import certifi

from networksecurity.utils.ml_utils.model.estimator import NetworkModel
ca = certifi.where()

from dotenv import load_dotenv
load_dotenv()
mongodb_url = os.getenv("MONGODB_KEY") or os.getenv("MONGO_DB_URL")
print("MongoDB URL is set" if mongodb_url else "MongoDB URL is missing")

import pymongo
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.pipeline.training_pipeline import TrainingPipeline
from networksecurity.logging.logger import logging

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, File, UploadFile, Request
from uvicorn import run as app_run
from fastapi.responses import Response
from starlette.responses import RedirectResponse
import pandas as pd

from networksecurity.utils.main_utils.utils import save_numpy_array_data,save_object,load_object

client = pymongo.MongoClient(mongodb_url, tlsCAFile=ca) if mongodb_url else None

from networksecurity.constants.training_pipeline import DATA_INGESTION_COLLECTION_NAME
from networksecurity.constants.training_pipeline import DATA_INGESTION_DATABASE_NAME

if client is None:
    database = None
    collection = None
else:
    database = client[DATA_INGESTION_DATABASE_NAME]
    collection = database[DATA_INGESTION_COLLECTION_NAME]

app = FastAPI()
origins = ["*"]
app.add_middleware(
    CORSMiddleware,
    
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory="./templates")

@app.get("/",tags=['authentication'])
async def index():
    return RedirectResponse(url="/docs")    

@app.get("/train")
async def train():
    try:
        training_pipeline = TrainingPipeline()
        training_pipeline.run_pipeline()
        return Response(content="Training successful", media_type="text/plain")
    except Exception as e:
        raise NetworkSecurityException(e,sys)

@app.post("/predict")
async def predict(request: Request, file: UploadFile = File(...)):
    try:
        df = pd.read_csv(file.file)

        # If the uploaded file contains the target/label column, drop it for inference.
        for target_col in ["Result", "result", "label", "Label", "class", "Class", "target", "Target"]:
            if target_col in df.columns:
                df = df.drop(columns=[target_col])
                break

        preprocessor = load_object("final_model/preprocessor.pkl")
        model = load_object("final_model/model.pkl")
        network_model = NetworkModel(preprocessor=preprocessor, model=model)
        print(df.iloc[0])
        y_pred = network_model.predict(df)
        print(y_pred)
        df['prediction'] = y_pred
        print(df['prediction'])

        # return df.to_json()
        df.to_csv("prediction_output.csv", index=False)

        template_path = os.path.join("templates", "prediction.html")
        if os.path.exists(template_path):
            table_html = df.to_html(classes="table table-striped")
            return templates.TemplateResponse(
                "prediction.html", {"request": request, "table_html": table_html}
            )

        return Response(content=df.to_json(orient="records"), media_type="application/json")
    except Exception as e:
        raise NetworkSecurityException(e,sys)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app_run(app, host="0.0.0.0", port=port)

