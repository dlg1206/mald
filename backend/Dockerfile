FROM python:3.12-slim AS file_handling
LABEL name="file-handling"

EXPOSE 4000

ADD requirements.txt .
RUN apt update -y
RUN python -m pip install -r requirements.txt

COPY . .
CMD ["python", "app.py" ]

