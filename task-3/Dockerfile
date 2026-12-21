FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY export.py .

ENV EXPORT_TABLE=shipments
ENV OUTPUT_DIR=/export

CMD ["python", "export.py"]
