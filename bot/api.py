from flask import Flask, request, jsonify
from flask_cors import CORS
import asyncio
import csv
import io
from database import Database, init_db, DB_PATH
from config import config
from datetime import datetime
import aiosqlite

app = Flask(__name__)
CORS(app)

@app.route('/api/init', methods=['POST'])
def init_user():
    data = request.json
    user_data = data.get('user')
    if not user_data:
        return jsonify({"error": "No user data"}), 400
    
    async def _init():
        await Database.create_user(
            user_data['id'],
            user_data.get('username', ''),
            user_data.get('first_name', '')
        )
    
    asyncio.run(_init())
    return jsonify({"status": "ok"})

@app.route('/api/categories', methods=['GET'])
def get_categories():
    user_id = request.args.get('user_id', type=int)
    cat_type = request.args.get('type')
    
    async def _get():
        return await Database.get_categories(user_id, cat_type)
    
    categories = asyncio.run(_get())
    return jsonify(categories)

@app.route('/api/transactions', methods=['POST'])
def add_transaction():
    data = request.json
    
    async def _add():
        await Database.add_transaction(
            user_id=data['user_id'],
            amount=data['amount'],
            trans_type=data['type'],
            category_id=data['category_id'],
            description=data.get('description', ''),
            date=data.get('date', datetime.now().strftime('%Y-%m-%d'))
        )
        return {"status": "ok"}
    
    result = asyncio.run(_add())
    return jsonify(result)

@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    user_id = request.args.get('user_id', type=int)
    trans_type = request.args.get('type')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    async def _get():
        return await Database.get_transactions(user_id, start_date, end_date, trans_type)
    
    transactions = asyncio.run(_get())
    return jsonify(transactions)

@app.route('/api/transactions/<int:tx_id>', methods=['DELETE'])
def delete_transaction(tx_id):
    async def _delete():
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM transactions WHERE id=?", (tx_id,))
            await db.commit()
        return {"status": "ok"}
    
    return jsonify(asyncio.run(_delete()))

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    user_id = request.args.get('user_id', type=int)
    period = request.args.get('period', 'month')
    
    async def _get():
        stats = await Database.get_statistics(user_id, period)
        if stats and 'summary' in stats:
            stats['total_income'] = stats['summary']['total_income']
            stats['total_expense'] = stats['summary']['total_expense']
            stats['balance'] = stats['total_income'] - stats['total_expense']
        return stats
    
    stats = asyncio.run(_get())
    return jsonify(stats)

@app.route('/api/budget', methods=['POST'])
def set_budget():
    data = request.json
    
    async def _set():
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET monthly_budget=? WHERE user_id=?",
                (data['monthly_budget'], data['user_id'])
            )
            await db.commit()
        return {"status": "ok"}
    
    return jsonify(asyncio.run(_set()))

@app.route('/api/recurring', methods=['POST'])
def add_recurring():
    data = request.json
    
    async def _add():
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                INSERT INTO recurring_transactions (user_id, amount, type, category_id, description, frequency, next_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data['user_id'], data['amount'], data['type'],
                data['category_id'], data.get('description', ''),
                data['frequency'], data.get('next_date', datetime.now().strftime('%Y-%m-%d'))
            ))
            await db.commit()
        return {"status": "ok"}
    
    return jsonify(asyncio.run(_add()))

@app.route('/api/recurring', methods=['GET'])
def get_recurring():
    user_id = request.args.get('user_id', type=int)
    
    async def _get():
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT r.*, c.name as category_name, c.emoji, c.color
                FROM recurring_transactions r
                LEFT JOIN categories c ON r.category_id = c.id
                WHERE r.user_id=? AND r.active=1
                ORDER BY r.next_date
            """, (user_id,))
            return [dict(row) for row in await cursor.fetchall()]
    
    return jsonify(asyncio.run(_get()))

@app.route('/api/export', methods=['GET'])
def export_csv():
    user_id = request.args.get('user_id', type=int)
    
    async def _export():
        return await Database.get_transactions(user_id, limit=10000)
    
    transactions = asyncio.run(_export())
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Дата', 'Тип', 'Категория', 'Сумма', 'Описание'])
    
    for t in transactions:
        writer.writerow([
            t['date'],
            'Расход' if t['type'] == 'expense' else 'Доход',
            t['category_name'],
            t['amount'],
            t['description'] or ''
        ])
    
    from flask import make_response
    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = 'attachment; filename=finance_export.csv'
    return response

if __name__ == '__main__':
    asyncio.run(init_db())
    print(f"API запущен на http://{config.API_HOST}:{config.API_PORT}")
    app.run(host=config.API_HOST, port=config.API_PORT, debug=config.API_DEBUG)