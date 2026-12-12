(function(){
  function stripLinks(s){
    if (!s) return '';
    s = s.replace(/<\s*a[^>]*>/gi, '').replace(/<\s*\/\s*a\s*>/gi, '');
    s = s.replace(/https?:\/\/\S+/gi, '');
    s = s.replace(/www\.\S+/gi, '');
    s = s.replace(/\b[\w-]+\.(ru|com|net|org|io|me|info|biz|dev)\S*/gi, '');
    return s.trim();
  }

  async function loadCaptcha(){
    const box = document.getElementById('captchaBox');
    if (!box) return;
    // адрес подставляет Django: data-url="{% url 'reviews_captcha' %}"
    const url = box.dataset.url || '/reviews/captcha/';
    try{
      const res = await fetch(url, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' });
      const data = await res.json();
      if (data && data.ok && data.svg){
        box.innerHTML = data.svg;
      }else{
        box.textContent = 'CAPTCHA';
      }
    }catch(e){
      box.textContent = 'CAPTCHA';
    }
  }

  $(function(){
    if (!$('#reviewForm').length) return;

    // первая картинка капчи уже отрисована сервером; если её нет — запрашиваем
    if (!$('#captchaBox').children().length) loadCaptcha();

    $('#regenCaptcha').on('click', function(e){
      e.preventDefault();
      loadCaptcha();
    });

    $('#reviewForm').on('submit', function(){
      // очищаем ссылки перед отправкой на сервер
      const textEl = $('#rText');
      const cleaned = stripLinks(textEl.val().trim());
      textEl.val(cleaned);
      // форму НЕ блокируем — пусть отправляется на сервер
    });
  });
})();
