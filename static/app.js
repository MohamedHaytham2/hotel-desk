const roomsEl = document.getElementById('rooms');
const listEl = document.getElementById('list');
const outEl = document.getElementById('out');
const noteEl = document.getElementById('note');
const runBtn = document.getElementById('run');
const cin = document.getElementById('cin');
const cout = document.getElementById('cout');

let lang = 'en';
let lastRows = [];

const T = {
  en: {
    mark: 'Layla',
    sub: 'Front desk · 6 rooms',
    from: 'From',
    to: 'To',
    rooms_h: 'Rooms for those nights',
    race_h: 'The double-booking test',
    lead: '30 guests try to book the same room at the same instant. The old way checks the room first and writes the booking after.',
    run: 'Run the test',
    running: 'Running…',
    again: 'Run it again',
    last_h: 'Latest bookings',
    no_bookings: 'No bookings yet',
    night: 'night',
    book: 'Book',
    taken: 'Taken',
    guest: 'Desk guest',
    kind: { 'فردية': 'Single', 'مزدوجة': 'Double', 'جناح': 'Suite' },
    err: { 'الليلة محجوزة بالفعل': 'That night is already taken', 'طلب ناقص': 'The request is incomplete' },
    naive: 'The old way',
    safe: 'With a database constraint',
    sameNight: (n, d) => `${n} guests on the same night · ${d} nights double-booked`,
    raceNote: (b) => `${b.threads} attempts at the same instant, ${b.safe.refused} refused because the night was gone.`,
  },
  ar: {
    mark: 'ليلة',
    sub: 'مكتب استقبال · ٦ غرف',
    from: 'من',
    to: 'إلى',
    rooms_h: 'الغرف في التواريخ دي',
    race_h: 'اختبار الليلة الواحدة',
    lead: '٣٠ ضيف بيحاولوا يحجزوا نفس الغرفة في نفس اللحظة. الطريقة القديمة بتفحص الغرفة الأول وبعدين بتكتب الحجز.',
    run: 'شغّل الاختبار',
    running: 'بيشتغل…',
    again: 'شغّل الاختبار تاني',
    last_h: 'آخر الحجوزات',
    no_bookings: 'مفيش حجوزات لسه',
    night: 'ليلة',
    book: 'احجز',
    taken: 'محجوزة',
    guest: 'ضيف المكتب',
    kind: {},
    err: {},
    naive: 'الطريقة القديمة',
    safe: 'بالقيد في قاعدة البيانات',
    sameNight: (n, d) => `${n} ضيف على نفس الليلة · ${d} ليالي متكررة`,
    raceNote: (b) => `${b.threads} محاولة في نفس اللحظة، ${b.safe.refused} اترفضوا لأن الليلة اتاخدت.`,
  },
};

const t = (k) => T[lang][k];

function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; }

async function loadRooms() {
  const res = await fetch(`/api/rooms?in=${cin.value}&out=${cout.value}`);
  const body = await res.json();
  roomsEl.textContent = '';
  body.rooms.forEach((room) => {
    const card = el('div', 'room');
    card.append(el('b', '', room.id));
    card.append(el('span', '', (lang === 'en' ? (T.en.kind[room.kind] || room.kind) : room.kind)));
    card.append(el('div', 'price', lang === 'en' ? `EGP ${room.price} / night` : `${room.price} ج.م / ليلة`));
    if (room.free) {
      const btn = el('button', '', t('book'));
      btn.addEventListener('click', () => book(room.id));
      card.append(btn);
    } else {
      card.append(el('div', 'taken', t('taken')));
    }
    roomsEl.append(card);
  });
}

async function book(roomId) {
  const res = await fetch('/api/book', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ room: roomId, guest: t('guest'), check_in: cin.value, check_out: cout.value }),
  });
  const body = await res.json();
  if (body.error) { noteEl.textContent = T[lang].err[body.error] || body.error; return; }
  drawBookings(body.rows);
  loadRooms();
}

function drawBookings(rows) {
  lastRows = rows;
  listEl.textContent = '';
  if (!rows.length) { listEl.append(el('li', 'empty', t('no_bookings'))); return; }
  rows.slice(0, 6).forEach((row) => {
    const li = el('li');
    li.append(el('span', '', lang === 'en'
      ? `Room ${row.room} · ${row.check_in} → ${row.check_out}`
      : `غرفة ${row.room} · ${row.check_in} ← ${row.check_out}`));
    li.append(el('span', 'who', row.guest));
    listEl.append(li);
  });
}

let lastRace = null;

function drawRace(body) {
  lastRace = body;
  outEl.textContent = '';
  const naive = el('div', 'bad');
  naive.append(el('i', '', t('naive')));
  naive.append(el('b', '', String(body.naive.accepted)));
  naive.append(el('i', '', T[lang].sameNight(body.naive.accepted, body.naive.double_nights)));
  const safe = el('div', 'good');
  safe.append(el('i', '', t('safe')));
  safe.append(el('b', '', String(body.safe.accepted)));
  safe.append(el('i', '', T[lang].sameNight(body.safe.accepted, body.safe.double_nights)));
  outEl.append(naive, safe);
  noteEl.textContent = T[lang].raceNote(body);
}

runBtn.addEventListener('click', async () => {
  runBtn.disabled = true;
  runBtn.textContent = t('running');
  outEl.textContent = '';
  const res = await fetch('/api/race', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ threads: 30, work_ms: 2 }) });
  drawRace(await res.json());
  runBtn.disabled = false;
  runBtn.textContent = t('again');
});

function applyLang(next) {
  lang = next;
  const html = document.documentElement;
  html.lang = lang;
  html.dir = lang === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('.langs button').forEach((b) => b.classList.toggle('on', b.dataset.lang === lang));
  document.querySelectorAll('[data-i18n]').forEach((node) => {
    const key = node.dataset.i18n;
    if (typeof T[lang][key] === 'string') node.textContent = T[lang][key];
  });
  runBtn.textContent = lastRace ? t('again') : t('run');
  loadRooms();
  drawBookings(lastRows);
  if (lastRace) drawRace(lastRace);
}

document.querySelectorAll('.langs button').forEach((b) => b.addEventListener('click', () => applyLang(b.dataset.lang)));

[cin, cout].forEach((input) => input.addEventListener('change', loadRooms));
loadRooms();
drawBookings([]);
