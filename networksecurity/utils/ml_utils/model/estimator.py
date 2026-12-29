from networksecurity.constant.training_pipeline import MODEL_TRAINER_MODEL_FILE_NAME, SAVED_MODEL_DIR
import sys
import pandas as pd

from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.services.url_feature_extractor import URLFeatureExtractor


class NetworkModel:
    def __init__(self, preprocessor, model):
        try:
            self.preprocessor = preprocessor
            self.model = model
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    @staticmethod
    def _align_features(x):
        if isinstance(x, pd.DataFrame):
            feature_cols = URLFeatureExtractor.FEATURE_COLUMNS
            if all(col in x.columns for col in feature_cols):
                return x[feature_cols].astype(float)
            url_col = next((c for c in ("URL", "url") if c in x.columns), None)
            if url_col is not None:
                return URLFeatureExtractor.extract_dataframe(x[url_col].astype(str).tolist())
        return x

    def predict(self, x):
        try:
            aligned = self._align_features(x)
            x_transform = self.preprocessor.transform(aligned)
            y_hat = self.model.predict(x_transform)
            return y_hat
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def predict_proba(self, x):
        try:
            aligned = self._align_features(x)
            x_transform = self.preprocessor.transform(aligned)
            if hasattr(self.model, "predict_proba"):
                return self.model.predict_proba(x_transform)
            preds = self.model.predict(x_transform)
            return [[1.0 - float(p), float(p)] for p in preds]
        except Exception as e:
            raise NetworkSecurityException(e, sys)
