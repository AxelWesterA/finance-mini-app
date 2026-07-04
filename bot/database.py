import aiosqlite
from datetime import datetime, timedelta
from typing import List, Optional, Dict

DB_PATH = "finance.db"

async def init_db():
    """Инициализация базы данных"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                currency TEXT DEFAULT 'RUB',
                monthly_budget REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                name TEXT NOT NULL,
                type TEXT CHECK(type IN ('income', 'expense')),
                emoji TEXT DEFAULT '📌',
                color TEXT DEFAULT '#6366f1',
                is_default BOOLEAN DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                type TEXT CHECK(type IN ('income', 'expense')),
                category_id INTEGER,
                description TEXT,
                date DATE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(category_id) REFERENCES categories(id)
            );
            
            CREATE TABLE IF NOT EXISTS recurring_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                type TEXT CHECK(type IN ('income', 'expense')),
                category_id INTEGER,
                description TEXT,
                frequency TEXT CHECK(frequency IN ('daily', 'weekly', 'monthly', 'yearly')),
                next_date DATE,
                active BOOLEAN DEFAULT 1
            );
        """)
        
        # Добавляем стандартные категории, если их нет
        cursor = await db.execute("SELECT COUNT(*) FROM categories WHERE is_default=1")
        row = await cursor.fetchone()
        if row[0] == 0:
            default_categories = [
                ('🍔', 'Еда', 'expense', '#ef4444'),
                ('🚗', 'Транспорт', 'expense', '#f97316'),
                ('🏠', 'Жилье', 'expense', '#eab308'),
                ('💡', 'Коммунальные', 'expense', '#22c55e'),
                ('📱', 'Связь', 'expense', '#3b82f6'),
                ('💊', 'Здоровье', 'expense', '#8b5cf6'),
                ('🎮', 'Развлечения', 'expense', '#ec4899'),
                ('🛍', 'Покупки', 'expense', '#f43f5e'),
                ('💼', 'Зарплата', 'income', '#10b981'),
                ('💰', 'Подработка', 'income', '#6366f1'),
                ('🎁', 'Подарки', 'income', '#f59e0b'),
            ]
            
            for emoji, name, cat_type, color in default_categories:
                await db.execute(
                    "INSERT INTO categories (emoji, name, type, color, is_default) VALUES (?, ?, ?, ?, 1)",
                    (emoji, name, cat_type, color)
                )
        
        await db.commit()

class Database:
    @staticmethod
    async def get_user(user_id: int) -> Optional[Dict]:
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    async def create_user(user_id: int, username: str, first_name: str):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
                (user_id, username, first_name)
            )
            await db.commit()
    
    @staticmethod
    async def get_categories(user_id: int, cat_type: str = None) -> List[Dict]:
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            query = """
                SELECT * FROM categories 
                WHERE (user_id=? OR is_default=1) 
                AND (user_id IS NULL OR is_default=1 OR user_id=?)
            """
            params = [user_id, user_id]
            
            if cat_type:
                query += " AND type=?"
                params.append(cat_type)
            
            query += " ORDER BY is_default DESC, name"
            
            cursor = await db.execute(query, params)
            return [dict(row) for row in await cursor.fetchall()]
    
    @staticmethod
    async def add_transaction(user_id: int, amount: float, trans_type: str, 
                             category_id: int, description: str, date: str):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """INSERT INTO transactions (user_id, amount, type, category_id, description, date)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, amount, trans_type, category_id, description, date)
            )
            await db.commit()
    
    @staticmethod
    async def get_transactions(user_id: int, start_date: str = None, 
                              end_date: str = None, trans_type: str = None) -> List[Dict]:
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            query = """
                SELECT t.*, c.name as category_name, c.emoji, c.color
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id=?
            """
            params = [user_id]
            
            if start_date:
                query += " AND t.date >= ?"
                params.append(start_date)
            if end_date:
                query += " AND t.date <= ?"
                params.append(end_date)
            if trans_type:
                query += " AND t.type = ?"
                params.append(trans_type)
            
            query += " ORDER BY t.date DESC, t.created_at DESC LIMIT 100"
            
            cursor = await db.execute(query, params)
            return [dict(row) for row in await cursor.fetchall()]
    
    @staticmethod
    async def get_statistics(user_id: int, period: str = 'month') -> Dict:
        """Получение статистики за период"""
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            
            # Определяем диапазон дат
            if period == 'day':
                date_filter = "date = date('now')"
            elif period == 'week':
                date_filter = "date >= date('now', '-7 days')"
            elif period == 'year':
                date_filter = "date >= date('now', '-1 year')"
            else:  # month
                date_filter = "strftime('%Y-%m', date) = strftime('%Y-%m', 'now')"
            
            # Общая статистика
            cursor = await db.execute(f"""
                SELECT 
                    COALESCE(SUM(CASE WHEN type='income' THEN amount ELSE 0 END), 0) as total_income,
                    COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END), 0) as total_expense,
                    COUNT(*) as total_transactions
                FROM transactions 
                WHERE user_id=? AND {date_filter}
            """, (user_id,))
            summary = dict(await cursor.fetchone())
            
            # По категориям
            cursor = await db.execute(f"""
                SELECT c.name, c.emoji, c.color, 
                       COALESCE(SUM(t.amount), 0) as total,
                       COUNT(*) as count
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id=? AND t.type='expense' AND {date_filter}
                GROUP BY c.name, c.emoji, c.color
                ORDER BY total DESC
            """, (user_id,))
            by_categories = [dict(row) for row in await cursor.fetchall()]
            
            # По дням (для графика)
            cursor = await db.execute(f"""
                SELECT date, 
                       COALESCE(SUM(CASE WHEN type='income' THEN amount ELSE 0 END), 0) as income,
                       COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END), 0) as expense
                FROM transactions
                WHERE user_id=? AND {date_filter}
                GROUP BY date
                ORDER BY date
            """, (user_id,))
            daily = [dict(row) for row in await cursor.fetchall()]
            
            # Бюджет
            cursor = await db.execute("SELECT monthly_budget FROM users WHERE user_id=?", (user_id,))
            user = await cursor.fetchone()
            budget = user['monthly_budget'] if user else 0
            
            return {
                "summary": summary,
                "by_categories": by_categories,
                "daily": daily,
                "budget": budget,
                "remaining": budget - summary['total_expense'] if budget > 0 else 0
            }