# Facet Color Tool

Кросс-платформенное GUI-приложение на **Python + Qt (PySide6)** для работы с OBJ/WRL/VRML и другими фасеточными форматами (при условии, что `trimesh` умеет их прочитать).

> Для 3D-визуализации через `pyqtgraph.opengl` также требуется `PyOpenGL` (добавлен в `requirements.txt`).

## Что умеет

- Открывать файлы `*.obj`, `*.wrl`, `*.vrml`, `*.ply`, `*.stl`.
- Для `*.wrl/*.vrml` добавлена поддержка **VRML 2.0** (`IndexedFaceSet`, `point`, `coordIndex`, `color`).
- Показывать 3D-сетку в окне с корректными цветами граней.
- Вращать/масштабировать/панорамировать модель мышью в 3D-виджете.
- После загрузки файла строить правую панель цветов из модели:
  - цвет отображается как реальный цветовой swatch;
  - рядом доступно поле ввода строки.
- Имеет панель управления с событиями:
  - `Запустить генератор`
  - `Запустить решение`
  - `Остановить решение`
- Имеет панель управления параллелепипедом:
  - чекбокс «Отрисовывать блок»;
  - задание бокса двумя точками `Point1(x,y,z)` и `Point2(x,y,z)`;
  - поле `SpaceStep` для ввода шага (число).
- По умолчанию блок = **AABB** загруженной геометрии.
- Под кнопки и блок сделана подписка (signals/slots), куда можно подключить бизнес-логику.

## Быстрый запуск (онлайн)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Если видите ошибку `ModuleNotFoundError: No module named 'OpenGL'`, значит не установился `PyOpenGL`; повторно выполните установку зависимостей из `requirements.txt`.

## Установка на ПК **без доступа в интернет**

Ниже — полный офлайн-сценарий.

### 1) На машине с интернетом подготовить wheel-пакеты

```bash
mkdir wheelhouse
python -m pip download -r requirements.txt -d wheelhouse
```

Если целевая машина отличается по ОС/архитектуре/версии Python, собирайте wheelhouse именно для её окружения.

### 2) Перенести на офлайн-ПК

Скопируйте:

- `app.py`
- `requirements.txt`
- папку `wheelhouse/`

любым способом (USB, локальная сеть и т.п.).

### 3) Установить зависимости офлайн

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --no-index --find-links=wheelhouse -r requirements.txt
```

### 4) Запустить

```bash
python app.py
```

## Управление в 3D окне

- ЛКМ + движение: вращение
- Колесо мыши: зум
- Средняя кнопка/Shift+ЛКМ (зависит от платформы): панорамирование

## Где подключать вашу логику

В `MainWindow`:

- `on_generator_requested(self, mapping)`
- `on_solve_requested(self, mapping)`
- `on_stop_requested(self)`
- `on_block_options_changed(self, payload)`

`mapping` — словарь вида:

```python
{
  (R, G, B, A): "строка из поля ввода",
  ...
}
```

`payload` для блока:

```python
{
  "enabled": True or False,
  "point_1": (x1, y1, z1),
  "point_2": (x2, y2, z2),
  "space_step": float
}
```
