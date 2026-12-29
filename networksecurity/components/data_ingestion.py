from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging
from networksecurity.constant.training_pipeline import LOCAL_DATA_FILE_PATH, TARGET_COLUMN
from networksecurity.entity.config_entity import DataIngestionConfig
from networksecurity.entity.artifact_entity import DataIngestionArtifact

import os
import sys
import certifi
import numpy as np
import pandas as pd
try:
    import pymongo
except ImportError:
    pymongo = None
from sklearn.model_selection import train_test_split
from dotenv import load_dotenv

load_dotenv()

MONGO_DB_URL = os.getenv("MONGO_DB_URL")


class DataIngestion:
    def __init__(self, data_ingestion_config: DataIngestionConfig):
        try:
            self.data_ingestion_config = data_ingestion_config
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def export_collection_as_dataframe(self):
        """
        Read data from MongoDB with automatic fallback to the local dataset CSV
        if MongoDB credentials/network are unavailable or the collection is empty.
        """
        try:
            database_name = self.data_ingestion_config.database_name
            collection_name = self.data_ingestion_config.collection_name
            df = pd.DataFrame()

            if MONGO_DB_URL and pymongo is not None:
                try:
                    client_kwargs = {"serverSelectionTimeoutMS": 5000, "connectTimeoutMS": 5000}
                    if "mongodb+srv://" in MONGO_DB_URL or "tls=true" in MONGO_DB_URL.lower():
                        client_kwargs["tlsCAFile"] = certifi.where()

                    self.mongo_client = pymongo.MongoClient(MONGO_DB_URL, **client_kwargs)
                    collection = self.mongo_client[database_name][collection_name]
                    records = list(collection.find())
                    if records:
                        df = pd.DataFrame(records)
                        logging.info(f"Exported {len(df)} records from MongoDB ({database_name}.{collection_name})")
                    else:
                        logging.warning(
                            f"MongoDB collection {database_name}.{collection_name} is empty; falling back to local dataset."
                        )
                except Exception as mongo_err:
                    logging.warning(
                        f"MongoDB unavailable ({type(mongo_err).__name__}); falling back to local dataset {LOCAL_DATA_FILE_PATH}."
                    )
            elif MONGO_DB_URL and pymongo is None:
                logging.warning(
                    f"pymongo is not installed; falling back to local dataset {LOCAL_DATA_FILE_PATH}."
                )
            else:
                logging.warning(f"MONGO_DB_URL not set; falling back to local dataset {LOCAL_DATA_FILE_PATH}.")

            if df.empty:
                if not os.path.exists(LOCAL_DATA_FILE_PATH):
                    raise FileNotFoundError(
                        f"Neither MongoDB records nor local dataset file '{LOCAL_DATA_FILE_PATH}' were found."
                    )
                df = pd.read_csv(LOCAL_DATA_FILE_PATH)
                logging.info(f"Loaded {len(df)} records from local dataset fallback: {LOCAL_DATA_FILE_PATH}")

            if "_id" in df.columns.to_list():
                df = df.drop(columns=["_id"], axis=1)

            df.replace({"na": np.nan}, inplace=True)
            return df
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def export_data_into_feature_store(self, dataframe: pd.DataFrame):
        try:
            feature_store_file_path = self.data_ingestion_config.feature_store_file_path
            dir_path = os.path.dirname(feature_store_file_path)
            os.makedirs(dir_path, exist_ok=True)
            dataframe.to_csv(feature_store_file_path, index=False, header=True)

            logging.info("Export data into Feature Store Successfully")
            return dataframe
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def split_data_as_train_test(self, dataframe: pd.DataFrame):
        try:
            stratify_col = None
            if TARGET_COLUMN in dataframe.columns and dataframe[TARGET_COLUMN].nunique() >= 2:
                if dataframe[TARGET_COLUMN].value_counts().min() >= 2:
                    stratify_col = dataframe[TARGET_COLUMN]

            train_set, test_set = train_test_split(
                dataframe,
                test_size=self.data_ingestion_config.train_test_split_ratio,
                random_state=42,
                stratify=stratify_col,
            )
            logging.info("Performed train test split on the dataframe")

            dir_path = os.path.dirname(self.data_ingestion_config.training_file_path)
            os.makedirs(dir_path, exist_ok=True)

            logging.info("Exporting train and test file path.")
            train_set.to_csv(self.data_ingestion_config.training_file_path, index=False, header=True)
            test_set.to_csv(self.data_ingestion_config.testing_file_path, index=False, header=True)
            logging.info("Exported train and test file path.")
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def initiate_data_ingestion(self):
        try:
            dataframe = self.export_collection_as_dataframe()
            dataframe = self.export_data_into_feature_store(dataframe)
            self.split_data_as_train_test(dataframe)
            dataingestionartifact = DataIngestionArtifact(
                trained_file_path=self.data_ingestion_config.training_file_path,
                test_file_path=self.data_ingestion_config.testing_file_path,
            )
            return dataingestionartifact
        except Exception as e:
            raise NetworkSecurityException(e, sys)
