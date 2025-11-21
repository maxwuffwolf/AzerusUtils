"""
core/clicker.py

Логика автокликера: поиск окна, посыл кликов, управление состоянием и горячими клавишами.
"""
from typing import Optional
import threading
import time
import logging

# Пакеты win32 доступны в Windows через pywin32
import win32gui
import win32con
import win32api

from pynput import keyboard

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class AutoClicker:
    """
    Класс, инкапсулирующий логику автокликера.
    Он не зависит от GUI — GUI будет связываться с ним и обновлять настройки.
    """

    def __init__(
        self,
        click_interval: float = 0.1,
        click_button: str = "left",
        hotkey: str = "F6",
        window_name: str = "Cristalix",
        start_listener: bool = True,
    ):
        self.is_running: bool = False
        self.minecraft_window: Optional[int] = None
        self.click_interval: float = click_interval
        self.click_button: str = click_button  # "left" или "right"
        self.hotkey: str = hotkey
        self.window_name: str = window_name

        self._click_thread: Optional[threading.Thread] = None
        self._keyboard_listener: Optional[keyboard.Listener] = None

        if start_listener:
            self.start_listener()

    # --- Window search / helpers ---
    def _enum_windows_callback(self, hwnd, windows):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if self.window_name in title:
                windows.append((hwnd, title))
        return True

    def find_window(self) -> Optional[int]:
        """Найти первое окно, в заголовке которого встречается window_name"""
        windows = []
        try:
            win32gui.EnumWindows(self._enum_windows_callback, windows)
            if windows:
                return windows[0][0]
        except Exception as e:
            logger.debug("Ошибка при поиске окон: %s", e)
        return None

    def update_window(self) -> Optional[int]:
        """Обновить self.minecraft_window и вернуть его"""
        self.minecraft_window = self.find_window()
        return self.minecraft_window

    # --- Clicking ---
    def send_click_to_window(self) -> None:
        """Послать один клик в центр окна (если окно найдено)."""
        if not self.minecraft_window:
            return

        try:
            if not win32gui.IsWindow(self.minecraft_window):
                # окно могло закрыться/измениться
                self.minecraft_window = self.find_window()
                return

            rect = win32gui.GetWindowRect(self.minecraft_window)
            x = (rect[0] + rect[2]) // 2
            y = (rect[1] + rect[3]) // 2

            if self.click_button == "left":
                down_msg = win32con.WM_LBUTTONDOWN
                up_msg = win32con.WM_LBUTTONUP
            else:
                down_msg = win32con.WM_RBUTTONDOWN
                up_msg = win32con.WM_RBUTTONUP

            lParam = win32api.MAKELONG(x - rect[0], y - rect[1])
            win32gui.PostMessage(self.minecraft_window, down_msg, 0, lParam)
            # небольшая пауза между down и up (псевдо-клик)
            time.sleep(0.01)
            win32gui.PostMessage(self.minecraft_window, up_msg, 0, lParam)

        except Exception as e:
            logger.exception("Ошибка при отправке клика: %s", e)

    def _click_loop(self) -> None:
        while self.is_running:
            self.send_click_to_window()
            # Спим интервал между кликами
            time.sleep(self.click_interval)

    # --- Control API ---
    def start(self) -> None:
        """Запустить цикл кликов в отдельном потоке."""
        if self.is_running:
            return
        if not self.minecraft_window:
            # попробуем найти окно перед стартом
            self.update_window()
            if not self.minecraft_window:
                logger.info("Окно не найдено. Автокликер не запущен.")
                return

        self.is_running = True
        self._click_thread = threading.Thread(target=self._click_loop, daemon=True)
        self._click_thread.start()
        logger.info("AutoClicker started.")

    def stop(self) -> None:
        """Остановить цикл кликов."""
        if not self.is_running:
            return
        self.is_running = False
        logger.info("AutoClicker stopped.")

    def toggle(self) -> None:
        """Переключить состояние автокликера."""
        if self.is_running:
            self.stop()
        else:
            self.start()

    def set_interval(self, interval_seconds: float) -> None:
        """Установить интервал между кликами в секундах."""
        if interval_seconds <= 0:
            return
        self.click_interval = interval_seconds
        logger.debug("Интервал кликов установлен: %s", interval_seconds)

    def set_cps(self, cps: float) -> None:
        """Установить кликов в секунду; конвертируем в интервал."""
        try:
            cps_value = float(cps)
            if cps_value <= 0:
                return
            self.set_interval(1.0 / cps_value)
        except Exception:
            logger.debug("Неверный CPS: %s", cps)

    def set_button(self, button: str) -> None:
        if button in ("left", "right"):
            self.click_button = button

    def set_hotkey(self, hotkey: str) -> None:
        self.hotkey = hotkey

    # --- Keyboard listener (hotkey) ---
    def _on_key_press(self, key) -> None:
        """Обработчик pynput: простой сравнение имени клавиши."""
        try:
            key_name = None
            # pynput имеет атрибут name для некоторых клавиш
            if hasattr(key, "name"):
                key_name = key.name
            else:
                # для букв/символов
                key_name = str(key).replace("'", "").upper()

            if key_name and key_name.upper() == self.hotkey.upper():
                self.toggle()
        except Exception:
            pass

    def start_listener(self) -> None:
        """Запустить фоновый слушатель клавиатуры (hotkey)."""
        if self._keyboard_listener is not None:
            return
        self._keyboard_listener = keyboard.Listener(on_press=self._on_key_press)
        self._keyboard_listener.start()
        logger.debug("Keyboard listener started for hotkey: %s", self.hotkey)

    def stop_listener(self) -> None:
        if self._keyboard_listener:
            try:
                self._keyboard_listener.stop()
            except Exception:
                pass
            self._keyboard_listener = None

    def shutdown(self) -> None:
        """Остановить всё (для корректного выхода приложения)."""
        self.stop()
        self.stop_listener()