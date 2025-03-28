FROM python:3.9-alpine AS stracepy
ENV STRACEPY_GITHUB="https://github.com/bmwcarit/stracepy.git"
# install prereqs
RUN apk add --no-cache git && pip --no-cache install setuptools
# build stracepy wheel
RUN git clone $STRACEPY_GITHUB \
    && cd stracepy \
    && python setup.py bdist_wheel

FROM python:3.9-slim AS mal_detect
# install prereqs
RUN apt update && apt install strace -y

# install deps
WORKDIR /mal_dectect
COPY requirements.txt /mal_dectect
COPY --from=stracepy /stracepy/dist/*.whl /tmp/stracepy/
RUN pip --no-cache install /tmp/stracepy/*.whl
RUN pip --no-cache install -r requirements.txt

# copy code
COPY scripts /mal_dectect/

# TODO - can replace with custom entrypoint, for now just open shell
ENTRYPOINT [ "bash" ]
