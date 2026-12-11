import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import arturciks_signs as model


class SignModelTests(unittest.TestCase):
    def test_cnn_outputs_all_43_classes_and_feature_maps(self):
        network = model.SignNet()
        images = torch.rand(2, 3, 32, 32)
        self.assertEqual(network(images).shape, (2, 43))
        self.assertEqual(network.first_layer_maps(images).shape, (2, 32, 32, 32))

    def test_roi_loading_crops_and_resizes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = np.zeros((20, 30, 3), dtype=np.uint8)
            image[5:15, 8:22] = (255, 0, 0)
            Image.fromarray(image).save(root / "sign.png")
            original_dir = model.DATA_DIR
            try:
                model.DATA_DIR = root
                row = {
                    "Path": "sign.png",
                    "Roi.X1": 8,
                    "Roi.Y1": 5,
                    "Roi.X2": 21,
                    "Roi.Y2": 14,
                }
                result = model.load_image(row, size=32, roi=True)
            finally:
                model.DATA_DIR = original_dir
        self.assertEqual(result.shape, (32, 32, 3))
        self.assertGreater(float(result[:, :, 0].mean()), 240)

    def test_validation_split_keeps_photo_tracks_disjoint(self):
        rows = []
        for class_id in range(3):
            for track in range(10):
                for frame in range(3):
                    rows.append({
                        "ClassId": class_id,
                        "Path": (
                            f"Train/{class_id}/{class_id:05d}_{track:05d}_"
                            f"{frame:05d}.png"
                        ),
                    })
        training, validation = model.split_train_val(
            pd.DataFrame(rows), seed=42
        )
        train_tracks = set(
            training["Path"].str.extract(r"(\d+_\d+)_\d+\.png$")[0]
        )
        validation_tracks = set(
            validation["Path"].str.extract(r"(\d+_\d+)_\d+\.png$")[0]
        )
        self.assertFalse(train_tracks & validation_tracks)
        self.assertGreater(len(validation), 0)

    def test_augmentation_preserves_batch_shape_and_valid_range(self):
        source = torch.rand(4, 3, 32, 32)
        result = model.augment(source, torch.Generator().manual_seed(42))
        self.assertEqual(result.shape, source.shape)
        self.assertGreaterEqual(float(result.min()), 0)
        self.assertLessEqual(float(result.max()), 1)

    def test_training_loop_returns_epoch_metrics(self):
        device = torch.device("cpu")
        data = {
            "x_train": torch.rand(8, 3, 32, 32),
            "y_train": torch.randint(0, 43, (8,)),
            "x_val": torch.rand(4, 3, 32, 32),
            "y_val": torch.randint(0, 43, (4,)),
            "mean": torch.zeros(1, 3, 1, 1),
            "std": torch.ones(1, 3, 1, 1),
        }
        config = {"width": 4, "batch_size": 4, "seed": 42}
        _network, history = model.train_model(config, data, 1, device)
        self.assertEqual(len(history), 1)
        self.assertIn("validation_accuracy", history[0])


if __name__ == "__main__":
    unittest.main()
