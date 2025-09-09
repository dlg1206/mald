FROM python:3.11-alpine3.22 AS stracepy
ENV STRACEPY_GITHUB="https://github.com/bmwcarit/stracepy.git"
# install prereqs
RUN apk add --no-cache git && pip --no-cache install setuptools
# build stracepy wheel
RUN git clone $STRACEPY_GITHUB \
    && cd stracepy \
    && python setup.py bdist_wheel

FROM python:3.11-slim AS mald
LABEL maintainer="Derek Garcia <dgarcia2@hawaii.edu>"
LABEL version=1.3.2
LABEL name="mald"
ENV TF_CPP_MIN_LOG_LEVEL=2
ENV PYTHONPATH=/app/mald
WORKDIR /app
# install ml-libs
COPY ml-requirements.txt /app
RUN pip --cache-dir=/tmp/pip_cache install --prefer-binary -r ml-requirements.txt
# install prereqs
RUN apt update && apt install strace -y && rm -rf /var/lib/apt/lists/*
# install stracepy
COPY --from=stracepy /stracepy/dist/*.whl /tmp/stracepy/
RUN pip --cache-dir=/tmp/pip_cache install /tmp/stracepy/*.whl && rm -rf /tmp/stracepy]
# install dependencies
ARG GUNICORN_VERSION=23.0.0
RUN pip --cache-dir=/tmp/pip_cache install --prefer-binary gunicorn==$GUNICORN_VERSION
COPY requirements.txt /app
RUN pip --cache-dir=/tmp/pip_cache install --prefer-binary -r requirements.txt && rm -rf /tmp/pip_cache
# copy code mald code
COPY mald mald
# create user
RUN useradd -M mald
USER mald
# launch cli
ENTRYPOINT [ "python3", "mald" ]
CMD [ "-h" ]
