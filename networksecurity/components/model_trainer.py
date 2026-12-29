import os
import sys
import numpy as np
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging

from networksecurity.entity.artifact_entity import DataTransformationArtifact, ModelTrainerArtifact
from networksecurity.entity.config_entity import ModelTrainerConfig

from networksecurity.utils.ml_utils.model.estimator import NetworkModel
from networksecurity.utils.main_utils.utils import save_object, load_object
from networksecurity.utils.main_utils.utils import load_numpy_array_data, evaluate_models
from networksecurity.utils.ml_utils.metric.classification_metric import get_classification_score

from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (
    AdaBoostClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
)
import warnings

warnings.filterwarnings("ignore")

try:
    import mlflow
    import mlflow.sklearn
except ImportError:
    mlflow = None

try:
    import dagshub
except ImportError:
    dagshub = None


class ModelTrainer:
    def __init__(
        self,
        model_trainer_config: ModelTrainerConfig,
        data_transformation_artifact: DataTransformationArtifact,
    ):
        try:
            logging.info("initiate model trainer config and data transformation artifact")
            self.model_trainer_config = model_trainer_config
            self.data_transformation_artifact = data_transformation_artifact
        except Exception as e:
            raise NetworkSecurityException(e, sys)

    def track_mlflow(self, best_model, classificationmetric, X_train, run_name: str = "model-eval"):
        if mlflow is None:
            logging.warning("MLflow is not installed; skipping experiment tracking.")
            return

        tracking_mode = "local"
        tracking_uri = os.getenv("MLFLOW_TRACKING_URI")
        dagshub_token = os.getenv("DAGSHUB_USER_TOKEN")

        if tracking_uri or dagshub_token:
            try:
                if dagshub_token:
                    os.environ.setdefault("MLFLOW_TRACKING_PASSWORD", dagshub_token)
                    if dagshub is not None:
                        try:
                            dagshub.auth.add_app_token(dagshub_token)
                        except Exception:
                            pass
                if tracking_uri:
                    if dagshub is not None and "dagshub.com" in tracking_uri:
                        parts = [p for p in urlparse(tracking_uri).path.strip("/").split("/") if p]
                        if len(parts) >= 2:
                            owner = parts[0]
                            repo = parts[1].removesuffix(".mlflow")
                            os.environ.setdefault("MLFLOW_TRACKING_USERNAME", owner)
                            dagshub.init(repo_owner=owner, repo_name=repo, mlflow=True)
                    mlflow.set_tracking_uri(tracking_uri)
                elif dagshub is not None:
                    dagshub.init(repo_owner="vidyanshu01", repo_name="networksecurity", mlflow=True)
                    mlflow.set_tracking_uri("https://dagshub.com/vidyanshu01/networksecurity.mlflow")
                tracking_mode = "remote"
            except Exception as exc:
                logging.warning(f"Remote DagsHub/MLflow unavailable ({exc}); falling back to local ./mlruns.")
                mlflow.set_tracking_uri("file:./mlruns")
        else:
            mlflow.set_tracking_uri("file:./mlruns")

        try:
            logging.info(f"Tracking MLflow run ({tracking_mode})")
            mlflow.set_experiment("NetworkSecurity_Experiment")
            with mlflow.start_run(run_name=run_name):
                f1_score = classificationmetric.f1_score
                precision_score = classificationmetric.precision_score
                recall_score = classificationmetric.recall_score

                mlflow.log_params(best_model.get_params())
                mlflow.log_metric(key="f1_score", value=f1_score)
                mlflow.log_metric(key="precision", value=precision_score)
                mlflow.log_metric(key="recall_score", value=recall_score)
                try:
                    mlflow.sklearn.log_model(
                        best_model,
                        name="model",
                        input_example=X_train[:1],
                        serialization_format="cloudpickle",
                    )
                except Exception as model_log_exc:
                    logging.warning(f"MLflow model artifact upload skipped ({model_log_exc}); metrics/params logged.")
        except Exception as exc:
            logging.warning(f"MLflow logging skipped due to error: {exc}")

    def train_model(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        x_test: np.ndarray,
        y_test: np.ndarray,
    ) -> ModelTrainerArtifact:
        models = {
            "Random Forest": RandomForestClassifier(random_state=42, n_jobs=-1),
            "Decision Tree": DecisionTreeClassifier(random_state=42),
            "Gradient Boosting": GradientBoostingClassifier(random_state=42),
            "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
            "AdaBoost": AdaBoostClassifier(random_state=42),
        }
        params = {
            "Decision Tree": {
                "criterion": ["gini", "entropy"],
                "max_depth": [None, 15, 25],
                "max_features": ["sqrt", None],
            },
            "Random Forest": {
                "criterion": ["gini", "entropy"],
                "max_features": ["sqrt", "log2"],
                "n_estimators": [100, 200],
            },
            "Gradient Boosting": {
                "learning_rate": [0.1, 0.05],
                "subsample": [0.8, 1.0],
                "max_features": ["sqrt", None],
                "n_estimators": [100, 150],
            },
            "Logistic Regression": {
                "C": [0.1, 1.0, 10.0],
            },
            "AdaBoost": {
                "learning_rate": [0.1, 0.5, 1.0],
                "n_estimators": [50, 100],
            },
        }

        model_report: dict = evaluate_models(
            X_train=X_train,
            y_train=y_train,
            X_test=x_test,
            y_test=y_test,
            models=models,
            param=params,
        )

        best_model_score = max(sorted(model_report.values()))
        best_model_name = list(model_report.keys())[
            list(model_report.values()).index(best_model_score)
        ]
        logging.info(f"best model score (F1): {best_model_score:.4f} for model {best_model_name}")
        best_model = models[best_model_name]

        y_train_pred = best_model.predict(X_train)
        classification_train_metric = get_classification_score(y_true=y_train, y_pred=y_train_pred)

        logging.info("Starting mlflow for training")
        self.track_mlflow(best_model, classification_train_metric, X_train, run_name=f"{best_model_name}_train")

        y_test_pred = best_model.predict(x_test)
        classification_test_metric = get_classification_score(y_true=y_test, y_pred=y_test_pred)

        logging.info("Starting mlflow for testing")
        self.track_mlflow(best_model, classification_test_metric, X_train, run_name=f"{best_model_name}_test")

        if classification_test_metric.f1_score < self.model_trainer_config.expected_accuracy:
            raise ValueError(
                f"Best model F1 ({classification_test_metric.f1_score:.4f}) is below expected threshold "
                f"({self.model_trainer_config.expected_accuracy:.4f})."
            )

        preprocessor = load_object(file_path=self.data_transformation_artifact.transformed_object_file_path)

        model_dir_path = os.path.dirname(self.model_trainer_config.trained_model_file_path)
        os.makedirs(model_dir_path, exist_ok=True)

        network_model = NetworkModel(preprocessor=preprocessor, model=best_model)
        save_object(self.model_trainer_config.trained_model_file_path, obj=network_model)
        save_object("final_model/model.pkl", best_model)

        model_trainer_artifact = ModelTrainerArtifact(
            trained_model_file_path=self.model_trainer_config.trained_model_file_path,
            trained_metric_artifact=classification_train_metric,
            test_metric_artifact=classification_test_metric,
        )
        logging.info(f"Model trainer artifact: {model_trainer_artifact}")
        return model_trainer_artifact

    def initiate_model_trainer(self) -> ModelTrainerArtifact:
        try:
            train_file_path = self.data_transformation_artifact.transformed_train_file_path
            test_file_path = self.data_transformation_artifact.transformed_test_file_path

            train_arr = load_numpy_array_data(train_file_path)
            test_arr = load_numpy_array_data(test_file_path)
            logging.info("Train and test split loaded")
            x_train, y_train, x_test, y_test = (
                train_arr[:, :-1],
                train_arr[:, -1],
                test_arr[:, :-1],
                test_arr[:, -1],
            )

            model_trainer_artifact = self.train_model(x_train, y_train, x_test, y_test)
            return model_trainer_artifact
        except Exception as e:
            raise NetworkSecurityException(e, sys)
