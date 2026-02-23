import os
import sys
import shutil

from networksecurity.constants.training_pipeline import TRAINING_BUCKET_NAME
from networksecurity.cloud.s3_syncer import S3Sync
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging

from networksecurity.components.data_ingest import DataIngestion
from networksecurity.components.data_validation import DataValidation
from networksecurity.components.data_transformation import DataTransformation
from networksecurity.components.model_trainer import ModelTrainer

from networksecurity.entity.config_entity import (
    DataIngestionConfig,
    DataTransformationConfig,
    DataValidationConfig,
    ModelTrainerConfig,
    TrainingPipelineConfig,
)

from networksecurity.entity.artifact_entity import (
    DataIngestionArtifact,
    DataValidationArtifact,
    DataTransformationArtifact,
    ModelTrainerArtifact,
)

class TrainingPipeline:
    def __init__(self):
        self.training_pipeline_config = TrainingPipelineConfig()
        self.s3_sync = S3Sync()

    def start_training_pipeline(self):
        try:
            #data ingestion
            data_ingestion_config = DataIngestionConfig(training_pipeline_config=self.training_pipeline_config)
            logging.info("Starting data ingestion")
            data_ingestion = DataIngestion(data_ingestion_config=data_ingestion_config)
            logging.info("Initiating data ingestion")
            data_ingestion_artifact = data_ingestion.initiate_data_ingestion()
            logging.info(f"Data ingestion completed and artifact : {data_ingestion_artifact}")
            print(data_ingestion_artifact)
            return data_ingestion_artifact
        except Exception as e:
            raise NetworkSecurityException(e,sys)
        
    def start_data_validation(self,data_ingestion_artifact:DataIngestionArtifact):
        try:
            #data validation
            data_validation_config = DataValidationConfig(training_pipeline_config = self.training_pipeline_config)
            data_validation = DataValidation(data_ingestion_artifact = data_ingestion_artifact, data_validation_config = data_validation_config)
            logging.info("Initiating data validation")
            data_validation_artifact = data_validation.initiate_data_validation()
            return data_validation_artifact
        except Exception as e:
            raise NetworkSecurityException(e,sys)

    def start_data_transformation(self,data_validation_artifact:DataValidationArtifact):
        try:
            #data transformation
            data_transformation_config = DataTransformationConfig(training_pipeline_config = self.training_pipeline_config)
            data_transformation = DataTransformation(data_transformation_config = data_transformation_config, data_validation_artifact = data_validation_artifact)
            data_transformation_artifact = data_transformation.initiate_data_transformation()
            return data_transformation_artifact
        except Exception as e:
            raise NetworkSecurityException(e,sys)
        
    def start_model_trainer(self,data_transformation_artifact:DataTransformationArtifact):
        try:
            #model trainer
            model_trainer_config = ModelTrainerConfig(training_pipeline_config = self.training_pipeline_config)
            model_trainer = ModelTrainer(model_trainer_config = model_trainer_config, data_transformation_artifact = data_transformation_artifact)
            model_trainer_artifact = model_trainer.initiate_model_trainer()
            return model_trainer_artifact
        except Exception as e:
            raise NetworkSecurityException(e,sys)
        
    def sync_artifact_dir_to_s3(self):
        try:
            s3_folder = f"artifact/{self.training_pipeline_config.timestsmp}"
            self.s3_sync.sync_folder_to_s3(
                local_folder=self.training_pipeline_config.artifact_dir,
                bucket_name=TRAINING_BUCKET_NAME,
                s3_folder=s3_folder,
            )

        except Exception as e:
            raise NetworkSecurityException(e,sys)
        

    # my local final modelis going to s3 bucket for deployment purpose     
    def sync_saved_model_dir_to_s3(self):
        try:
            s3_folder = f"saved_model/{self.training_pipeline_config.timestsmp}"
            self.s3_sync.sync_folder_to_s3(
                local_folder=self.training_pipeline_config.saved_model_dir,
                bucket_name=TRAINING_BUCKET_NAME,
                s3_folder=s3_folder,
            )

        except Exception as e:
            raise NetworkSecurityException(e,sys)       
        
    def run_pipeline(self):
        try:
            data_ingestion_artifact = self.start_training_pipeline()
            data_validation_artifact = self.start_data_validation(data_ingestion_artifact=data_ingestion_artifact)  
            data_transformation_artifact = self.start_data_transformation(data_validation_artifact=data_validation_artifact)
            model_trainer_artifact = self.start_model_trainer(data_transformation_artifact=data_transformation_artifact)

            os.makedirs(self.training_pipeline_config.saved_model_dir, exist_ok=True)
            saved_model_file_path = os.path.join(
                self.training_pipeline_config.saved_model_dir, "model.pkl"
            )
            shutil.copy2(model_trainer_artifact.trained_model_file_path, saved_model_file_path)
            
            self.sync_artifact_dir_to_s3()
            self.sync_saved_model_dir_to_s3()
        
        except Exception as e:  
             raise NetworkSecurityException(e,sys)
        

    
