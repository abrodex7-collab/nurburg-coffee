/*
 * Модальное окно со сводкой о позиции меню (главная и страница меню).
 * Строки/карточки с классом .js-product-open и атрибутами data-* открывают окно;
 * подробности подгружаются из /api/products/<slug>/ (адреса берутся из data-* модалки).
 */
(function(){
  const modal = document.getElementById('product-modal');
  if (!modal) return;

  const IMG_BASE = modal.dataset.imgBase || '/static/assets/img/';
  const API_URL = modal.dataset.apiUrl || '';
  const PRODUCT_URL = modal.dataset.productUrl || '';
  const FALLBACK_PAIRING = 'Спросите рекомендацию у бариста — подберём траекторию вкуса под ваш темп.';

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str){
    return String(str).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
  }

  function money(value){
    const n = parseFloat(value);
    return Number.isFinite(n) ? Math.round(n).toLocaleString('ru-RU') : String(value);
  }

  function urlFor(template, slug){
    return template.replace('__slug__', encodeURIComponent(slug));
  }

  function metaHtml(type, tag, intensity, price){
    return (type === 'coffee')
      ? `Сектор: <b>${escapeHtml(tag)}</b> · Интенсивность: <b>${escapeHtml(intensity || '—')}/10</b> · Цена: <b>${money(price)} ₽</b>`
      : `Сектор: <b>${escapeHtml(tag)}</b> · Цена: <b>${money(price)} ₽</b>`;
  }

  function openModal(data){
    $('pm_title').textContent = data.title;
    $('pm_meta').innerHTML = data.meta;
    $('pm_img').src = data.img;
    $('pm_desc').textContent = data.desc;
    $('pm_story_title').textContent = data.storyTitle;
    $('pm_story').textContent = data.story;
    $('pm_more').href = data.moreHref;

    // ингредиенты
    const items = Array.isArray(data.ingredients) ? data.ingredients : [];
    $('pm_ing').innerHTML = data.loading
      ? '<li>Загружаем состав…</li>'
      : (items.slice(0, 4).map(x => `<li>${escapeHtml(x)}</li>`).join('') || '<li>Состав уточняется на месте.</li>');

    // аллергены
    const allEl = $('pm_all');
    const alls = Array.isArray(data.allergens) ? data.allergens : [];
    if (alls.length) {
      allEl.classList.remove('hidden');
      allEl.innerHTML = '<b>Аллергены:</b> ' + escapeHtml(alls.join(', ')) + '.';
    } else {
      allEl.classList.add('hidden');
      allEl.textContent = '';
    }

    // совет PIT STOP
    $('pm_pair').textContent = data.pairing || FALLBACK_PAIRING;

    modal.classList.add('active');
    modal.setAttribute('aria-hidden', 'false');
  }

  function closeModal(){
    modal.classList.remove('active');
    modal.setAttribute('aria-hidden', 'true');
  }

  $('pmClose').addEventListener('click', closeModal);
  modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

  async function fetchDetails(slug){
    const res = await fetch(urlFor(API_URL, slug), { headers: { 'Accept': 'application/json' } });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error('bad response');
    return data;
  }

  document.querySelectorAll('.js-product-open').forEach(el => {
    el.addEventListener('click', async () => {
      const d0 = el.dataset;
      const type = d0.type;
      const tag0 = (type === 'coffee') ? 'Поворот' : 'Прямая';

      // быстрый «скелет» сразу, чтобы интерфейс не молчал
      openModal({
        title: d0.name,
        meta: metaHtml(type, tag0, d0.intensity, d0.price),
        img: IMG_BASE + (d0.img || 'espresso.jpg'),
        desc: d0.desc,
        storyTitle: (type === 'coffee') ? 'Легенда сектора' : 'Легенда участка',
        story: 'Загружаем детали…',
        moreHref: urlFor(PRODUCT_URL, d0.slug),
        loading: true
      });

      try {
        const d = await fetchDetails(d0.slug);
        const tag = d.tag || tag0;
        const storyArr = Array.isArray(d.story) ? d.story : [];

        openModal({
          title: d.name + ' · ' + tag,
          meta: metaHtml(d.type, tag, d.intensity, d.price),
          img: IMG_BASE + (d.image || d0.img || 'espresso.jpg'),
          desc: d.description || d0.desc,
          storyTitle: d.story_title || ((d.type === 'coffee') ? 'Легенда сектора' : 'Легенда участка'),
          story: storyArr.length ? storyArr[0] : 'Короткая легенда доступна на странице товара.',
          moreHref: d.product_url || urlFor(PRODUCT_URL, d0.slug),
          ingredients: d.ingredients,
          allergens: d.allergens,
          pairing: d.pairing
        });
      } catch (e) {
        // оставляем скелет, ссылка «ПОДРОБНЕЕ» всё равно работает
        $('pm_story').textContent = 'Подробности доступны на странице позиции.';
        $('pm_ing').innerHTML = '<li>Состав уточняется на месте.</li>';
      }
    });
  });
})();
