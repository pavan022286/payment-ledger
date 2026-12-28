FROM python:3.12-slim
WORKDIR /app
#copies requirements first so that installed packages are cached between builds
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]