"""
core/weapon_swap.py

Модуль автоматического подбора оружия при выбивании из рук.
Отслеживает лог-файл игры и выполняет последовательность действий для возврата оружия.
"""
import os
import time
import threading
import logging
from typing import Optional, List, Tuple
from pathlib import Path
import win32api
import win32con
import cv2
import numpy as np
import pyautogui
from pynput.keyboard import Controller, Key

logger = logging.getLogger(__name__)


class WeaponSwapModule:
    """
    Модуль для автоматического возврата оружия при выбивании из рук.
    """

    def __init__(self, clicker_instance=None):
        self.enabled: bool = False
        self.is_processing: bool = False

        # Путь к лог-файлу (динамический, основанный на домашней папке пользователя)
        user_home = Path.home()
        self.log_file_path: str = str(user_home / ".cristalix" / "updates" / "Minigames" / "logs" / "latest.log")
        self.last_log_position: int = 0

        # Настройки пользователя
        self.hotbar_slot: int = 1  # Слот хотбара (1-9)
        self.inventory_bind: str = "e"  # Клавиша открытия инвентаря

        # Пути к ассетам оружия
        self.weapon_assets: List[str] = []
        self.assets_dir: Path = Path("assets")
        self.assets_dir.mkdir(exist_ok=True)

        # ROI для инвентаря (будет определяться автоматически или задаваться)
        self.inventory_roi: Optional[Tuple[int, int, int, int]] = None

        # Ссылка на автокликер
        self.clicker = clicker_instance

        # Поток мониторинга лога
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_monitoring = threading.Event()

        # Keyboard controller
        self.keyboard = Controller()

        # Триггерное сообщение
        self.trigger_message: str = "У вас выбили оружие из рук!"

        # Пороговое значение для сопоставления изображений
        self.match_threshold: float = 0.7

        logger.info("WeaponSwapModule инициализирован")
        logger.info(f"Домашняя папка пользователя: {user_home}")
        logger.info(f"Путь к лог-файлу: {self.log_file_path}")
        logger.info(f"Триггерное сообщение: '{self.trigger_message}'")

    def load_weapon_assets(self) -> None:
        """Загрузить все PNG-файлы из папки assets как ассеты оружия."""
        self.weapon_assets = []
        if self.assets_dir.exists():
            for file in self.assets_dir.glob("*.png"):
                self.weapon_assets.append(str(file))
                logger.debug(f"Загружен ассет: {file.name}")
        else:
            logger.warning(f"Папка assets не существует: {self.assets_dir}")

        logger.info(f"Загружено {len(self.weapon_assets)} ассетов оружия")
        if len(self.weapon_assets) == 0:
            logger.warning("⚠️ Нет ассетов оружия! Добавьте PNG файлы в папку assets")

    def set_hotbar_slot(self, slot: int) -> None:
        """Установить номер слота хотбара (1-9)."""
        if 1 <= slot <= 9:
            self.hotbar_slot = slot
            logger.info(f"Hotbar slot установлен: {slot}")
        else:
            logger.warning(f"Некорректный hotbar slot: {slot}")

    def set_inventory_bind(self, bind: str) -> None:
        """Установить клавишу открытия инвентаря."""
        self.inventory_bind = bind.lower()
        logger.info(f"Inventory bind установлен: '{bind}'")

    def set_inventory_roi(self, x: int, y: int, width: int, height: int) -> None:
        """Установить область интереса (ROI) для инвентаря."""
        self.inventory_roi = (x, y, width, height)
        logger.info(f"Inventory ROI установлен: X={x}, Y={y}, W={width}, H={height}")

    def start(self) -> None:
        """Запустить мониторинг лог-файла."""
        if self.enabled:
            logger.warning("Модуль уже запущен")
            return

        logger.info("=" * 60)
        logger.info("ЗАПУСК МОДУЛЯ WEAPONSWAP")
        logger.info("=" * 60)

        # Проверка существования лог-файла
        if not os.path.exists(self.log_file_path):
            logger.error(f"❌ Лог-файл не найден: {self.log_file_path}")
            logger.error("Убедитесь, что:")
            logger.error("  1. Minecraft (Cristalix) запущен")
            logger.error("  2. Вы находитесь на сервере/в игре")
            logger.error("  3. Путь к папке .cristalix корректен")
            logger.error(f"  4. Папка существует: {Path(self.log_file_path).parent}")

            # Попытаться найти альтернативный путь
            self._try_find_log_file()
            return
        else:
            logger.info(f"✅ Лог-файл найден: {self.log_file_path}")
            # Показать размер файла и последние строки для проверки
            try:
                file_size = os.path.getsize(self.log_file_path)
                logger.info(f"   Размер файла: {file_size} байт")

                with open(self.log_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()
                    if lines:
                        logger.info(f"   Всего строк в файле: {len(lines)}")
                        logger.info("   Последние 3 строки:")
                        for line in lines[-3:]:
                            logger.info(f"     {line.strip()}")
            except Exception as e:
                logger.warning(f"   Не удалось прочитать файл: {e}")

        self.enabled = True
        self._stop_monitoring.clear()

        # Инициализировать позицию в логе (начать с конца файла)
        try:
            with open(self.log_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                f.seek(0, 2)  # Перейти в конец файла
                self.last_log_position = f.tell()
                logger.info(f"Начальная позиция в лог-файле: {self.last_log_position} байт")
        except Exception as e:
            logger.error(f"❌ Ошибка при инициализации позиции лога: {e}")
            self.enabled = False
            return

        # Загрузить ассеты
        self.load_weapon_assets()

        # Вывести текущие настройки
        logger.info(f"Настройки модуля:")
        logger.info(f"  - Hotbar slot: {self.hotbar_slot}")
        logger.info(f"  - Inventory bind: '{self.inventory_bind}'")
        logger.info(f"  - ROI: {self.inventory_roi}")
        logger.info(f"  - Match threshold: {self.match_threshold}")
        logger.info(f"  - Триггер: '{self.trigger_message}'")
        logger.info(f"  - Clicker instance: {self.clicker}")

        # Запустить поток мониторинга
        self._monitor_thread = threading.Thread(target=self._monitor_log, daemon=True)
        self._monitor_thread.start()
        logger.info("✅ Поток мониторинга лога запущен")
        logger.info("🔍 Ожидание триггерного сообщения в логе...")
        logger.info("=" * 60)

    def _try_find_log_file(self) -> None:
        """Попытаться найти лог-файл в альтернативных местах."""
        logger.info("🔍 Поиск лог-файла в альтернативных местах...")

        user_home = Path.home()
        possible_paths = [
            user_home / ".cristalix" / "updates" / "Minigames" / "logs" / "latest.log",
            user_home / ".cristalix" / "updates" / "Minigames" / "log" / "latest.log",
            user_home / ".cristalix" / "updates" / "minigames" / "logs" / "latest.log",
            user_home / ".cristalix" / "Minigames" / "logs" / "latest.log",
            user_home / "AppData" / "Roaming" / ".cristalix" / "updates" / "Minigames" / "logs" / "latest.log",
        ]

        for path in possible_paths:
            logger.info(f"  Проверка: {path}")
            if path.exists():
                logger.info(f"  ✅ Найден! Обновление пути...")
                self.log_file_path = str(path)
                self.start()  # Перезапустить с новым путём
                return

        logger.error("❌ Лог-файл не найден ни в одном из стандартных мест")
        logger.error("Возможные решения:")
        logger.error("  1. Запустите Cristalix и зайдите на сервер")
        logger.error("  2. Вручную найдите файл latest.log и сообщите путь")

    def stop(self) -> None:
        """Остановить мониторинг лог-файла."""
        if not self.enabled:
            logger.warning("Модуль уже остановлен")
            return

        logger.info("=" * 60)
        logger.info("ОСТАНОВКА МОДУЛЯ WEAPONSWAP")
        logger.info("=" * 60)

        self.enabled = False
        self._stop_monitoring.set()

        # Подождать завершения потока
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2.0)
            logger.info("Поток мониторинга остановлен")

        logger.info("✅ WeaponSwap модуль остановлен")

    def _monitor_log(self) -> None:
        """Поток мониторинга лог-файла на наличие триггерного сообщения."""
        logger.info(">>> Поток мониторинга начал работу")

        loop_count = 0
        last_report_time = time.time()

        while not self._stop_monitoring.is_set():
            try:
                loop_count += 1

                # Каждые 30 секунд выводим статус
                current_time = time.time()
                if current_time - last_report_time >= 30:
                    logger.info(f"📊 Статус мониторинга: активен (проверок: {loop_count})")
                    logger.info(f"   Позиция в файле: {self.last_log_position} байт")
                    last_report_time = current_time

                if not os.path.exists(self.log_file_path):
                    logger.warning(f"⚠️ Лог-файл исчез: {self.log_file_path}")
                    time.sleep(1)
                    continue

                with open(self.log_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    # Получить размер файла
                    f.seek(0, 2)
                    file_size = f.tell()

                    # Проверить, был ли файл пересоздан (размер меньше последней позиции)
                    if file_size < self.last_log_position:
                        logger.info(f"🔄 Лог-файл был пересоздан (старый размер: {self.last_log_position}, новый: {file_size})")
                        self.last_log_position = 0

                    # Перейти к последней прочитанной позиции
                    f.seek(self.last_log_position)
                    new_lines = f.readlines()
                    self.last_log_position = f.tell()

                    # Если есть новые строки, выводим их
                    if new_lines:
                        logger.debug(f"📝 Прочитано {len(new_lines)} новых строк из лога")

                        for i, line in enumerate(new_lines, 1):
                            line_stripped = line.strip()

                            # Выводим все новые строки для отладки
                            logger.debug(f"  Строка {i}: {line_stripped[:100]}")

                            # Проверяем на триггер
                            if self.trigger_message in line:
                                logger.info("=" * 60)
                                logger.info("🎯 ТРИГГЕР ОБНАРУЖЕН!")
                                logger.info(f"Строка: {line_stripped}")
                                logger.info("=" * 60)

                                # Запустить обработку в отдельном потоке чтобы не блокировать мониторинг
                                handler_thread = threading.Thread(
                                    target=self._handle_weapon_dropped,
                                    daemon=True
                                )
                                handler_thread.start()
                                logger.info("Поток обработки запущен")
                                break

                            # Также ищем любые упоминания слов из триггера для отладки
                            if "оружие" in line.lower() or "выбили" in line.lower() or "рук" in line.lower():
                                logger.debug(f"⚠️ Найдено похожее сообщение: {line_stripped}")

                time.sleep(0.1)  # Проверять каждые 100мс

            except Exception as e:
                logger.error(f"❌ Ошибка в цикле мониторинга лога: {e}", exc_info=True)
                time.sleep(1)

        logger.info(">>> Поток мониторинга завершил работу")

    def _handle_weapon_dropped(self) -> None:
        """Обработать событие выбивания оружия."""
        logger.info(f"🔵 _handle_weapon_dropped вызван, is_processing={self.is_processing}")

        if self.is_processing:
            logger.warning("⚠️ Уже выполняется обработка, пропуск...")
            return

        self.is_processing = True
        logger.info("=" * 60)
        logger.info("НАЧАЛО ОБРАБОТКИ ВЫБИВАНИЯ ОРУЖИЯ")
        logger.info("=" * 60)

        try:
            # Шаг 1: Отключить автокликер
            logger.info("Шаг 1/7: Проверка автокликера")
            if self.clicker and self.clicker.is_running:
                logger.info("  ⏸ Остановка автокликера")
                self.clicker.stop()
                logger.info("  ✅ Автокликер остановлен")

            time.sleep(0.05)  # Минимальная пауза

            # Шаг 2: Открыть инвентарь
            logger.info(f"Шаг 2/7: Открытие инвентаря (клавиша: '{self.inventory_bind}')")
            self._press_key(self.inventory_bind)
            logger.info("  ✅ Клавиша нажата")

            time.sleep(0.25)  # Уменьшено с 0.5 до 0.25

            # Шаг 2.5: Отвести курсор в сторону
            logger.info("Шаг 2.5/7: Отведение курсора от ROI области")
            screen_width, screen_height = pyautogui.size()
            safe_x = screen_width // 4
            safe_y = screen_height // 2

            pyautogui.moveTo(safe_x, safe_y, duration=0.05)  # Уменьшено с 0.1 до 0.05
            logger.info(f"  ✅ Курсор отведён: ({safe_x}, {safe_y})")

            time.sleep(0.05)  # Минимальная пауза

            # Шаг 3: Сканировать инвентарь
            logger.info("Шаг 3/7: Сканирование инвентаря")
            logger.info(f"  Ассетов: {len(self.weapon_assets)}, ROI: {self.inventory_roi}")

            if len(self.weapon_assets) == 0:
                logger.error("  ❌ Нет ассетов для поиска!")
            else:
                weapon_position = self._scan_inventory_for_weapon()
                logger.info(f"  Результат: {weapon_position}")

                if weapon_position:
                    # Шаг 4-5: Переместить оружие в хотбар
                    logger.info(f"Шаг 4-5/7: Перемещение оружия в слот {self.hotbar_slot}")
                    self._move_weapon_to_hotbar(weapon_position)
                    logger.info("  ✅ Оружие перемещено")
                    time.sleep(0.05)  # Минимальная пауза
                else:
                    logger.warning("  ⚠️ Оружие не найдено в инвентаре")

            # Шаг 6: Закрыть инвентарь
            logger.info(f"Шаг 6/7: Закрытие инвентаря")
            self._press_key(self.inventory_bind)
            logger.info("  ✅ Инвентарь закрыт")

            time.sleep(0.1)  # Уменьшено с 0.2 до 0.1

            # Шаг 7: Включить автокликер обратно
            logger.info("Шаг 7/7: Возобновление автокликера")
            if self.clicker and not self.clicker.is_running:
                logger.info("  ▶ Запуск автокликера")
                self.clicker.start()
                logger.info("  ✅ Автокликер запущен")

            logger.info("=" * 60)
            logger.info("✅ ОБРАБОТКА ЗАВЕРШЕНА УСПЕШНО")
            logger.info("=" * 60)

        except Exception as e:
            logger.error("=" * 60)
            logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА: {e}", exc_info=True)
            logger.error("=" * 60)

        finally:
            self.is_processing = False

    def _press_key(self, key: str) -> None:
        """Нажать клавишу используя Windows API."""
        try:
            import win32api
            import win32con

            # Карта клавиш
            vk_codes = {
                'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45, 'f': 0x46,
                'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A, 'k': 0x4B, 'l': 0x4C,
                'm': 0x4D, 'n': 0x4E, 'o': 0x4F, 'p': 0x50, 'q': 0x51, 'r': 0x52,
                's': 0x53, 't': 0x54, 'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58,
                'y': 0x59, 'z': 0x5A,
                '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
                '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
            }

            key_lower = key.lower()

            if key_lower not in vk_codes:
                logger.error(f"  ❌ Неизвестная клавиша: '{key}'")
                return

            vk_code = vk_codes[key_lower]

            # Быстрое нажатие
            win32api.keybd_event(vk_code, 0, 0, 0)
            time.sleep(0.03)  # Уменьшено с 0.05 до 0.03
            win32api.keybd_event(vk_code, 0, win32con.KEYEVENTF_KEYUP, 0)

        except Exception as e:
            logger.error(f"  ❌ Ошибка при нажатии '{key}': {e}")
            raise

    def _scan_inventory_for_weapon(self) -> Optional[Tuple[int, int]]:
        """
        Сканировать инвентарь на наличие оружия.
        Возвращает координаты центра слота, где найдено оружие.
        """
        if not self.weapon_assets:
            logger.warning("  ⚠️ Нет загруженных ассетов оружия")
            return None

        try:
            # Быстрый скриншот
            screenshot = pyautogui.screenshot()
            screenshot = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

            # Если ROI задан, использовать его
            if self.inventory_roi:
                x, y, w, h = self.inventory_roi
                logger.debug(f"  📐 ROI: X={x}, Y={y}, W={w}, H={h}")

                # Проверка валидности ROI
                screen_h, screen_w = screenshot.shape[:2]
                if x < 0 or y < 0 or x + w > screen_w or y + h > screen_h:
                    logger.error(f"  ❌ ROI выходит за пределы экрана!")
                    return None

                inventory_region = screenshot[y:y + h, x:x + w]
                offset_x, offset_y = x, y
            else:
                logger.warning("  ⚠️ ROI не установлен")
                inventory_region = screenshot
                offset_x, offset_y = 0, 0

            # Быстрый поиск по всем ассетам
            for idx, asset_path in enumerate(self.weapon_assets, 1):
                logger.debug(f"  🔍 Ассет {idx}/{len(self.weapon_assets)}: {Path(asset_path).name}")

                template = cv2.imread(asset_path)
                if template is None:
                    continue

                # Проверка размеров
                if template.shape[0] > inventory_region.shape[0] or template.shape[1] > inventory_region.shape[1]:
                    logger.warning(f"    ⚠️ Шаблон больше региона, пропуск")
                    continue

                # Быстрое сопоставление
                result = cv2.matchTemplate(inventory_region, template, cv2.TM_CCOEFF_NORMED)
                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

                logger.debug(f"    📊 Уверенность: {max_val:.4f}")

                if max_val >= self.match_threshold:
                    h, w = template.shape[:2]
                    center_x = max_loc[0] + w // 2 + offset_x
                    center_y = max_loc[1] + h // 2 + offset_y

                    logger.info(f"  ✅ Найдено: {os.path.basename(asset_path)} ({max_val:.4f})")
                    return (center_x, center_y)

            logger.warning("  ⚠️ Оружие не найдено")
            return None

        except Exception as e:
            logger.error(f"  ❌ Ошибка при сканировании: {e}", exc_info=True)
            return None

    def _move_weapon_to_hotbar(self, weapon_pos: Tuple[int, int]) -> None:
        """Переместить оружие из позиции weapon_pos в слот хотбара."""
        try:
            logger.debug(f"  🖱 Перемещение курсора: {weapon_pos}")

            # Быстрое перемещение курсора
            pyautogui.moveTo(weapon_pos[0], weapon_pos[1], duration=0.05)  # Уменьшено с 0.1

            time.sleep(0.03)  # Минимальная пауза

            # Нажать клавишу хотбара
            logger.debug(f"  ⌨️ Нажатие слота: {self.hotbar_slot}")
            self._press_key(str(self.hotbar_slot))

            logger.debug("  ✅ Операция завершена")

        except Exception as e:
            logger.error(f"  ❌ Ошибка: {e}", exc_info=True)
            raise

    def shutdown(self) -> None:
        """Полная остановка модуля."""
        logger.info("🔌 Shutdown вызван для WeaponSwap модуля")
        self.stop()