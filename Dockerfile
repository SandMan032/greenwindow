FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY src src

ARG VERSION

COPY models/${VERSION} model

ENV PYTHONPATH="src" MODEL="model"

USER 1000

CMD [ "uvicorn", "greenwindow.service:app", "--host", "0.0.0.0", "--port", "8000" ]
