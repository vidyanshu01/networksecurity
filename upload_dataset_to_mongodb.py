import os
import sys
import json

from dotenv import load_dotenv
load_dotenv()
MONGO_DB_URL = os.getenv("MONGO_DB_URL")

import certifi
ca = certifi.where()

import pandas as pd
import pymongo

from networksecurity.constant.training_pipeline import (
    DATA_INGESTION_COLLECTION_NAME,
    DATA_INGESTION_DATABASE_NAME,
    LOCAL_DATA_FILE_PATH,
)
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging


class NetworkData_Extract:
    def __init__(self):
        try:
            pass
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def csv_to_json_convertor(self, file_path):
        try:
            data = pd.read_csv(file_path)
            data.reset_index(drop=True, inplace=True)
            records = list(json.loads(data.T.to_json()).values())
            return records
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def insert_data_mangodb(self, records, database, collection, replace_existing: bool = True):
        try:
            if not MONGO_DB_URL:
                raise ValueError("MONGO_DB_URL is not configured in environment.")

            self.database = database
            self.collection = collection
            self.records = records

            client_kwargs = {"serverSelectionTimeoutMS": 10000}
            if "mongodb+srv://" in MONGO_DB_URL or "tls=true" in MONGO_DB_URL.lower():
                client_kwargs["tlsCAFile"] = ca

            self.mongo_client = pymongo.MongoClient(MONGO_DB_URL, **client_kwargs)
            db = self.mongo_client[self.database]
            col = db[self.collection]

            if replace_existing:
                col.delete_many({})

            batch_size = 2000
            for idx in range(0, len(self.records), batch_size):
                col.insert_many(self.records[idx : idx + batch_size])

            logging.info(f"Inserted {len(self.records)} records into MongoDB {database}.{collection}")
            return len(self.records)
        except Exception as e:
            raise NetworkSecurityException(e, sys)


if __name__ == "__main__":
    FILE_PATH = LOCAL_DATA_FILE_PATH
    DATABASE = DATA_INGESTION_DATABASE_NAME
    Collection = DATA_INGESTION_COLLECTION_NAME
    networkobj = NetworkData_Extract()
    records = networkobj.csv_to_json_convertor(file_path=FILE_PATH)
    print(f"Loaded {len(records)} records from {FILE_PATH}")
    no_of_records = networkobj.insert_data_mangodb(records, DATABASE, Collection)
    print(f"Inserted {no_of_records} records into MongoDB")
