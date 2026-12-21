FROM python:3.14-slim
WORKDIR /app/game
COPY server.txt .
RUN pip install --no-cache-dir -r server.txt
COPY game/api ./api
EXPOSE 8000
CMD ["sh","-c","exec uvicorn api.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
