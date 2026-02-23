import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.pipeline.training_pipeline import TrainingPipeline

if __name__ == "__main__":
    try:
        TrainingPipeline().run_pipeline()
    except Exception as e:
        raise NetworkSecurityException(e,sys)