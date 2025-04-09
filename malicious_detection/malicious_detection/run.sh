#!/bin/bash

echo "Running Docker container..."
docker run --rm -it mal_detect \
	./wrapper.sh $1
