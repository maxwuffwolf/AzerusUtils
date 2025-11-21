"""
core/gui.py

GUI-обёртка над AutoClicker. Здесь находится весь tkinter-код.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional
import shutil
from pathlib import Path
import logging

import win32gui

from core.clicker import AutoClicker
from core.weapon_swap import WeaponSwapModule
from core.config import ConfigManager

logger = logging.getLogger(__name__)


class AutoClickerApp:
    """
    GUI-приложение, которое хранит экземпляр AutoClicker и связывает виджеты с его настройками.
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("AzerusUtils - Minecraft AutoClicker")
        self.root.geometry("500x650")
        self.root.resizable(False, False)

        # Менеджер конфигурации
        self.config = ConfigManager()

        # Загрузить значения из конфига
        self._cps = self.config.get("autoclicker", "cps", default=10.0)
        self._button = self.config.get("autoclicker", "button", default="left")
        self._hotkey = self.config.get("autoclicker", "hotkey", default="F6")
        self._window_name = self.config.get("autoclicker", "window_name", default="Cristalix")

        # Логика автокликера
        self.clicker = AutoClicker(
            click_interval=1.0 / self._cps,
            click_button=self._button,
            hotkey=self._hotkey,
            window_name=self._window_name,
            start_listener=True,
        )

        # Модуль WeaponSwap
        self.weapon_swap = WeaponSwapModule(clicker_instance=self.clicker)

        # Загрузить настройки WeaponSwap из конфига
        self.weapon_swap.set_hotbar_slot(
            self.config.get("weapon_swap", "hotbar_slot", default=1)
        )
        self.weapon_swap.set_inventory_bind(
            self.config.get("weapon_swap", "inventory_bind", default="e")
        )

        roi_x = self.config.get("weapon_swap", "roi", "x", default=0)
        roi_y = self.config.get("weapon_swap", "roi", "y", default=0)
        roi_w = self.config.get("weapon_swap", "roi", "width", default=400)
        roi_h = self.config.get("weapon_swap", "roi", "height", default=300)
        self.weapon_swap.set_inventory_roi(roi_x, roi_y, roi_w, roi_h)

        # Сборка UI
        self._build_ui()

        # Запускаем периодическое обновление статуса окна
        self.update_window_status()

    def _build_ui(self) -> None:
        # Создаём Notebook (вкладки)
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # Вкладка 1: AutoClicker
        tab_clicker = tk.Frame(notebook)
        notebook.add(tab_clicker, text="AutoClicker")
        self._build_clicker_tab(tab_clicker)

        # Вкладка 2: WeaponSwap
        tab_weapon = tk.Frame(notebook)
        notebook.add(tab_weapon, text="WeaponSwap")
        self._build_weapon_tab(tab_weapon)

    def _build_clicker_tab(self, parent: tk.Frame) -> None:
        """Построить вкладку AutoClicker."""
        title_label = tk.Label(
            parent,
            text="Minecraft AutoClicker",
            font=("Arial", 16, "bold"),
            fg="#2E7D32",
        )
        title_label.pack(pady=10)

        settings_frame = ttk.LabelFrame(parent, text="Настройки", padding=10)
        settings_frame.pack(padx=20, pady=10, fill="x")

        # CPS
        cps_frame = tk.Frame(settings_frame)
        cps_frame.pack(fill="x", pady=5)
        tk.Label(cps_frame, text="CPS (кликов/сек):").pack(side="left")
        self.cps_var = tk.StringVar(value=str(int(self._cps)))
        self.cps_spinbox = ttk.Spinbox(
            cps_frame,
            from_=1,
            to=100,
            textvariable=self.cps_var,
            width=10,
            command=self._on_cps_change,
        )
        self.cps_spinbox.pack(side="right")
        self.cps_spinbox.bind("<KeyRelease>", self._on_cps_change)

        # Кнопка мыши
        button_frame = tk.Frame(settings_frame)
        button_frame.pack(fill="x", pady=5)
        tk.Label(button_frame, text="Кнопка мыши:").pack(side="left")
        self.button_var = tk.StringVar(value=self._button)
        button_combo = ttk.Combobox(
            button_frame,
            textvariable=self.button_var,
            values=["left", "right"],
            state="readonly",
            width=10,
        )
        button_combo.pack(side="right")
        button_combo.bind("<<ComboboxSelected>>", self._on_button_change)

        # Горячая клавиша
        hotkey_frame = tk.Frame(settings_frame)
        hotkey_frame.pack(fill="x", pady=5)
        tk.Label(hotkey_frame, text="Горячая клавиша:").pack(side="left")
        self.hotkey_var = tk.StringVar(value=self._hotkey)
        hotkey_combo = ttk.Combobox(
            hotkey_frame,
            textvariable=self.hotkey_var,
            values=["F6", "F7", "F8", "F9", "F10"],
            state="readonly",
            width=10,
        )
        hotkey_combo.pack(side="right")
        hotkey_combo.bind("<<ComboboxSelected>>", self._on_hotkey_change)

        # Status frame
        status_frame = ttk.LabelFrame(parent, text="Статус", padding=10)
        status_frame.pack(padx=20, pady=10, fill="x")

        self.window_status_label = tk.Label(
            status_frame, text="🔍 Поиск окна Minecraft...", font=("Arial", 10)
        )
        self.window_status_label.pack()

        self.click_status_label = tk.Label(
            status_frame,
            text="⏸ AutoClicker остановлен",
            font=("Arial", 10, "bold"),
            fg="#D32F2F",
        )
        self.click_status_label.pack(pady=5)

        # Управление
        ctrl_frame = tk.Frame(parent)
        ctrl_frame.pack(pady=10)
        self.start_button = tk.Button(
            ctrl_frame,
            text="▶ Запустить",
            command=self.toggle_clicker,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 12, "bold"),
            width=15,
            height=2,
        )
        self.start_button.pack(side="left", padx=5)

        info_label = tk.Label(
            parent,
            text=f"Нажмите {self._hotkey} для вкл/выкл автокликера",
            font=("Arial", 9),
            fg="#666",
        )
        info_label.pack(pady=5)

    def _build_weapon_tab(self, parent: tk.Frame) -> None:
        """Построить вкладку WeaponSwap."""
        title_label = tk.Label(
            parent,
            text="Weapon Swap Module",
            font=("Arial", 16, "bold"),
            fg="#1976D2",
        )
        title_label.pack(pady=10)

        # Чекбокс активации модуля
        enable_frame = tk.Frame(parent)
        enable_frame.pack(padx=20, pady=5, fill="x")

        weapon_enabled_from_config = self.config.get("weapon_swap", "enabled", default=False)
        self.weapon_enabled_var = tk.BooleanVar(value=weapon_enabled_from_config)

        enable_check = tk.Checkbutton(
            enable_frame,
            text="Включить модуль WeaponSwap",
            variable=self.weapon_enabled_var,
            command=self._on_weapon_toggle,
            font=("Arial", 11, "bold"),
        )
        enable_check.pack(anchor="w")

        # Автоматически запустить модуль если он был включен
        if weapon_enabled_from_config:
            self.weapon_swap.start()

        # Настройки
        settings_frame = ttk.LabelFrame(parent, text="Настройки", padding=10)
        settings_frame.pack(padx=20, pady=10, fill="x")

        # Hotbar slot
        hotbar_frame = tk.Frame(settings_frame)
        hotbar_frame.pack(fill="x", pady=5)
        tk.Label(hotbar_frame, text="Слот хотбара (1-9):").pack(side="left")

        hotbar_slot_from_config = self.config.get("weapon_swap", "hotbar_slot", default=1)
        self.hotbar_var = tk.StringVar(value=str(hotbar_slot_from_config))

        hotbar_spinbox = ttk.Spinbox(
            hotbar_frame,
            from_=1,
            to=9,
            textvariable=self.hotbar_var,
            width=10,
            command=self._on_hotbar_change,
        )
        hotbar_spinbox.pack(side="right")
        hotbar_spinbox.bind("<KeyRelease>", self._on_hotbar_change)

        # Inventory bind
        bind_frame = tk.Frame(settings_frame)
        bind_frame.pack(fill="x", pady=5)
        tk.Label(bind_frame, text="Клавиша инвентаря:").pack(side="left")

        inv_bind_from_config = self.config.get("weapon_swap", "inventory_bind", default="e")
        self.inv_bind_var = tk.StringVar(value=inv_bind_from_config)

        inv_bind_entry = tk.Entry(bind_frame, textvariable=self.inv_bind_var, width=12)
        inv_bind_entry.pack(side="right")
        inv_bind_entry.bind("<KeyRelease>", self._on_inv_bind_change)

        # ROI настройки
        roi_frame = ttk.LabelFrame(parent, text="ROI инвентаря (x, y, width, height)", padding=10)
        roi_frame.pack(padx=20, pady=10, fill="x")

        roi_inputs_frame = tk.Frame(roi_frame)
        roi_inputs_frame.pack(fill="x")

        roi_x_from_config = self.config.get("weapon_swap", "roi", "x", default=0)
        roi_y_from_config = self.config.get("weapon_swap", "roi", "y", default=0)
        roi_w_from_config = self.config.get("weapon_swap", "roi", "width", default=400)
        roi_h_from_config = self.config.get("weapon_swap", "roi", "height", default=300)

        tk.Label(roi_inputs_frame, text="X:").grid(row=0, column=0, padx=2)
        self.roi_x_var = tk.StringVar(value=str(roi_x_from_config))
        tk.Entry(roi_inputs_frame, textvariable=self.roi_x_var, width=8).grid(row=0, column=1, padx=2)

        tk.Label(roi_inputs_frame, text="Y:").grid(row=0, column=2, padx=2)
        self.roi_y_var = tk.StringVar(value=str(roi_y_from_config))
        tk.Entry(roi_inputs_frame, textvariable=self.roi_y_var, width=8).grid(row=0, column=3, padx=2)

        tk.Label(roi_inputs_frame, text="W:").grid(row=1, column=0, padx=2)
        self.roi_w_var = tk.StringVar(value=str(roi_w_from_config))
        tk.Entry(roi_inputs_frame, textvariable=self.roi_w_var, width=8).grid(row=1, column=1, padx=2)

        tk.Label(roi_inputs_frame, text="H:").grid(row=1, column=2, padx=2)
        self.roi_h_var = tk.StringVar(value=str(roi_h_from_config))
        tk.Entry(roi_inputs_frame, textvariable=self.roi_h_var, width=8).grid(row=1, column=3, padx=2)

        roi_buttons_frame = tk.Frame(roi_frame)
        roi_buttons_frame.pack(pady=5, fill="x")

        tk.Button(
            roi_buttons_frame,
            text="Применить ROI",
            command=self._on_roi_apply,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 10, "bold")
        ).pack(side="left", padx=5)

        # Загрузка ассетов
        assets_frame = ttk.LabelFrame(parent, text="Ассеты оружия", padding=10)
        assets_frame.pack(padx=20, pady=10, fill="both", expand=True)

        self.assets_listbox = tk.Listbox(assets_frame, height=5)
        self.assets_listbox.pack(fill="both", expand=True, pady=5)

        assets_btn_frame = tk.Frame(assets_frame)
        assets_btn_frame.pack(fill="x")

        tk.Button(
            assets_btn_frame,
            text="Добавить ассет",
            command=self._on_add_asset,
        ).pack(side="left", padx=5)

        tk.Button(
            assets_btn_frame,
            text="Удалить выбранный",
            command=self._on_remove_asset,
        ).pack(side="left", padx=5)

        tk.Button(
            assets_btn_frame,
            text="Обновить список",
            command=self._refresh_assets_list,
        ).pack(side="left", padx=5)

        # Обновить список ассетов при запуске
        self._refresh_assets_list()

    # --- Clicker handlers ---
    def _on_cps_change(self, event=None) -> None:
        try:
            cps_val = float(self.cps_var.get())
            if cps_val <= 0:
                return
            self._cps = cps_val
            self.clicker.set_cps(cps_val)

            # Сохранить в конфиг
            self.config.set("autoclicker", "cps", value=cps_val)
        except Exception:
            pass

    def _on_button_change(self, event=None) -> None:
        val = self.button_var.get()
        self._button = val
        self.clicker.set_button(val)

        # Сохранить в конфиг
        self.config.set("autoclicker", "button", value=val)

    def _on_hotkey_change(self, event=None) -> None:
        val = self.hotkey_var.get()
        self._hotkey = val
        self.clicker.set_hotkey(val)

        # Сохранить в конфиг
        self.config.set("autoclicker", "hotkey", value=val)

    def update_window_status(self) -> None:
        """Периодически обновляем статус — найдено ли окно Minecraft."""
        self.clicker.update_window()
        hwnd = self.clicker.minecraft_window
        if hwnd:
            try:
                title = win32gui.GetWindowText(hwnd)
                self.window_status_label.config(text=f"✅ Найдено: {title[:40]}...", fg="#2E7D32")
            except Exception:
                self.window_status_label.config(text="❌ Окно Minecraft не найдено", fg="#D32F2F")
        else:
            self.window_status_label.config(text="❌ Окно Minecraft не найдено", fg="#D32F2F")

        self.root.after(2000, self.update_window_status)

    def toggle_clicker(self) -> None:
        if not self.clicker.minecraft_window:
            self.window_status_label.config(text="⚠ Сначала запустите Minecraft!", fg="#FF6F00")
            return

        self.clicker.toggle()
        if self.clicker.is_running:
            self.click_status_label.config(text="▶ AutoClicker работает", fg="#2E7D32")
            self.start_button.config(text="⏸ Остановить", bg="#D32F2F")
        else:
            self.click_status_label.config(text="⏸ AutoClicker остановлен", fg="#D32F2F")
            self.start_button.config(text="▶ Запустить", bg="#4CAF50")

    # --- WeaponSwap handlers ---
    def _on_weapon_toggle(self) -> None:
        """Обработчик переключения модуля WeaponSwap."""
        enabled = self.weapon_enabled_var.get()

        if enabled:
            # Включить модуль
            self.weapon_swap.start()
        else:
            # Отключить модуль
            self.weapon_swap.stop()

        # Сохранить в конфиг
        self.config.set("weapon_swap", "enabled", value=enabled)

    def _on_hotbar_change(self, event=None) -> None:
        try:
            slot = int(self.hotbar_var.get())
            if 1 <= slot <= 9:
                self.weapon_swap.set_hotbar_slot(slot)

                # Сохранить в конфиг
                self.config.set("weapon_swap", "hotbar_slot", value=slot)
        except Exception:
            pass

    def _on_inv_bind_change(self, event=None) -> None:
        bind = self.inv_bind_var.get()
        if bind:
            last_char = bind[-1]
            self.weapon_swap.set_inventory_bind(last_char)

            # Сохранить в конфиг
            self.config.set("weapon_swap", "inventory_bind", value=last_char)

    def _on_roi_apply(self) -> None:
        """Применить ROI настройки."""
        try:
            x = int(self.roi_x_var.get())
            y = int(self.roi_y_var.get())
            w = int(self.roi_w_var.get())
            h = int(self.roi_h_var.get())

            self.weapon_swap.set_inventory_roi(x, y, w, h)

            # Сохранить в конфиг
            self.config.set("weapon_swap", "roi", "x", value=x)
            self.config.set("weapon_swap", "roi", "y", value=y)
            self.config.set("weapon_swap", "roi", "width", value=w)
            self.config.set("weapon_swap", "roi", "height", value=h)

            messagebox.showinfo("ROI", "ROI успешно применён и сохранён!")
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректные числовые значения для ROI")

    def _on_add_asset(self) -> None:
        """Добавить новый ассет оружия."""
        file_path = filedialog.askopenfilename(
            title="Выберите изображение оружия",
            filetypes=[("PNG files", "*.png"), ("All files", "*.*")]
        )
        if file_path:
            try:
                # Скопировать файл в папку assets
                dest = Path("assets") / Path(file_path).name
                shutil.copy(file_path, dest)
                self._refresh_assets_list()
                messagebox.showinfo("Успех", f"Ассет добавлен: {dest.name}")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось добавить ассет: {e}")

    def _on_remove_asset(self) -> None:
        """Удалить выбранный ассет."""
        selection = self.assets_listbox.curselection()
        if not selection:
            messagebox.showwarning("Предупреждение", "Выберите ассет для удаления")
            return

        asset_name = self.assets_listbox.get(selection[0])
        asset_path = Path("assets") / asset_name

        if messagebox.askyesno("Подтверждение", f"Удалить ассет {asset_name}?"):
            try:
                asset_path.unlink()
                self._refresh_assets_list()
                messagebox.showinfo("Успех", "Ассет удалён")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить ассет: {e}")

    def _refresh_assets_list(self) -> None:
        """Обновить список ассетов в GUI."""
        self.assets_listbox.delete(0, tk.END)
        assets_dir = Path("assets")
        if assets_dir.exists():
            for file in sorted(assets_dir.glob("*.png")):
                self.assets_listbox.insert(tk.END, file.name)

    def on_closing(self) -> None:
        """Корректное завершение приложения."""
        try:
            self.weapon_swap.shutdown()
            self.clicker.shutdown()
        finally:
            self.root.destroy()