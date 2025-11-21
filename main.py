"""
main.py

Точка входа приложения. Запускает tkinter GUI из core.gui.
"""
import tkinter as tk
import logging
import sys
from core.gui import AutoClickerApp

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,  # Устанавливаем DEBUG для максимальной детализации
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),  # Вывод в консоль
        logging.FileHandler("azerus_utils.log", encoding='utf-8')  # Вывод в файл
    ]
)

logger = logging.getLogger(__name__)


def main():
    logger.info("=" * 80)
    logger.info("ЗАПУСК ПРИЛОЖЕНИЯ AZERUSUTILS")
    logger.info("=" * 80)

    root = tk.Tk()
    app = AutoClickerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)

    logger.info("GUI инициализирован, запуск главного цикла")
    root.mainloop()

    logger.info("Приложение завершено")


if __name__ == "__main__":
    main()