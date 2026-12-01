FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt patch_oscrypto.py ./
RUN pip install --no-cache-dir -r requirements.txt \
 && python patch_oscrypto.py \
 && python -c "import flask_ask_sdk.skill_adapter"
COPY app.py .
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "2", "app:app"]
