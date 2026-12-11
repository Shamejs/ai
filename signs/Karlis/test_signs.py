import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import karlis_signs


class SignModelTests(unittest.TestCase):
    def test_cnn_outputs_all_43_classes_and_feature_maps(self):
        network = karlis_signs.SignNet(
            batch_norm=True, dropout=0.25, image_size=32
        )
        images = torch.rand(2, 3, 32, 32)
        self.assertEqual(network(images).shape, (2, 43))
        self.assertEqual(network.first_layer_maps(images).shape, (2, 32, 32, 32))

    def test_validation_split_keeps_photo_tracks_disjoint(self):
        rows = []
        for class_id in range(3):
            for track in range(10):
                for frame in range(3):
                    rows.append({
                        "ClassId": class_id,
                        "Path": f"Train/{class_id}/{class_id:05d}_{track:05d}_{frame:05d}.png",
                    })
        training, validation = karlis_signs.split_train_val(
            pd.DataFrame(rows), seed=42
        )
        train_tracks = set(
            training["Path"].str.extract(r"(\d+_\d+)_\d+\.png$")[0]
        )
        val_tracks = set(
            validation["Path"].str.extract(r"(\d+_\d+)_\d+\.png$")[0]
        )
        self.assertFalse(train_tracks & val_tracks)
        self.assertGreater(len(validation), 0)

    def test_training_loop_returns_epoch_metrics(self):
        device = torch.device("cpu")
        model = karlis_signs.build_model({"batch_norm": True, "dropout": 0.1})
        images = torch.rand(8, 3, 32, 32)
        train_images = (images.permute(0, 2, 3, 1) * 255).to(torch.uint8).numpy()
        val_images = (
            torch.rand(4, 3, 32, 32).permute(0, 2, 3, 1) * 255
        ).to(torch.uint8).numpy()
        mean = torch.from_numpy(train_images).float().div(255).mean(
            dim=(0, 1, 2)
        ).view(1, 3, 1, 1)
        std = torch.from_numpy(train_images).float().div(255).std(
            dim=(0, 1, 2)
        ).clamp_min(1e-6).view(1, 3, 1, 1)
        val_labels = np.array([0, 1, 2, 3], dtype=np.int64)
        history = karlis_signs.train_model(
            {
                "batch_norm": True,
                "dropout": 0.1,
                "batch_size": 4,
                "learning_rate": 0.001,
            },
            train_images,
            np.array([0, 1, 2, 3, 4, 5, 6, 7], dtype=np.int64),
            val_images,
            val_labels,
            mean,
            std,
            1,
            device,
        )[1]
        self.assertEqual(len(history), 1)
        self.assertIn("val_acc", history[0])


if __name__ == "__main__":
    unittest.main()
