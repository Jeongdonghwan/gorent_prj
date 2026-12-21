// 좁은 화면의 메뉴 버튼
document.addEventListener('click', function (e) {
  var btn = e.target.closest('.menu-btn');
  if (!btn) return;
  var open = document.getElementById(btn.getAttribute('aria-controls')).classList.toggle('open');
  btn.setAttribute('aria-expanded', open);
});

// 중복 제출 방지: 한 번 누르면 제출 버튼을 잠근다(서버에서도 한 번 더 막는다)
document.addEventListener('submit', function (e) {
  var buttons = e.target.querySelectorAll('button[type=submit]');
  setTimeout(function () { buttons.forEach(function (b) { b.disabled = true; }); }, 0);
});
window.addEventListener('pageshow', function () {
  document.querySelectorAll('button[type=submit]').forEach(function (b) { b.disabled = false; });
});

// 삭제처럼 되돌릴 수 없는 버튼: data-confirm="물어볼 말"
document.addEventListener('click', function (e) {
  var btn = e.target.closest('[data-confirm]');
  if (btn && !window.confirm(btn.getAttribute('data-confirm'))) e.preventDefault();
});

// 화면에 들어올 때 올라오는 효과: 보이는 순간 .in 을 붙인다 (CSS 가 움직임 담당)
if ('IntersectionObserver' in window) {
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) return;
      en.target.classList.add('in'); io.unobserve(en.target);
      // 다 올라온 뒤에는 지연을 지워, 마우스 올림 효과가 늦지 않게 한다
      en.target.addEventListener('transitionend', function () { this.style.transitionDelay = ''; }, { once: true });
    });
  }, { threshold: 0.12 });
  document.querySelectorAll('.sec-head,.cls-rail,.info,.talk,.steps-head,.step,.strip-item,.car').forEach(function (el, i) {
    el.classList.add('reveal');
    el.style.transitionDelay = (i % 5) * 70 + 'ms';   // 옆 칸과 조금씩 어긋나게
    io.observe(el);
  });
}
