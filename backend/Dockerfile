FROM python:3.12-slim AS file_handling
LABEL name="file-handling"

WORKDIR /app

EXPOSE 4000

COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends \
	build-essential \
	&& pip install --no-cache-dir -r requirements.txt \
	&& apt-get remove -y build-essential \
	&& apt-get autoremove -y && apt-get clean

COPY . .
CMD ["python", "app.py" ]
