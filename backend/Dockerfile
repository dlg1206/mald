FROM python:3.13-alpine3.22 AS runtime
# install dependencies
WORKDIR /app
ARG GUNICORN_VERSION=23.0.0
RUN pip install --no-cache-dir gunicorn==$GUNICORN_VERSION
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# copy code
COPY app.py timer.py /app/
# non-root user
RUN adduser -D -H mald-backend
USER mald-backend
# launch backend
ENTRYPOINT ["gunicorn"]
# can change options if wish, must end with 'app:app' though
CMD ["-w", "1", "-k", "gevent", "-b", "0.0.0.0:4000", "--timeout", "120", "app:app"]
