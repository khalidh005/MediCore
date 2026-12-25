FROM python:3.12-slim
WORKDIR /projet
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY scripts ./scripts
COPY db ./db
EXPOSE 5000
CMD ["python", "app/app.py"]
