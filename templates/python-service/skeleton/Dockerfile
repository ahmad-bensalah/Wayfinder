FROM python:3.12-slim
WORKDIR /srv
COPY app ./app
RUN useradd -u 10001 app
USER 10001
EXPOSE 8080
CMD ["python", "-m", "app.main"]
