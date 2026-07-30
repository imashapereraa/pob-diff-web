FROM python:3.14-alpine

RUN python3 -m venv /venv

WORKDIR /service
COPY pyproject.toml README.md ./
COPY src ./src
RUN /venv/bin/pip install --no-cache-dir .

RUN addgroup -S calcservice \
	&& adduser -S -G calcservice calcservice \
	&& chown -R calcservice:calcservice /service

ENV PATH="/venv/bin:${PATH}" \
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1

USER calcservice
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "pob_calc_service.main:app", "--host", "0.0.0.0", "--port", "8000"]