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
import re
import traceback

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


def _safe_error_message(exc: Exception) -> str:
    msg = str(exc)
    # redact connection strings/secrets if they appear in exception text
    msg = re.sub(r"mongodb(\+srv)?:\/\/[^\s]+", "mongodb://***", msg)
    msg = re.sub(r"AKIA[0-9A-Z]{16}", "AKIA****************", msg)
    return msg


@app.exception_handler(NetworkSecurityException)
async def network_security_exception_handler(request: Request, exc: NetworkSecurityException):
    logging.error("NetworkSecurityException: %s", exc)
    logging.error(traceback.format_exc())
    return Response(content=_safe_error_message(exc), status_code=500, media_type="text/plain")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logging.error("Unhandled exception: %s", exc)
    logging.error(traceback.format_exc())
    return Response(content=_safe_error_message(exc), status_code=500, media_type="text/plain")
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
        if not mongodb_url:
            return Response(
                content="MongoDB URL is missing. Set MONGO_DB_URL (or MONGODB_KEY) in the container environment.",
                status_code=400,
                media_type="text/plain",
            )
        training_pipeline = TrainingPipeline()
        training_pipeline.run_pipeline()
        return Response(content="Training successful", media_type="text/plain")
    except Exception as e:
        raise NetworkSecurityException(e,sys)

@app.post("/predict")
async def predict(request: Request, file: UploadFile = File(...)):
    try:
        df = pd.read_csv(file.file)

        if df.empty:
            return Response(
                content='{"rows": 0, "message": "Uploaded CSV has no rows."}',
                status_code=400,
                media_type="application/json",
            )

        # If the uploaded file contains the target/label column, drop it for inference.
        for target_col in ["Result", "result", "label", "Label", "class", "Class", "target", "Target"]:
            if target_col in df.columns:
                df = df.drop(columns=[target_col])
                break

        preprocessor = load_object("final_model/preprocessor.pkl")
        model = load_object("final_model/model.pkl")
        network_model = NetworkModel(preprocessor=preprocessor, model=model)
        y_pred = network_model.predict(df)
        df['prediction'] = y_pred

        output_file = "prediction_output.csv"
        df.to_csv(output_file, index=False)

        template_path = os.path.join("templates", "prediction.html")
        accept = (request.headers.get("accept") or "").lower()
        wants_html = ("text/html" in accept) and ("application/json" not in accept)
        if wants_html and os.path.exists(template_path):
            # Avoid rendering extremely large tables in the browser.
            table_html = df.head(50).to_html(classes="table table-striped")
            return templates.TemplateResponse(
                "prediction.html", {"request": request, "table_html": table_html}
            )

        # Swagger UI can become unresponsive if we return the full dataframe as JSON.
        # Return a lightweight summary + where the full CSV was saved.
        preview_size = min(25, len(df))
        preview_predictions = df[["prediction"]].head(preview_size).reset_index().to_dict(orient="records")

        payload = {
            "rows": int(len(df)),
            "output_file": output_file,
            "output_file_abs": os.path.abspath(output_file),
            "preview": preview_predictions,
            "preview_rows": int(preview_size),
        }
        return payload
    except Exception as e:
        raise NetworkSecurityException(e,sys)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app_run(app, host="0.0.0.0", port=port)

