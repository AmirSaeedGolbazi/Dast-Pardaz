// منوی موبایل
function toggleMenu() {
    const menu = document.getElementById('navMenu');
    menu.classList.toggle('active');
}

// بستن منو با کلیک بیرون
document.addEventListener('click', function(e) {
    const menu = document.getElementById('navMenu');
    const toggle = document.querySelector('.nav-toggle');
    if (menu && toggle && !menu.contains(e.target) && !toggle.contains(e.target)) {
        menu.classList.remove('active');
    }
});

// محو شدن خودکار پیام‌ها بعد از ۵ ثانیه
setTimeout(function() {
    document.querySelectorAll('.message').forEach(function(msg) {
        msg.style.transition = 'opacity 0.5s';
        msg.style.opacity = '0';
        setTimeout(() => msg.remove(), 500);
    });
}, 5000);

// پیش‌نمایش عکس قبل از آپلود
document.querySelectorAll('input[type="file"]').forEach(function(input) {
    input.addEventListener('change', function(e) {
        const file = e.target.files[0];
        if (!file) return;

        // حذف پیش‌نمایش قبلی
        const existing = input.parentElement.querySelector('.image-preview');
        if (existing) existing.remove();

        const preview = document.createElement('div');
        preview.className = 'image-preview';
        preview.style.cssText = 'margin-top:1rem; border-radius:12px; overflow:hidden; max-width:300px;';

        const img = document.createElement('img');
        img.style.cssText = 'width:100%; display:block;';
        img.src = URL.createObjectURL(file);

        preview.appendChild(img);
        input.parentElement.appendChild(preview);
    });
});