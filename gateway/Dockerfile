FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY proto ./proto
COPY generate_proto.py .
COPY ola_gateway ./ola_gateway
RUN python generate_proto.py
EXPOSE 8765
CMD ["python", "-m", "ola_gateway"]
