const roomsEl = document.getElementById('rooms');
const listEl = document.getElementById('list');
const outEl = document.getElementById('out');
const noteEl = document.getElementById('note');
const runBtn = document.getElementById('run');
const cin = document.getElementById('cin');
const cout = document.getElementById('cout');

function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; }

async function loadRooms() {
  const res = await fetch(`/api/rooms?in=${cin.value}&out=${cout.value}`);
  const body = await res.json();
  roomsEl.textContent = '';
  body.rooms.forEach((room) => {
    const card = el('div', 'room');
    card.append(el('b', '', room.id));
    card.append(el('span', '', room.kind));
    card.append(el('div', 'price', `${room.price} ج.م / ليلة`));
    if (room.free) {
      const btn = el('button', '', 'احجز');
      btn.addEventListener('click', () => book(room.id));
      card.append(btn);
    } else {
      card.append(el('div', 'taken', 'محجوزة'));
    }
    roomsEl.append(card);
  });
}

async function book(roomId) {
  const res = await fetch('/api/book', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ room: roomId, guest: 'ضيف المكتب', check_in: cin.value, check_out: cout.value }),
  });
  const body = await res.json();
  if (body.error) { noteEl.textContent = body.error; return; }
  drawBookings(body.rows);
  loadRooms();
}

function drawBookings(rows) {
  listEl.textContent = '';
  if (!rows.length) { listEl.append(el('li', 'empty', 'مفيش حجوزات لسه')); return; }
  rows.slice(0, 6).forEach((row) => {
    const li = el('li');
    li.append(el('span', '', `غرفة ${row.room} · ${row.check_in} ← ${row.check_out}`));
    li.append(el('span', 'who', row.guest));
    listEl.append(li);
  });
}

function drawRace(body) {
  outEl.textContent = '';
  const naive = el('div', 'bad');
  naive.append(el('i', '', 'الطريقة القديمة'));
  naive.append(el('b', '', String(body.naive.accepted)));
  naive.append(el('i', '', `ضيف على نفس الليلة · ${body.naive.double_nights} ليالي متكررة`));
  const safe = el('div', 'good');
  safe.append(el('i', '', 'بالقيد في قاعدة البيانات'));
  safe.append(el('b', '', String(body.safe.accepted)));
  safe.append(el('i', '', `ضيف · ${body.safe.double_nights} ليالي متكررة`));
  outEl.append(naive, safe);
  noteEl.textContent = `${body.threads} محاولة في نفس اللحظة، ${body.safe.refused} اترفضوا لأن الليلة اتاخدت.`;
}

runBtn.addEventListener('click', async () => {
  runBtn.disabled = true;
  runBtn.textContent = 'بيشتغل…';
  outEl.textContent = '';
  const res = await fetch('/api/race', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ threads: 30, work_ms: 2 }) });
  drawRace(await res.json());
  runBtn.disabled = false;
  runBtn.textContent = 'شغّل الاختبار تاني';
});

[cin, cout].forEach((input) => input.addEventListener('change', loadRooms));
loadRooms();
drawBookings([]);
