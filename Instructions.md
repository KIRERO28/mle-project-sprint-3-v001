# Инструкции по запуску микросервиса

Выполняйте команды из корня репозитория.

## 0. Проверка артефакта модели

В `services/models/apartment-price-regressor-v4/` находится модель из MLflow
Registry `apartment-price-regressor`, версия 4, запуск `05-final`
(`a990b0088d0942b8ae2506af360a305e`).
SHA-256 файла `model.pkl` —
`6f7950109ca9256de3174517946cff159de1b9fe73a1b3fdd2a9502a3e6d63cd`.

Создайте отдельное окружение Python 3.10 и установите зависимости артефакта.

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install -r services/models/apartment-price-regressor-v4/requirements.txt
.venv/bin/python -I verify_model.py
```

Для Windows PowerShell используйте команды ниже. Если Python 3.10 установлен
без Python Launcher, вызовите его `python.exe` для создания окружения.

```powershell
py -3.10 -m venv .venv
.venv/Scripts/python.exe -m pip install -r services/models/apartment-price-regressor-v4/requirements.txt
.venv/Scripts/python.exe -I verify_model.py
```

Проверка берёт первую строку из сохранённого входного примера MLflow. Ожидаемый
прогноз — 7 938 888,94 ₽. Для прогнозирования достаточно локального артефакта.

## 1. FastAPI-микросервис в виртуальном окружении

Запустите сервис из корня репозитория. Модель версии 4 загружается при старте
из `services/models/apartment-price-regressor-v4/`.

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install -r services/requirements.txt
.venv/bin/python -m uvicorn ml_service.main:app --app-dir services --host 127.0.0.1 --port 8000
```

Для Windows PowerShell используйте команды ниже. Если Python 3.10 установлен
без Python Launcher, вызовите его `python.exe` для создания окружения.

```powershell
py -3.10 -m venv .venv
.venv/Scripts/python.exe -m pip install -r services/requirements.txt
.venv/Scripts/python.exe -m uvicorn ml_service.main:app --app-dir services --host 127.0.0.1 --port 8000
```

Swagger доступен по адресу [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
Откройте `POST /predict`, нажмите **Try it out**, затем **Execute**.

### Пример curl-запроса к микросервису

Выполните в другом терминале из корня репозитория.

```bash
curl --fail-with-body -H 'Content-Type: application/json' --data-binary '@services/ml_service/predict_example.json' http://127.0.0.1:8000/predict
```

В Windows PowerShell используйте ту же команду с `curl.exe`.

```json
{"user_id":1,"prediction":7938888.938197468}
```

`prediction` — оценка стоимости в рублях. `user_id` принимает целое число
или непустую строку. Передайте все 15 исходных признаков в объекте `features`.
При ошибке входных данных API возвращает HTTP `422` с указанием поля и причины.

## 2. FastAPI-микросервис в отдельном Docker-контейнере

Убедитесь, что Docker запущен, и выполните команды из корня репозитория.

```bash
docker image build --file services/Dockerfile_ml_service --tag apartment-price-api:v4 services
docker container run --detach --name apartment-price-api --env-file services/.env --publish 127.0.0.1:8000:8000 apartment-price-api:v4
docker container logs apartment-price-api
```

Дождитесь сообщения `Application startup complete`. Контейнер слушает порт
`8000`. Если этот порт на хосте занят, замените первое число после адреса
`127.0.0.1` в параметре `--publish` и используйте выбранный порт в запросе.

```bash
curl --fail-with-body -H 'Content-Type: application/json' --data-binary '@services/ml_service/predict_example.json' http://127.0.0.1:8000/predict
```

В Windows PowerShell используйте `curl.exe`. Ожидается HTTP `200` с
ответом `{"user_id":1,"prediction":7938888.938197468}`. Swagger доступен по
адресу [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
На учебной ВМ с доступом к Docker через `sudo` добавьте его перед командами
`docker` и отправляйте контрольный запрос с самой ВМ.

Остановите и удалите проверочный контейнер, чтобы освободить имя и порт.

```bash
docker container stop apartment-price-api
docker container rm apartment-price-api
```

## 3. FastAPI, Prometheus и Grafana через Docker Compose

В корне репозитория проверьте конфигурацию и запустите три сервиса.

```bash
docker compose --env-file services/.env -f services/docker-compose.yaml config --quiet
docker compose --env-file services/.env -f services/docker-compose.yaml up --detach --build
docker compose --env-file services/.env -f services/docker-compose.yaml ps
```

Если на ВМ Docker доступен через `sudo`, добавьте его перед командами `docker`.
Порты на хосте задаются в `services/.env`. Перед запуском освободите порт
FastAPI, если на нём остался контейнер из этапа 2.

С настройками по умолчанию адреса на хосте такие.

| Сервис | Адрес |
| --- | --- |
| FastAPI и Swagger | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Экспортер FastAPI | [http://127.0.0.1:8000/metrics](http://127.0.0.1:8000/metrics) |
| Цели Prometheus | [http://127.0.0.1:9090/targets](http://127.0.0.1:9090/targets) |
| Grafana | [http://127.0.0.1:3000](http://127.0.0.1:3000) |

Выполните контрольный запрос с хоста. Он должен вернуть
`{"user_id":1,"prediction":7938888.938197468}`.

```bash
curl --fail-with-body -H 'Content-Type: application/json' --data-binary '@services/ml_service/predict_example.json' http://127.0.0.1:8000/predict
curl --fail-with-body http://127.0.0.1:8000/metrics
```

Для PowerShell используйте `curl.exe`. После запроса найдите в выдаче
`http_requests_total` с обработчиком `/predict`. Prometheus опрашивает API
каждые 5 секунд. На странице **Targets** цель `ml-service:8000` должна перейти
в состояние `UP`. В Grafana откройте **Explore**, выберите источник
**Prometheus** и выполните `up{job="ml-service"}`. Ожидается значение `1`.

При первом запуске Grafana использует логин `admin` и пароль `admin`, если в
`.env` не задан другой пароль. Grafana предложит сменить пароль при входе.
Контейнеры публикуют порты на loopback-интерфейсе. Чтобы открыть интерфейсы
ВМ с компьютера, пробросьте их через SSH. Подставьте имя хоста из своего
SSH-конфига и при необходимости добавьте `-F` с путём к этому конфигу.

```bash
ssh -N -L 8000:127.0.0.1:8000 -L 9090:127.0.0.1:9090 -L 3000:127.0.0.1:3000 study-vm
```

Остановить сервисы с сохранением данных Prometheus и Grafana можно командой:

```bash
docker compose --env-file services/.env -f services/docker-compose.yaml down
```

## 4. Дашборд Grafana и симуляция нагрузки

Запустите Compose с пересборкой образа по инструкции этапа 3. Откройте
Grafana и выберите **Dashboards → New → Import**. Загрузите `dashboard.json` и
нажмите **Import**. Дашборд использует источник **Prometheus** с UID
`prometheus`, который Compose настраивает при запуске Grafana.

В отдельном терминале на хосте выполните из корня репозитория:

```bash
python3 simulate_load.py --requests 120 --interval 0.25
```

Скрипту достаточно стандартной библиотеки Python. Он отправляет запросы к
`http://127.0.0.1:8000/predict` и выводит число ответов по HTTP-статусам.
Каждый пятый запрос отправляется без обязательного поля `total_area`.
Для 120 запросов ожидается 96 ответов `200` и 24 ответа `422`.
Если порт или адрес отличаются, передайте полный URL через `--url`.
В Windows можно запустить скрипт командой `py -3.10 simulate_load.py`.

На дашборде оставьте период **Last 5 minutes**. После появления нагрузки и
как минимум двух опросов Prometheus должны обновиться график трафика,
счётчик успешных прогнозов, столбцы `2xx` и `4xx` и график p50/p95
инференса. Проверьте два показателя модели через `/metrics`:

```bash
curl --fail-with-body --silent --show-error http://127.0.0.1:8000/metrics | grep -E '^model_inference_(attempts_total|duration_seconds_count)'
```

Снимок дашборда после нагрузки находится в `dashboard.jpg`. Описание метрик
и панелей приведено в `Monitoring.md`.
