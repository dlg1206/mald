"""
File: model_loader.py

Description: Collection of methods to load supported models

@author Derek Garcia
"""
"""
ADDING ADDITIONAL SERIALIZATION METHODS
=====
1. Create a new enum in the `SerializationMethod` class with its simple name
2. Add the method's serialization method
    - If additional loading steps are required, create a separate loading method like above
3. Add the method's serialization method as a one-liner string with the model file as 'model_file_path'
    - actual path will be provided when used
"""


def load_tensorflow(model_file_path: str) -> None:
    """
    Load a tensorflow file

    :param model_file_path: Path to model to attempt to load
    """
    from tensorflow import keras
    return keras.models.load_model(model_file_path)


def load_numpy(model_file_path: str) -> None:
    """
    Load a numpy file

    :param model_file_path: Path to model to attempt to load
    """
    import numpy as np
    np.load(model_file_path)


def load_onnx(model_file_path: str) -> None:
    """
    Load an onnx file

    :param model_file_path: Path to model to attempt to load
    """
    import onnx
    onnx.load(model_file_path)


def load_torchscript(model_file_path: str) -> None:
    """
    Load a torch script file

    :param model_file_path: Path to model to attempt to load
    """
    from torch import jit
    jit.load(model_file_path)


def load_joblib(model_file_path: str) -> None:
    """
    Load a joblib file

    :param model_file_path: Path to model to attempt to load
    """
    import joblib
    joblib.load(model_file_path)


def load_dill(model_file_path: str) -> None:
    """
    Load a dill file

    :param model_file_path: Path to model to attempt to load
    """
    import dill
    with open(model_file_path, 'rb') as f:
        dill.load(f)


def load_pickle(model_file_path: str) -> None:
    """
    Load a pickle file

    :param model_file_path: Path to model to attempt to load
    """
    import pickle
    with open(model_file_path, 'rb') as f:
        pickle.load(f)


def load_torch(model_file_path: str) -> None:
    """
    Load a torch file

    :param model_file_path: Path to model to attempt to load
    """
    import torch
    torch.load(model_file_path, map_location=torch.device('cpu'))


def load_safetensors(model_file_path: str) -> None:
    """
    Load a safetensors file

    :param model_file_path: Path to model to attempt to load
    """
    from safetensors.torch import load_file
    load_file(model_file_path)
