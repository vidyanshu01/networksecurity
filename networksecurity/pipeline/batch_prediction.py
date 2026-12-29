import os
import sys
import pandas as pd

from networksecurity.constant.training_pipeline import PREDICTION_OUTPUT_FILE_PATH
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging
from networksecurity.utils.main_utils.utils import load_object
from networksecurity.utils.ml_utils.model.estimator import NetworkModel


class BatchPredictionPipeline:
    """Runs batch phishing URL predictions using the trained preprocessor and model."""

    def __init__(
        self,
        preprocessor_path: str = os.path.join("final_model", "preprocessor.pkl"),
        model_path: str = os.path.join("final_model", "model.pkl"),
    ):
        self.preprocessor_path = preprocessor_path
        self.model_path = model_path

    def predict_dataframe(self, df: pd.DataFrame, output_path: str = PREDICTION_OUTPUT_FILE_PATH) -> pd.DataFrame:
        try:
            preprocessor = load_object(self.preprocessor_path)
            model = load_object(self.model_path)
            network_model = NetworkModel(preprocessor=preprocessor, model=model)

            y_pred = network_model.predict(df)
            probs = network_model.predict_proba(df)
            phish_probs = [round(float(p[1]), 4) for p in probs]

            result_df = df.copy()
            result_df["predicted_column"] = [int(p) for p in y_pred]
            result_df["prediction_label"] = ["Phishing" if int(p) == 1 else "Legitimate" for p in y_pred]
            result_df["phishing_probability"] = phish_probs

            if output_path:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                result_df.to_csv(output_path, index=False)
                logging.info(f"Batch predictions saved to {output_path}")

            return result_df
        except Exception as e:
            raise NetworkSecurityException(e, sys)
