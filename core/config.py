"""
core/config.py

Управление конфигурацией приложения.
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class ConfigManager:
    """Менеджер конфигурации приложения."""

    def __init__(self, config_file: str = "config.json"):
        self.config_file = Path(config_file)
        self.config: Dict[str, Any] = self._load_default_config()
        self.load()

    def _load_default_config(self) -> Dict[str, Any]:
        """Загрузить конфигурацию по умолчанию."""
        return {
            "autoclicker": {
                "cps": 10.0,
                "button": "left",
                "hotkey": "F6",
                "window_name": "Cristalix"
            },
            "weapon_swap": {
                "enabled": False,
                "hotbar_slot": 1,
                "inventory_bind": "e",
                "roi": {
                    "x": 0,
                    "y": 0,
                    "width": 400,
                    "height": 300
                }
            }
        }

    def load(self) -> None:
        """Загрузить конфигурацию из файла."""
        if not self.config_file.exists():
            logger.info(f"Файл конфигурации {self.config_file} не найден, используются значения по умолчанию")
            self.save()
            return

        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                loaded_config = json.load(f)
                # Объединяем с дефолтными значениями (на случай если добавились новые настройки)
                self._merge_config(self.config, loaded_config)
                logger.info(f"Конфигурация загружена из {self.config_file}")
        except Exception as e:
            logger.error(f"Ошибка при загрузке конфигурации: {e}")
            logger.info("Используются значения по умолчанию")

    def save(self) -> None:
        """Сохранить конфигурацию в файл."""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
                logger.debug(f"Конфигурация сохранена в {self.config_file}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении конфигурации: {e}")

    def _merge_config(self, default: Dict, loaded: Dict) -> None:
        """Рекурсивно объединить загруженную конфигурацию с дефолтной."""
        for key, value in loaded.items():
            if key in default:
                if isinstance(value, dict) and isinstance(default[key], dict):
                    self._merge_config(default[key], value)
                else:
                    default[key] = value

    def get(self, *keys: str, default: Any = None) -> Any:
        """Получить значение из конфигурации по пути ключей."""
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def set(self, *keys: str, value: Any) -> None:
        """Установить значение в конфигурации по пути ключей."""
        config = self.config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        config[keys[-1]] = value
        self.save()