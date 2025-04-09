#!/bin/bash

path=$1

IFS='/' read -r directory file <<< "$path"
IFS='.' read -r filename extension <<< "$file"

method=""

if [ "$filename" == "pytorch_model" -o "$filename" == "training_args" -o "$extension" == "pth" ]; then
	method="torch"
elif [ "$extension" == "safetensors" ]; then
	method="tensorflow"
elif [ "$extension" == "onnx" -o "$extension" == "model" ]; then
	method="onnx"
elif [ "$extension" == "h5" ]; then
	method="pickle"
fi

python model_tracer.py "$path" "$method"

if [ "$method" == "torch" ]; then
	python model_tracer.py "$path" "pickle"
fi

if [ "$method" == "pickle" ]; then
	python model_tracer.py "$path" "dill"
fi

python parse_tracer.py
