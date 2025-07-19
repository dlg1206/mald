#!/bin/bash
# build mald container
docker build -t mald:1.3.1 ../malicious_detection

# spin up 1 containers with 50 GB worth of space
docker run --rm -itd -p 5000:5000 --name mald_0 mald:1.3.1 -l DEBUG server -H 0.0.0.0 --cache-size 50

# show launched
docker ps
