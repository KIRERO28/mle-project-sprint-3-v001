# Самостоятельный запуск и проверка проекта

## Подготовка

Для полной проверки удобнее использовать учебную ВМ. Запустите её в
Практикуме и подключитесь по SSH. На Windows можно отдельно проверить
модель и FastAPI в PowerShell. Для этапов 2–4 на Windows нужен запущенный
Docker с поддержкой Linux-контейнеров.

Если в SSH уже настроен алиас `study-vm`, подключитесь командой:

```bash
ssh study-vm
```

Для отдельного SSH-конфига используйте `ssh -F "путь/к/ssh/config" study-vm`.
Замените алиас своим, если он называется иначе. Команды установки и
проверки выполняйте в SSH-терминале, а туннель к веб-интерфейсам
запускайте во втором терминале на компьютере.

Для чистой проверки склонируйте закрытый репозиторий в отдельную папку.
При запросе GitHub войдите под аккаунтом с доступом к репозиторию.

```bash
git clone --branch main --single-branch https://github.com/KIRERO28/mle-project-sprint-3-v001.git mle-sprint3-check
cd mle-sprint3-check
git status --short --branch
git log -1 --oneline
```

Для этапов 0 и 1 нужен Python 3.10. Проверьте его командой `python3.10 --version`
на ВМ или `py -3.10 --version` в PowerShell. Для этапов 2–4 проверьте
`docker info` и `docker compose version`. Если на ВМ доступ к Docker
настроен через `sudo`, используйте `sudo docker` в командах ниже.

Команды выполняются из корня репозитория. Пройдите этапы по порядку.
Проверять запуск в `venv`, в отдельном контейнере и в Compose нужно
поочерёдно, поскольку по умолчанию они используют один порт `8000`.
Если на ВМ уже работает предыдущая копия проекта, остановите её командой
`down` из раздела 3, запущенной из корня той копии. Команда сохраняет
тома с настройками Grafana и данными Prometheus.

## 0. Проверка артефакта модели

В `services/models/apartment-price-regressor-v4/` находится модель из MLflow
Registry `apartment-price-regressor`, версия 4, запуск `05-final`
(`a990b0088d0942b8ae2506af360a305e`).
SHA-256 файла `model.pkl` —
`6f7950109ca9256de3174517946cff159de1b9fe73a1b3fdd2a9502a3e6d63cd`.

Сверьте хеш перед запуском. На ВМ:

```bash
sha256sum services/models/apartment-price-regressor-v4/model.pkl
```

В PowerShell:

```powershell
Get-FileHash services/models/apartment-price-regressor-v4/model.pkl -Algorithm SHA256
```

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

Для проверки валидации отправьте запрос без признаков. В Bash:

```bash
curl -sS -i -H 'Content-Type: application/json' --data-binary '{"user_id":1,"features":{}}' http://127.0.0.1:8000/predict
```

В PowerShell:

```powershell
'{"user_id":1,"features":{}}' | curl.exe -sS -i -H 'Content-Type: application/json' --data-binary '@-' http://127.0.0.1:8000/predict
```

В заголовках должен быть статус `422`, а в JSON — список отсутствующих полей,
в том числе `features.total_area`. Перед этапом 2 остановите Uvicorn
сочетанием **Ctrl+C** в терминале, где он запущен.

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

Эту же проверку Prometheus можно выполнить в Bash на ВМ:

```bash
curl --fail-with-body --silent --show-error --get http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=up{job="ml-service"}'
```

В JSON ожидается `"status":"success"` и `"1"` в последнем элементе массива
`data.result[0].value`.

При первом запуске Grafana использует логин `admin` и пароль `admin`, если в
`.env` не задан другой пароль. Grafana предложит сменить пароль при входе.
Контейнеры публикуют порты на loopback-интерфейсе. Чтобы открыть интерфейсы
ВМ с компьютера, пробросьте их через SSH. Подставьте имя хоста из своего
SSH-конфига и при необходимости добавьте `-F` с путём к этому конфигу.

```bash
ssh -N -L 8000:127.0.0.1:8000 -L 9090:127.0.0.1:9090 -L 3000:127.0.0.1:3000 study-vm
```

Оставьте терминал с SSH-туннелем открытым и откройте адреса из таблицы
в браузере на компьютере. Если на компьютере занят локальный порт, замените
первое число в соответствующем аргументе `-L` и используйте его в браузере.

После проверки дашборда из этапа 4 сервисы можно остановить с сохранением
данных Prometheus и Grafana:

```bash
docker compose --env-file services/.env -f services/docker-compose.yaml down
```

## 4. Дашборд Grafana и симуляция нагрузки

Запустите Compose с пересборкой образа по инструкции этапа 3. Откройте
Grafana и выберите **Dashboards → New → Import**. Загрузите `dashboard.json` и
нажмите **Import**. Дашборд использует источник **Prometheus** с UID
`prometheus`, который Compose настраивает при запуске Grafana. Если дашборд
уже импортирован, откройте **Мониторинг оценки стоимости квартир** в списке
дашбордов.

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

В PowerShell:

```powershell
curl.exe --fail-with-body --silent --show-error http://127.0.0.1:8000/metrics |
  Select-String '^model_inference_(attempts_total|duration_seconds_count)'
```

Снимок дашборда после нагрузки находится в `dashboard.jpg`. Описание метрик
и панелей приведено в `Monitoring.md`.

## Итоговая сверка

| Что проверить | Ожидаемый результат |
| --- | --- |
| Артефакт модели | SHA-256 совпадает, скрипт печатает `Reference prediction: 7938888.94 RUB`. |
| FastAPI в `venv` | `/docs` открывается. Контрольный запрос даёт HTTP `200` и 7 938 888,94 ₽. Запрос без признаков даёт `422`. |
| Отдельный Docker-контейнер | Образ собирается, контейнер возвращает тот же прогноз. |
| Docker Compose | В `ps` работают три сервиса. Прогноз совпадает, `/metrics` отдаёт метрики, цель Prometheus — `UP`. |
| Grafana и нагрузка | Скрипт сообщает 96 ответов `200` и 24 ответа `422`. Все четыре панели показывают данные. Числа на панелях оцениваются по выборкам Prometheus и могут немного отличаться от сводки скрипта. |

### Если проверка не проходит

- **SSH возвращает `404`.** Проверьте, что ВМ запущена в Практикуме, и
  повторите подключение с адресом и SSH-настройками из учебного кабинета.
- **Порт занят.** Остановите предыдущий способ запуска. Если нужно
  сохранить его работающим, укажите другой порт Uvicorn или хоста Docker.
  Для Compose измените нужный порт в `services/.env` и используйте его
  в URL и SSH-пробросе.
- **Grafana открывается, но источник или панели ещё пусты.** На первом
  запуске дождитесь готовности источника **Prometheus** в Grafana, проверьте
  цель в **Targets** и отправьте нагрузку ещё раз. После двух опросов
  обновите дашборд с диапазоном **Last 5 minutes**.
- **Контейнер завершился при запуске.** Для отдельного контейнера откройте
  `docker container logs apartment-price-api`. Для Compose выполните
  `docker compose --env-file services/.env -f services/docker-compose.yaml logs --tail 80`.
