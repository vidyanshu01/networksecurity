from networksecurity.entity.artifact_entity import DataIngestionArtifact, DataValidationArtifact
from networksecurity.entity.config_entity import DataValidationConfig
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging
from networksecurity.constant.training_pipeline import SCHEMA_FILE_PATH
from networksecurity.utils.main_utils.utils import read_yaml_file, write_yaml_file

from scipy.stats import ks_2samp
import pandas as pd
import os
import sys


class DataValidation:
    def __init__(
        self,
        data_ingestion_artifact: DataIngestionArtifact,
        data_validation_config: DataValidationConfig,
    ):
        try:
            self.data_ingestion_artifact = data_ingestion_artifact
            self.data_validation_config = data_validation_config
            self.schema_config = read_yaml_file(SCHEMA_FILE_PATH)
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    @staticmethod
    def read_data(file_path) -> pd.DataFrame:
        try:
            logging.info("data validation file reading from ingested completed")
            return pd.read_csv(file_path)
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def validate_number_of_columns(self, dataframe: pd.DataFrame) -> bool:
        try:
            schema_columns = self.schema_config.get("columns", [])
            expected_col_names = [
                list(col.keys())[0] if isinstance(col, dict) else str(col)
                for col in schema_columns
            ]
            number_of_columns = len(expected_col_names)
            logging.info(f"Required number of columns: {number_of_columns}")
            logging.info(f"Data frame has columns: {len(dataframe.columns)}")
            if len(dataframe.columns) != number_of_columns:
                return False
            if set(expected_col_names) != set(dataframe.columns):
                return False
            return True
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def detect_dataset_drift(self, base_df: pd.DataFrame, current_df: pd.DataFrame, threshold: float = 0.05) -> bool:
        try:
            status = True
            report = {}
            numerical_cols = self.schema_config.get("numerical_columns", [])
            cols_to_check = [
                c for c in numerical_cols
                if c in base_df.columns and c in current_df.columns
            ]
            if not cols_to_check:
                cols_to_check = base_df.select_dtypes(include="number").columns.tolist()

            for column in cols_to_check:
                d1 = base_df[column].dropna()
                d2 = current_df[column].dropna()
                is_same_dist = ks_2samp(d1, d2)
                if threshold <= is_same_dist.pvalue:
                    is_found = False
                else:
                    is_found = True
                    status = False
                report.update({
                    column: {
                        "p_value": float(is_same_dist.pvalue),
                        "drift_status": is_found,
                    }
                })

            drift_report_path = self.data_validation_config.drift_report_file_path
            logging.info(f"Drift report file path = {drift_report_path}")
            dir_path = os.path.dirname(drift_report_path)
            os.makedirs(dir_path, exist_ok=True)
            write_yaml_file(file_path=drift_report_path, content=report)
            return status
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def initiate_data_validation(self) -> DataValidationArtifact:
        try:
            train_file_path = self.data_ingestion_artifact.trained_file_path
            test_file_path = self.data_ingestion_artifact.test_file_path
            logging.info("train and test file path reading completed")

            train_dataframe = DataValidation.read_data(train_file_path)
            test_dataframe = DataValidation.read_data(test_file_path)
            logging.info("train and test dataframe created")

            error_messages = []
            if not self.validate_number_of_columns(dataframe=train_dataframe):
                error_messages.append("Train dataframe does not match schema columns.")
            if not self.validate_number_of_columns(dataframe=test_dataframe):
                error_messages.append("Test dataframe does not match schema columns.")
            if error_messages:
                raise ValueError(" ".join(error_messages))

            drift_status = self.detect_dataset_drift(base_df=train_dataframe, current_df=test_dataframe)
            logging.info(f"Checking drifting (no drift = True): {drift_status}")

            dir_path = os.path.dirname(self.data_validation_config.valid_train_file_path)
            os.makedirs(dir_path, exist_ok=True)

            train_dataframe.to_csv(self.data_validation_config.valid_train_file_path, index=False, header=True)
            test_dataframe.to_csv(self.data_validation_config.valid_test_file_path, index=False, header=True)

            data_validation_artifact = DataValidationArtifact(
                validation_status=drift_status,
                valid_train_file_path=self.data_validation_config.valid_train_file_path,
                valid_test_file_path=self.data_validation_config.valid_test_file_path,
                invalid_train_file_path=None,
                invalid_test_file_path=None,
                drift_report_file_path=self.data_validation_config.drift_report_file_path,
            )
            logging.info(f"Data validation artifact created: {data_validation_artifact}")
            return data_validation_artifact
        except Exception as e:
            raise NetworkSecurityException(e, sys)
