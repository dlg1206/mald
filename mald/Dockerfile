FROM python:3.11-alpine3.22 AS stracepy
# Original: https://github.com/bmwcarit/stracepy.git
ENV STRACEPY_FORK="https://github.com/dlg1206/stracepy.git"
# install prereqs
RUN apk add --no-cache git && pip --no-cache install setuptools
# build stracepy wheel
RUN git clone $STRACEPY_FORK \
    && cd stracepy \
    && python setup.py bdist_wheel

FROM python:3.11-slim AS mald
LABEL maintainer="Derek Garcia <dgarcia2@hawaii.edu>"
LABEL version=1.4.0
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
RUN pip --cache-dir=/tmp/pip_cache install /tmp/stracepy/*.whl && rm -rf /tmp/stracepy
# install dependencies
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
