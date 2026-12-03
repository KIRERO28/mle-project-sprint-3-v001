"""Проверка локального артефакта версии 4 на сохранённом примере MLflow."""

from pathlib import Path

import mlflow
import numpy as np
from mlflow.models import Model


MODEL_DIR = Path(__file__).resolve().parent / "services/models/apartment-price-regressor-v4"
EXPECTED_RUN_ID = "a990b0088d0942b8ae2506af360a305e"
EXPECTED_PRICE = 7938888.938197468


def main():
    metadata = Model.load(str(MODEL_DIR))
    if metadata.run_id != EXPECTED_RUN_ID:
        raise RuntimeError(f"Неожиданный запуск MLflow: {metadata.run_id}")

    example = metadata.load_input_example(str(MODEL_DIR)).iloc[:1]
    model = mlflow.pyfunc.load_model(str(MODEL_DIR))
    prediction = model.predict(example)
    if prediction.shape != (1,) or not np.isfinite(prediction).all():
        raise RuntimeError(f"Некорректный прогноз: {prediction}")

    np.testing.assert_allclose(prediction, [EXPECTED_PRICE], rtol=0, atol=0.01)
    print(f"Reference prediction: {prediction[0]:.2f} RUB")


if __name__ == "__main__":
    main()
