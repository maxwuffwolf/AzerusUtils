import tkinter as tk
from tkinter import ttk
import threading
import time
import win32gui
import win32con
import win32api
from pynput import keyboard
import ctypes


class MinecraftAutoClicker:
    def __init__(self, root):
        self.root = root
        self.root.title("Minecraft AutoClicker")
        self.root.geometry("400x350")
        self.root.resizable(False, False)

        # Переменные состояния
        self.is_running = False
        self.minecraft_window = None
        self.click_interval = 0.1  # Интервал между кликами в секундах
        self.click_button = "left"  # left или right
        self.hotkey = "F6"

        # Создание GUI
        self.create_widgets()

        # Слушатель клавиатуры
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key_press)
        self.keyboard_listener.start()

        # Поток для кликов
        self.click_thread = None

    def create_widgets(self):
        # Заголовок
        title_label = tk.Label(
            self.root,
            text="Minecraft AutoClicker",
            font=("Arial", 16, "bold"),
            fg="#2E7D32"
        )
        title_label.pack(pady=10)

        # Фрейм для настроек
        settings_frame = ttk.LabelFrame(self.root, text="Настройки", padding=10)
        settings_frame.pack(padx=20, pady=10, fill="x")

        # CPS (Clicks Per Second)
        cps_frame = tk.Frame(settings_frame)
        cps_frame.pack(fill="x", pady=5)

        tk.Label(cps_frame, text="CPS (кликов/сек):").pack(side="left")
        self.cps_var = tk.StringVar(value="10")
        self.cps_spinbox = ttk.Spinbox(
            cps_frame,
            from_=1,
            to=100,
            textvariable=self.cps_var,
            width=10,
            command=self.update_interval
        )
        self.cps_spinbox.pack(side="right")

        # Кнопка мыши
        button_frame = tk.Frame(settings_frame)
        button_frame.pack(fill="x", pady=5)

        tk.Label(button_frame, text="Кнопка мыши:").pack(side="left")
        self.button_var = tk.StringVar(value="left")
        button_combo = ttk.Combobox(
            button_frame,
            textvariable=self.button_var,
            values=["left", "right"],
            state="readonly",
            width=10
        )
        button_combo.pack(side="right")
        button_combo.bind("<<ComboboxSelected>>", self.update_button)

        # Горячая клавиша
        hotkey_frame = tk.Frame(settings_frame)
        hotkey_frame.pack(fill="x", pady=5)

        tk.Label(hotkey_frame, text="Горячая клавиша:").pack(side="left")
        self.hotkey_var = tk.StringVar(value="F6")
        hotkey_combo = ttk.Combobox(
            hotkey_frame,
            textvariable=self.hotkey_var,
            values=["F6", "F7", "F8", "F9", "F10"],
            state="readonly",
            width=10
        )
        hotkey_combo.pack(side="right")
        hotkey_combo.bind("<<ComboboxSelected>>", self.update_hotkey)

        # Статус окна Minecraft
        status_frame = ttk.LabelFrame(self.root, text="Статус", padding=10)
        status_frame.pack(padx=20, pady=10, fill="x")

        self.window_status_label = tk.Label(
            status_frame,
            text="🔍 Поиск окна Minecraft...",
            font=("Arial", 10)
        )
        self.window_status_label.pack()

        self.click_status_label = tk.Label(
            status_frame,
            text="⏸ AutoClicker остановлен",
            font=("Arial", 10, "bold"),
            fg="#D32F2F"
        )
        self.click_status_label.pack(pady=5)

        # Кнопки управления
        button_frame = tk.Frame(self.root)
        button_frame.pack(pady=10)

        self.start_button = tk.Button(
            button_frame,
            text="▶ Запустить",
            command=self.toggle_clicker,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 12, "bold"),
            width=15,
            height=2
        )
        self.start_button.pack(side="left", padx=5)

        # Информация
        info_label = tk.Label(
            self.root,
            text=f"Нажмите {self.hotkey} для вкл/выкл автокликера",
            font=("Arial", 9),
            fg="#666"
        )
        info_label.pack(pady=5)

        # Обновление статуса окна
        self.update_window_status()

    def find_minecraft_window(self):
        """Поиск окна Minecraft"""

        def callback(hwnd, windows):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "Cristalix" in title:
                    windows.append((hwnd, title))
            return True

        windows = []
        win32gui.EnumWindows(callback, windows)
        return windows[0][0] if windows else None

    def update_window_status(self):
        """Обновление статуса окна Minecraft"""
        self.minecraft_window = self.find_minecraft_window()

        if self.minecraft_window:
            try:
                title = win32gui.GetWindowText(self.minecraft_window)
                self.window_status_label.config(
                    text=f"✅ Найдено: {title[:40]}...",
                    fg="#2E7D32"
                )
            except:
                self.window_status_label.config(
                    text="❌ Окно Minecraft не найдено",
                    fg="#D32F2F"
                )
        else:
            self.window_status_label.config(
                text="❌ Окно Minecraft не найдено",
                fg="#D32F2F"
            )

        # Повторная проверка каждые 2 секунды
        self.root.after(2000, self.update_window_status)

    def update_interval(self):
        """Обновление интервала кликов"""
        try:
            cps = float(self.cps_var.get())
            self.click_interval = 1.0 / cps
        except:
            pass

    def update_button(self, event=None):
        """Обновление кнопки мыши"""
        self.click_button = self.button_var.get()

    def update_hotkey(self, event=None):
        """Обновление горячей клавиши"""
        self.hotkey = self.hotkey_var.get()

    def send_click_to_window(self):
        """Отправка клика в окно Minecraft"""
        if not self.minecraft_window:
            return

        try:
            # Проверка существования окна
            if not win32gui.IsWindow(self.minecraft_window):
                self.minecraft_window = self.find_minecraft_window()
                return

            # Получение координат окна
            rect = win32gui.GetWindowRect(self.minecraft_window)
            x = (rect[0] + rect[2]) // 2
            y = (rect[1] + rect[3]) // 2

            # Определение типа клика
            if self.click_button == "left":
                down_msg = win32con.WM_LBUTTONDOWN
                up_msg = win32con.WM_LBUTTONUP
            else:
                down_msg = win32con.WM_RBUTTONDOWN
                up_msg = win32con.WM_RBUTTONUP

            # Отправка сообщений клика
            lParam = win32api.MAKELONG(x - rect[0], y - rect[1])
            win32gui.PostMessage(self.minecraft_window, down_msg, 0, lParam)
            time.sleep(0.01)
            win32gui.PostMessage(self.minecraft_window, up_msg, 0, lParam)

        except Exception as e:
            print(f"Ошибка клика: {e}")

    def click_loop(self):
        """Основной цикл кликов"""
        while self.is_running:
            self.send_click_to_window()
            time.sleep(self.click_interval)

    def toggle_clicker(self):
        """Переключение состояния автокликера"""
        if not self.minecraft_window:
            self.window_status_label.config(
                text="⚠ Сначала запустите Minecraft!",
                fg="#FF6F00"
            )
            return

        self.is_running = not self.is_running

        if self.is_running:
            self.update_interval()
            self.update_button()

            self.click_status_label.config(
                text="▶ AutoClicker работает",
                fg="#2E7D32"
            )
            self.start_button.config(
                text="⏸ Остановить",
                bg="#D32F2F"
            )

            # Запуск потока кликов
            self.click_thread = threading.Thread(target=self.click_loop, daemon=True)
            self.click_thread.start()
        else:
            self.click_status_label.config(
                text="⏸ AutoClicker остановлен",
                fg="#D32F2F"
            )
            self.start_button.config(
                text="▶ Запустить",
                bg="#4CAF50"
            )

    def on_key_press(self, key):
        """Обработка нажатий клавиш"""
        try:
            if hasattr(key, 'name'):
                key_name = key.name.upper()
            else:
                return

            if key_name == self.hotkey.upper():
                self.toggle_clicker()
        except:
            pass

    def on_closing(self):
        """Закрытие приложения"""
        self.is_running = False
        self.keyboard_listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = MinecraftAutoClicker(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()