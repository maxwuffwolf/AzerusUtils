"""
core/__init__.py

Инициализация пакета core.
"""
from core.clicker import AutoClicker
from core.weapon_swap import WeaponSwapModule
from core.config import ConfigManager

__all__ = ["AutoClicker", "WeaponSwapModule", "ConfigManager"]