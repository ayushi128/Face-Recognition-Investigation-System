// /* Global utilities for the Face Recognition Investigation System */

// // Auto-dismiss flash messages
// document.addEventListener('DOMContentLoaded', function() {
//     const flashes = document.querySelectorAll('.flash');
//     flashes.forEach(f => {
//         setTimeout(() => {
//             f.style.opacity = '0';
//             f.style.transition = 'opacity 0.5s';
//             setTimeout(() => f.remove(), 500);
//         }, 4000);
//     });
// });

// // Generic sleep utility used by inline scripts
// function sleep(ms) {
//     return new Promise(resolve => setTimeout(resolve, ms));
// }

// // Generic toast notification
// function showToast(msg, type = 'success') {
//     const t = document.createElement('div');
//     t.className = 'toast';
//     t.textContent = msg;
//     if (type === 'error') t.style.borderColor = 'var(--accent-red)';
//     document.body.appendChild(t);
//     setTimeout(() => {
//         t.style.opacity = '0';
//         t.style.transition = 'opacity 0.3s';
//         setTimeout(() => t.remove(), 300);
//     }, 2500);
// }



/* Global utilities for the Face Recognition Investigation System */

// Auto-dismiss flash messages
document.addEventListener('DOMContentLoaded', function() {
    const flashes = document.querySelectorAll('.flash');
    flashes.forEach(f => {
        setTimeout(() => {
            f.style.opacity = '0';
            f.style.transition = 'opacity 0.5s';
            setTimeout(() => f.remove(), 500);
        }, 4000);
    });
});

// Generic sleep utility used by inline scripts
function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Generic toast notification
function showToast(msg, type = 'success') {
    const t = document.createElement('div');
    t.className = 'toast';
    t.textContent = msg;
    if (type === 'error') t.style.borderColor = 'var(--accent-red)';
    document.body.appendChild(t);
    setTimeout(() => {
        t.style.opacity = '0';
        t.style.transition = 'opacity 0.3s';
        setTimeout(() => t.remove(), 300);
    }, 2500);
}
