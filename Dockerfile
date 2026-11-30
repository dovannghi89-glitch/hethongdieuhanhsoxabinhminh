FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY agency_templates ./agency_templates
COPY excel_v3 ./excel_v3
COPY MAU_EXCEL_BINH_MINH_52_TUAN.xlsx ./MAU_EXCEL_BINH_MINH_52_TUAN.xlsx
EXPOSE 8000
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
