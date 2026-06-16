#!/usr/bin/env python3
"""
Inline keyboards for Crypto Price Tracker Bot
"""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Main menu keyboard"""
    builder = InlineKeyboardBuilder()

    # Main actions (2 rows × 3 buttons)
    builder.row(
        InlineKeyboardButton(text="📊 Топ монет", callback_data="menu_top"),
        InlineKeyboardButton(text="💰 Цена монеты", callback_data="menu_price"),
        InlineKeyboardButton(text="🔮 Прогноз", callback_data="menu_forecast"),
    )
    builder.row(
        InlineKeyboardButton(text="📈 Растущие", callback_data="menu_gainers"),
        InlineKeyboardButton(text="📉 Падающие", callback_data="menu_losers"),
        InlineKeyboardButton(text="🔔 Алерты", callback_data="menu_alerts"),
    )

    # Secondary actions
    builder.row(
        InlineKeyboardButton(text="📡 Подписка", callback_data="menu_subscribe"),
        InlineKeyboardButton(text="❓ Помощь", callback_data="menu_help"),
    )

    return builder.as_markup()


def top_coins_count_keyboard() -> InlineKeyboardMarkup:
    """Keyboard to select how many top coins to display"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Топ 10", callback_data="top:10"),
        InlineKeyboardButton(text="Топ 100", callback_data="top:100"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def top_coins_page_keyboard(page: int, total_pages: int, count: int) -> InlineKeyboardMarkup:
    """Navigation keyboard for top coins list"""
    builder = InlineKeyboardBuilder()
    nav_buttons = []

    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️ Пред", callback_data=f"top_page:{count}:{page - 1}")
        )

    nav_buttons.append(
        InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="noop")
    )

    if page < total_pages - 1:
        nav_buttons.append(
            InlineKeyboardButton(text="След ▶️", callback_data=f"top_page:{count}:{page + 1}")
        )

    builder.row(*nav_buttons)
    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data=f"top_refresh:{count}"),
        InlineKeyboardButton(text="◀️ Назад", callback_data="menu_top"),
    )
    return builder.as_markup()


def coin_detail_keyboard(symbol: str) -> InlineKeyboardMarkup:
    """Keyboard for coin detail view"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data=f"price_refresh:{symbol}"),
        InlineKeyboardButton(text="🔔 Создать Алерт", callback_data=f"alert_create:{symbol}"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def gainers_losers_keyboard(mode: str) -> InlineKeyboardMarkup:
    """Keyboard for gainers/losers view"""
    builder = InlineKeyboardBuilder()
    if mode == "gainers":
        builder.row(
            InlineKeyboardButton(text="📉 Посмотреть Падающие", callback_data="menu_losers"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="📈 Посмотреть Растущие", callback_data="menu_gainers"),
        )
    builder.row(
        InlineKeyboardButton(text="🔄 Обновить", callback_data=f"refresh_{mode}"),
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def alerts_menu_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Keyboard for alerts management"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Добавить алерт", callback_data="alert_add"),
    )
    builder.row(
        InlineKeyboardButton(text="📋 Мои алерты", callback_data="alert_list"),
        InlineKeyboardButton(text="🗑️ Удалить все", callback_data="alert_clear_confirm"),
    )

    if is_admin:
        builder.row(
            InlineKeyboardButton(text="👥 Все пользователи", callback_data="alert_admin_list"),
        )

    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def alert_metric_keyboard() -> InlineKeyboardMarkup:
    """Keyboard to choose alert metric (price / volume / volume change)"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="💰 Цена", callback_data="alert_metric:price"),
        InlineKeyboardButton(text="📊 Объём (24ч)", callback_data="alert_metric:volume"),
    )
    builder.row(
        InlineKeyboardButton(text="📈 Объём +30m", callback_data="alert_metric:vol_30m"),
        InlineKeyboardButton(text="📈 Объём +1h", callback_data="alert_metric:vol_1h"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Отмена", callback_data="menu_alerts"),
    )
    return builder.as_markup()


def alert_direction_keyboard(symbol: str, metric: str = "price") -> InlineKeyboardMarkup:
    """Keyboard to select alert direction"""
    label = "цены" if metric == "price" else "объёма"
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=f"📈 Выше {label}",
            callback_data=f"alert_dir:{symbol}:above",
        ),
        InlineKeyboardButton(
            text=f"📉 Ниже {label}",
            callback_data=f"alert_dir:{symbol}:below",
        ),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Отмена", callback_data="menu_alerts"),
    )
    return builder.as_markup()


def alert_confirm_keyboard(symbol: str, value: str, direction: str, metric: str) -> InlineKeyboardMarkup:
    """Keyboard to confirm or cancel alert creation"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ Подтвердить",
            callback_data=f"alert_confirm:{symbol}:{value}:{direction}:{metric}"
        ),
        InlineKeyboardButton(text="❌ Отмена", callback_data="menu_alerts"),
    )
    return builder.as_markup()


def alert_list_keyboard(alert_ids: list) -> InlineKeyboardMarkup:
    """Keyboard with delete buttons for each alert"""
    builder = InlineKeyboardBuilder()
    for alert_id in alert_ids:
        builder.row(
            InlineKeyboardButton(
                text=f"🗑️ Удалить алерт #{alert_id + 1}",
                callback_data=f"alert_delete:{alert_id}"
            )
        )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="menu_alerts"),
    )
    return builder.as_markup()


def confirm_clear_keyboard() -> InlineKeyboardMarkup:
    """Confirmation keyboard for clearing all alerts"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Да, удалить все", callback_data="alert_clear"),
        InlineKeyboardButton(text="❌ Нет", callback_data="menu_alerts"),
    )
    return builder.as_markup()


def subscribe_only_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Длинная кнопка вкл/выкл уведомлений на всю ширину"""
    builder = InlineKeyboardBuilder()
    if is_subscribed:
        builder.button(
            text="🔔 УВЕДОМЛЕНИЯ ВКЛЮЧЕНЫ (нажми, чтобы выключить)",
            callback_data="unsubscribe",
        )
    else:
        builder.button(
            text="🔕 ВКЛЮЧИТЬ УВЕДОМЛЕНИЯ (нажми, чтобы включить)",
            callback_data="subscribe",
        )
    # Кнопка на всю ширину (1 кнопка в ряду)
    builder.adjust(1)
    return builder.as_markup()


def subscribe_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Keyboard for subscription management"""
    builder = InlineKeyboardBuilder()
    if is_subscribed:
        builder.row(
            InlineKeyboardButton(text="🔕 Отписаться", callback_data="unsubscribe"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="🔔 Подписаться", callback_data="subscribe"),
        )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def back_keyboard() -> InlineKeyboardMarkup:
    """Simple back to menu keyboard"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="◀️ В главное меню", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def strategy_subscribe_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Keyboard for strategy signals subscription"""
    builder = InlineKeyboardBuilder()
    if is_subscribed:
        builder.row(
            InlineKeyboardButton(text="🔕 Отписаться от сигналов", callback_data="strategy_unsubscribe"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="🔔 Подписаться на сигналы", callback_data="strategy_subscribe"),
        )
    builder.row(
        InlineKeyboardButton(text="🔄 Обновить сигналы", callback_data="strategy_refresh"),
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()


def signal_subscribe_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Keyboard for auto signals subscription"""
    builder = InlineKeyboardBuilder()
    if is_subscribed:
        builder.row(
            InlineKeyboardButton(text="🔕 Отписаться", callback_data="signal_unsubscribe"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="🔔 Подписаться", callback_data="signal_subscribe"),
        )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    )
    return builder.as_markup()
