const menuToggle = document.querySelector('.side-toggle');
const sidebar = menuToggle.closest('.sidebar');

menuToggle.addEventListener('click', () => {
    const expanded = menuToggle.getAttribute('aria-expanded') === 'true';
    menuToggle.setAttribute('aria-expanded', String(!expanded));
});

sidebar.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menuToggle.offsetWidth && menuToggle.getAttribute('aria-expanded') === 'true') {
        menuToggle.setAttribute('aria-expanded', 'false');
        menuToggle.focus();
    }
});

sidebar.classList.add('sidebar--toggle');
