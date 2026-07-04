let categoryChart = null;

// Создание круговой диаграммы расходов
function createCategoryChart(categories) {
    const ctx = document.getElementById('category-chart');
    if (!ctx) return;
    
    // Уничтожаем старый график
    if (categoryChart) {
        categoryChart.destroy();
    }
    
    if (!categories || categories.length === 0) {
        return;
    }
    
    const labels = categories.map(c => c.name);
    const data = categories.map(c => c.total);
    const colors = categories.map(c => c.color);
    
    categoryChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: colors,
                borderWidth: 2,
                borderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 15,
                        font: { size: 12 }
                    }
                }
            }
        }
    });
}