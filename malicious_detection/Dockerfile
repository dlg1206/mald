FROM python:3.12-alpine3.21 AS stracepy
ENV STRACEPY_GITHUB="https://github.com/bmwcarit/stracepy.git"
# install prereqs
RUN apk add --no-cache git && pip --no-cache install setuptools
# build stracepy wheel
RUN git clone $STRACEPY_GITHUB \
    && cd stracepy \
    && python setup.py bdist_wheel

FROM python:3.12-slim AS mal_detect
LABEL maintainer="Derek Garcia <dgarcia2@hawaii.edu>"
LABEL version=1.1.0
LABEL name="mal-detect"
ENV HOME="/home/mald"
ENV PATH="$HOME/.local/bin:$PATH"

# install prereqs
RUN apt update && apt install strace -y && rm -rf /var/lib/apt/lists/*
# create user
RUN useradd -ms /bin/bash mald
# copy manifests
WORKDIR $HOME
COPY --chown=mald:mald requirements.txt $HOME
COPY --chown=mald:mald --from=stracepy /stracepy/dist/*.whl /tmp/stracepy/
# install dependencies
USER mald
RUN pip --cache-dir=/tmp/pip_cache install /tmp/stracepy/*.whl  && rm -rf /tmp/stracpy
RUN pip --cache-dir=/tmp/pip_cache install --prefer-binary -r requirements.txt
RUN rm -rf /tmp/pip_cache
# copy code maldetect code
# Copy here to no need to reinstall dependencies
COPY --chown=mald:mald malicious_detection $HOME/mal_dectect/

# TODO - can replace with custom entrypoint, for now just open shell
ENTRYPOINT [ "bash" ]
