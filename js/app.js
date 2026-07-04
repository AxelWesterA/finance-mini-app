let currentPage = 'home';
let currentPeriod = 'month';
let currentType = 'expense';
let selectedCategoryId = null;

// === Навигация ===
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => navigateTo(btn.dataset.page));
});

function navigateTo(page) {
    currentPage = page;
    
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelector(`.nav-btn[data-page="${page}"]`).classList.add('active');
    
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    document.getElementById(`${page}-page`).classList.add('active');
    
    switch(page) {
        case 'home': loadHomeData(); break;
        case 'add': loadCategories(); break;
        case 'stats': loadStatistics(); loadRecurring(); loadBudget(); break;
        case 'history': loadHistory(); break;
    }
}

// === Главная ===
document.querySelectorAll('.period-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        document.querySelectorAll('.period-btn').forEach(b => b.classList.remove('active'));
        e.target.classList.add('active');
        currentPeriod = e.target.dataset.period;
        loadHomeData();
    });
});

async function loadHomeData() {
    const stats = await api(`/statistics?user_id=${USER_ID}&period=${currentPeriod}`);
    if (!stats) return;
    
    document.getElementById('total-income').textContent = `${formatMoney(stats.total_income || 0)} ₽`;
    document.getElementById('total-expense').textContent = `${formatMoney(stats.total_expense || 0)} ₽`;
    document.getElementById('total-balance').textContent = `${formatMoney(stats.balance || 0)} ₽`;
    
    // Инфо о бюджете
    if (stats.budget > 0) {
        const percent = Math.round((stats.total_expense / stats.budget) * 100);
        let emoji = '✅';
        if (percent > 90) emoji = '🔴';
        else if (percent > 70) emoji = '🟡';
        document.getElementById('budget-info').textContent = 
            `${emoji} Бюджет: ${formatMoney(stats.total_expense)} из ${formatMoney(stats.budget)} ₽ (${percent}%)`;
    } else {
        document.getElementById('budget-info').textContent = '';
    }
    
    // Категории с кнопкой "Показать ещё"
    const container = document.getElementById('quick-categories');
    const categories = stats.by_categories || [];
    
    if (categories.length === 0) {
        container.innerHTML = '<p class="empty">Нет расходов</p>';
    } else if (categories.length <= 6) {
        container.innerHTML = categories.map(c => categoryCard(c)).join('');
    } else {
        const visible = categories.slice(0, 6);
        const hidden = categories.slice(6);
        container.innerHTML = visible.map(c => categoryCard(c)).join('') + `
            <button class="show-more" id="show-more-cats">Показать ещё ${hidden.length} категорий</button>
            <div class="hidden-cats" style="display:none">${hidden.map(c => categoryCard(c)).join('')}</div>
        `;
        document.getElementById('show-more-cats').addEventListener('click', function() {
            this.nextElementSibling.style.display = 'grid';
            this.remove();
        });
    }
    
    // Последние транзакции
    const transactions = await api(`/transactions?user_id=${USER_ID}`);
    const txContainer = document.getElementById('recent-transactions');
    if (transactions && transactions.length > 0) {
        txContainer.innerHTML = transactions.slice(0, 5).map(t => createTransactionHTML(t)).join('');
    } else {
        txContainer.innerHTML = '<p class="empty">Нет операций</p>';
    }
}

function categoryCard(c) {
    return `<div class="quick-cat-card" style="border-left-color: ${c.color}">
        <span class="cat-emoji">${c.emoji}</span>
        <span class="cat-name">${c.name}</span>
        <span class="cat-amount" style="color: ${c.color}">${formatMoney(c.total)} ₽</span>
    </div>`;
}

function createTransactionHTML(t) {
    return `<div class="transaction-item" data-id="${t.id}">
        <div class="trans-icon" style="background: ${t.color}20; color: ${t.color}">${t.emoji}</div>
        <div class="trans-info">
            <span class="trans-category">${t.category_name}</span>
            <span class="trans-description">${t.description || t.date}</span>
        </div>
        <div class="trans-amount ${t.type}">${t.type === 'expense' ? '-' : '+'}${formatMoney(t.amount)} ₽</div>
        <div class="delete-hint">Удалить</div>
    </div>`;
}

// === Добавление ===
document.querySelectorAll('.type-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        document.querySelectorAll('.type-btn').forEach(b => b.classList.remove('active'));
        e.target.classList.add('active');
        currentType = e.target.dataset.type;
        loadCategories();
    });
});

// Быстрые суммы
document.querySelectorAll('.quick-amount').forEach(btn => {
    btn.addEventListener('click', () => {
        if (btn.dataset.amount) {
            document.getElementById('amount').value = btn.dataset.amount;
        }
    });
});

// Повторяющаяся транзакция
document.getElementById('is-recurring').addEventListener('change', function() {
    document.getElementById('recurring-frequency').style.display = this.checked ? 'block' : 'none';
});

async function loadCategories() {
    const categories = await api(`/categories?user_id=${USER_ID}&type=${currentType}`);
    if (!categories) return;
    
    const grid = document.getElementById('category-grid');
    grid.innerHTML = categories.map(c => `
        <div class="category-item ${selectedCategoryId === c.id ? 'selected' : ''}" data-id="${c.id}">
            <span class="cat-emoji">${c.emoji}</span>
            <span class="cat-name">${c.name}</span>
        </div>
    `).join('');
    
    grid.querySelectorAll('.category-item').forEach(item => {
        item.addEventListener('click', () => {
            grid.querySelectorAll('.category-item').forEach(i => i.classList.remove('selected'));
            item.classList.add('selected');
            selectedCategoryId = parseInt(item.dataset.id);
        });
    });
}

document.getElementById('date').value = new Date().toISOString().split('T')[0];

document.getElementById('submit-btn').addEventListener('click', async () => {
    const amount = parseFloat(document.getElementById('amount').value);
    
    if (!amount || amount <= 0) {
        showToast('Введите сумму');
        return;
    }
    
    if (!selectedCategoryId) {
        showToast('Выберите категорию');
        return;
    }
    
    const isRecurring = document.getElementById('is-recurring').checked;
    
    // Обычная транзакция
    const data = {
        user_id: USER_ID,
        amount: amount,
        type: currentType,
        category_id: selectedCategoryId,
        description: document.getElementById('description').value,
        date: document.getElementById('date').value
    };
    
    const result = await api('/transactions', 'POST', data);
    
    // Если повторяющаяся — сохраняем
    if (isRecurring && result?.status === 'ok') {
        const freq = document.getElementById('recurring-frequency').value;
        await api('/recurring', 'POST', {
            user_id: USER_ID,
            amount: amount,
            type: currentType,
            category_id: selectedCategoryId,
            description: document.getElementById('description').value,
            frequency: freq,
            next_date: document.getElementById('date').value
        });
    }
    
    if (result && result.status === 'ok') {
        document.getElementById('amount').value = '';
        document.getElementById('description').value = '';
        document.getElementById('date').value = new Date().toISOString().split('T')[0];
        document.getElementById('is-recurring').checked = false;
        document.getElementById('recurring-frequency').style.display = 'none';
        selectedCategoryId = null;
        loadCategories();
        showToast('✅ Добавлено!');
        if (tg.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
    }
});

// === Статистика ===
async function loadStatistics() {
    const stats = await api(`/statistics?user_id=${USER_ID}`);
    if (stats && stats.by_categories) {
        createCategoryChart(stats.by_categories);
    }
}

async function loadBudget() {
    const stats = await api(`/statistics?user_id=${USER_ID}`);
    if (stats) {
        document.getElementById('budget-amount').value = stats.budget || '';
        updateBudgetStatus(stats);
    }
}

function updateBudgetStatus(stats) {
    const status = document.getElementById('budget-status');
    if (stats.budget > 0) {
        const percent = Math.round((stats.total_expense / stats.budget) * 100);
        let color = '#10b981';
        if (percent > 90) color = '#ef4444';
        else if (percent > 70) color = '#f59e0b';
        status.innerHTML = `Расходовано: <span style="color:${color}; font-weight:bold;">${percent}%</span> (${formatMoney(stats.total_expense)} из ${formatMoney(stats.budget)} ₽)`;
    } else {
        status.textContent = 'Бюджет не установлен';
    }
}

document.getElementById('save-budget-btn').addEventListener('click', async () => {
    const budget = parseFloat(document.getElementById('budget-amount').value);
    if (budget < 0) return;
    
    await api('/budget', 'POST', {
        user_id: USER_ID,
        monthly_budget: budget
    });
    
    showToast('✅ Бюджет сохранён');
    loadBudget();
});

// Повторяющиеся платежи
async function loadRecurring() {
    const items = await api(`/recurring?user_id=${USER_ID}`);
    const container = document.getElementById('recurring-list');
    
    if (!items || items.length === 0) {
        container.innerHTML = '<p class="empty">Нет повторяющихся платежей</p>';
        return;
    }
    
    container.innerHTML = items.map(r => `
        <div class="transaction-item">
            <div class="trans-icon" style="background: ${r.color || '#6366f1'}20; color: ${r.color || '#6366f1'}">🔄</div>
            <div class="trans-info">
                <span class="trans-category">${r.category_name || 'Без категории'}</span>
                <span class="trans-description">${r.description || ''} · ${r.frequency === 'weekly' ? 'Еженедельно' : r.frequency === 'monthly' ? 'Ежемесячно' : 'Ежегодно'}</span>
            </div>
            <div class="trans-amount ${r.type}">${r.type === 'expense' ? '-' : '+'}${formatMoney(r.amount)} ₽</div>
        </div>
    `).join('');
}

// === История ===
document.getElementById('type-filter').addEventListener('change', loadHistory);
document.getElementById('date-preset-week').addEventListener('click', () => {
    const end = new Date();
    const start = new Date();
    start.setDate(start.getDate() - 7);
    document.getElementById('filter-start').value = start.toISOString().split('T')[0];
    document.getElementById('filter-end').value = end.toISOString().split('T')[0];
    loadHistory();
});
document.getElementById('date-preset-month').addEventListener('click', () => {
    const end = new Date();
    const start = new Date();
    start.setMonth(start.getMonth() - 1);
    document.getElementById('filter-start').value = start.toISOString().split('T')[0];
    document.getElementById('filter-end').value = end.toISOString().split('T')[0];
    loadHistory();
});

async function loadHistory() {
    const type = document.getElementById('type-filter').value;
    const start = document.getElementById('filter-start').value;
    const end = document.getElementById('filter-end').value;
    
    let query = `?user_id=${USER_ID}`;
    if (type !== 'all') query += `&type=${type}`;
    if (start) query += `&start_date=${start}`;
    if (end) query += `&end_date=${end}`;
    
    const transactions = await api(`/transactions${query}`);
    const container = document.getElementById('transaction-list');
    
    if (transactions && transactions.length > 0) {
        container.innerHTML = transactions.map(t => createTransactionHTML(t)).join('');
        addSwipeToDelete();
    } else {
        container.innerHTML = '<p class="empty">Нет операций</p>';
    }
}

// Свайп для удаления
function addSwipeToDelete() {
    let touchStartX = 0;
    let touchStartY = 0;
    
    document.querySelectorAll('.transaction-item').forEach(item => {
        item.addEventListener('touchstart', (e) => {
            touchStartX = e.touches[0].clientX;
            touchStartY = e.touches[0].clientY;
        });
        
        item.addEventListener('touchmove', (e) => {
            const diffX = e.touches[0].clientX - touchStartX;
            const diffY = e.touches[0].clientY - touchStartY;
            
            if (Math.abs(diffX) > Math.abs(diffY) && diffX < -30) {
                item.classList.add('swiped');
            } else if (diffX > 30) {
                item.classList.remove('swiped');
            }
        });
        
        item.addEventListener('touchend', async () => {
            if (item.classList.contains('swiped')) {
                if (confirm('Удалить транзакцию?')) {
                    const id = item.dataset.id;
                    await api(`/transactions/${id}`, 'DELETE');
                    item.classList.add('deleting');
                    setTimeout(() => item.remove(), 300);
                    showToast('Удалено');
                } else {
                    item.classList.remove('swiped');
                }
            }
        });
    });
}

// === Утилиты ===
function formatMoney(amount) {
    return Math.abs(amount).toLocaleString('ru-RU', { 
        minimumFractionDigits: 0, 
        maximumFractionDigits: 0 
    });
}

// === Старт ===
navigateTo('home');