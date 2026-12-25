// 종이를 뜯고, 가까운 고을부터 줄 세우고, 날씨를 물어보고, 약속장을 주고받는 일.
// 화면에 보이는 내용은 모두 미리 만들어 둔 HTML이고, 이 파일이 없어도 링크로 넘겨 볼 수 있다.

const html = document.documentElement
const root = new URL(html.dataset.root || './', document.baseURI)
const $ = (s, el = document) => el.querySelector(s)
const $$ = (s, el = document) => [...el.querySelectorAll(s)]

// ── 날짜 (한국 시간, 'YYYY-MM-DD' 문자열로 다룬다) ──

const today = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10)
const plus = (iso, n) => new Date(Date.parse(iso) + n * 864e5).toISOString().slice(0, 10)
const apart = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5)
const dayOf = iso => +iso.slice(8)
const weekday = iso => '일월화수목금토'[new Date(iso).getUTCDay()]
const short = iso => `${+iso.slice(5, 7)}월 ${dayOf(iso)}일`
const long = iso => `${short(iso)} ${weekday(iso)}요일`
const until = iso => ({ 0: '오늘', 1: '내일', 2: '모레' })[apart(today, iso)] ?? `${apart(today, iso)}일 뒤`
const isDate = s => /^\d{4}-\d\d-\d\d$/.test(s ?? '') && !Number.isNaN(Date.parse(s))
const opens = (days, iso) => days.includes(dayOf(iso) % 10) && dayOf(iso) !== 31
const inkOf = (iso, holidays) => {
  const w = new Date(iso).getUTCDay()
  return `ink-${w === 0 || holidays.includes(iso) ? 'red' : w === 6 ? 'blue' : 'black'}`
}

// ── 잔일 ──

const store = {
  get(key, otherwise) {
    try { return JSON.parse(localStorage.getItem(`jangnal.${key}`)) ?? otherwise } catch { return otherwise }
  },
  set(key, value) {
    try { localStorage.setItem(`jangnal.${key}`, JSON.stringify(value)) } catch { /* 저장을 막아 둔 브라우저 */ }
  },
}

async function ask(url, limit, kind) {
  const stop = new AbortController()
  const timer = setTimeout(() => stop.abort(), limit)
  try {
    const r = await fetch(url, { signal: stop.signal })
    if (!r.ok) throw Object.assign(new Error(`HTTP ${r.status}`), { status: r.status })
    return await r[kind]()
  } finally {
    clearTimeout(timer)
  }
}

let toastTimer
function say(text) {
  const el = $('#say')
  el.textContent = text
  el.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => el.classList.remove('show'), 3200)
}

function button(text, onclick) {
  const b = document.createElement('button')
  b.type = 'button'
  b.textContent = text
  b.onclick = onclick
  return b
}

// 날짜 고르는 종잇조각들
function chips(list, dates, holidays, choose) {
  list.replaceChildren(...dates.map(date => {
    const li = document.createElement('li'), b = button('', () => choose(date))
    b.className = `chip ${inkOf(date, holidays)}`
    b.dataset.date = date
    b.innerHTML = `<b>${dayOf(date)}</b><span>${+date.slice(5, 7)}월 ${weekday(date)}</span>`
    li.append(b)
    return li
  }))
}
const press = (list, date) => $$('.chip', list).forEach(b => b.setAttribute('aria-pressed', b.dataset.date === date))

// 보내기. 휴대폰은 공유 창, 컴퓨터는 복사. 둘 다 막혔으면 false
async function hand(title, text, url) {
  if (navigator.share && matchMedia('(pointer: coarse)').matches) {
    try {
      await navigator.share({ title, text, url })
      return true
    } catch (e) {
      if (e.name === 'AbortError') return null // 보내기를 그만둠
    }
  }
  try {
    await navigator.clipboard.writeText(`${text}\n${url}`)
    say('보낼 말을 복사했습니다. 대화창에 붙여 넣으세요.')
    return true
  } catch {
    return false
  }
}

function km(a, b) {
  const rad = x => x * Math.PI / 180
  const h = Math.sin(rad(b[0] - a[0]) / 2) ** 2 + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(rad(b[1] - a[1]) / 2) ** 2
  return Math.round(12742 * Math.asin(Math.sqrt(h)))
}

// 뜯어 온 종이의 링크는 그 페이지를 기준으로 풀어 둔다. 주소창을 바꿔도 링크가 틀어지지 않는다.
function fixLinks(el, base) {
  for (const a of $$('[href]', el)) {
    const to = a.getAttribute('href')
    if (!to.startsWith('#')) a.setAttribute('href', new URL(to, base).href)
  }
}

// 손으로 친 동그라미 (100×100 칸)
function circlePath() {
  const at = i => {
    const a = -2 + i * 2 * Math.PI * 1.08 / 14
    const r = 44 + (i * 37 % 11) / 3 - 2 + i * .2
    return [50 + r * Math.cos(a) * 1.08, 50 + r * Math.sin(a) * .94]
  }
  const p = Array.from({ length: 15 }, (_, i) => at(i))
  let d = `M${p[0].map(n => n.toFixed(1)).join(' ')}`
  for (let i = 1; i < p.length - 1; i++) {
    d += ` Q${p[i].map(n => n.toFixed(1)).join(' ')} ${((p[i][0] + p[i + 1][0]) / 2).toFixed(1)} ${((p[i][1] + p[i + 1][1]) / 2).toFixed(1)}`
  }
  return d
}
const ring = () => `<svg class="ring" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${circlePath()}"/></svg>`

// ── 날씨 ──

const SKY = [[0, '맑음'], [2, '구름 조금'], [3, '흐림'], [48, '안개'], [57, '이슬비'], [67, '비'], [77, '눈'], [82, '소나기'], [86, '소낙눈'], [99, '천둥 치는 비']]

async function weather(p, { label, lat, lng }, date) {
  const me = p.asked = (p.asked ?? 0) + 1 // 답이 오기 전에 다른 날을 고르면 앞의 답은 버린다
  if (!lat) return
  if (apart(today, date) > 15) {
    p.textContent = '날씨는 보름 앞까지만 물어볼 수 있습니다.'
    return
  }
  p.textContent = `${label} 날씨를 묻는 중입니다.`
  const slow = setTimeout(() => { if (me === p.asked) p.textContent = '날씨 답이 늦습니다. 장날은 그대로이니 먼저 보셔도 됩니다.' }, 2500)
  try {
    const q = new URLSearchParams({
      latitude: lat, longitude: lng, timezone: 'Asia/Seoul', start_date: date, end_date: date,
      daily: 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum',
    })
    const { daily } = await ask(`https://api.open-meteo.com/v1/forecast?${q}`, 8000, 'json')
    if (me !== p.asked) return
    const code = daily?.weather_code?.[0]
    if (code == null) throw new Error('빈 예보')
    const wet = daily.precipitation_sum?.[0] ?? 0
    p.textContent = `그날 ${label} 날씨: ${SKY.find(([top]) => code <= top)[1]}, ${Math.round(daily.temperature_2m_min[0])}도에서 ${Math.round(daily.temperature_2m_max[0])}도.`
      + (wet >= 1 ? ` 비나 눈이 ${Math.round(wet)}mm 옵니다. 궂은 날에는 장이 작게 서거나 쉴 수 있습니다.` : '')
  } catch {
    if (me === p.asked) p.replaceChildren('날씨를 못 물어봤습니다. 장날은 그대로입니다.', button('다시 묻기', () => weather(p, { label, lat, lng }, date)))
  } finally {
    clearTimeout(slow)
  }
}

// ── 일력 ──

function calendar() {
  const desk = $('#desk'), stack = $('#stack'), stuck = $('#stuck'), when = $('#when'), from = $('#from')
  const { first, last } = desk.dataset
  const isHome = document.body.classList.contains('home')
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
  const pages = new Map()
  let busy = false

  const sheet = () => $('.sheet:not(.going)', stack)
  const shown = () => sheet().dataset.date
  const urlOf = date => new URL(`day/${date}/`, root).href

  // 그날 페이지를 가져와 종이와 장부만 떼어 낸다
  function page(date) {
    const url = urlOf(date)
    if (!pages.has(url)) {
      pages.set(url, ask(url, 9000, 'text').then(text => {
        const doc = new DOMParser().parseFromString(text, 'text/html')
        if (!$('.sheet', doc)) throw new Error('일력이 아닌 응답')
        fixLinks(doc, url)
        return { url, title: doc.title, sheet: $('.sheet', doc), ledger: $('#ledger', doc), intro: $('.intro', doc), bits: $('.bits', doc) }
      }).catch(e => { pages.delete(url); throw e }))
    }
    return pages.get(url)
  }

  function trouble(text, again) {
    stuck.replaceChildren(text, ...(again ? [button('다시 뜯기', again)] : []))
    stuck.hidden = false
  }

  async function show(date, { tear = false, push = true, fall = -60 } = {}) {
    if (busy || date === shown()) return
    if (date < first || date > last) {
      trouble(date > last ? `${short(date)}은 아직 인쇄 전입니다. ${short(last)}까지 넘겨 볼 수 있습니다.` : `${short(date)}은 이미 뜯어낸 날입니다.`)
      when.value = shown()
      return
    }
    busy = true
    const slow = setTimeout(() => trouble('종이가 뻑뻑합니다. 조금만 기다려 주세요.'), 1500)
    try {
      const p = await page(date)
      stuck.hidden = true
      const old = sheet(), fresh = document.importNode(p.sheet, true)
      old.before(fresh)
      if (tear && !calm) {
        old.style.setProperty('--fall', `${fall}px`)
        old.style.setProperty('--spin', `${fall < 0 ? -19 : 19}deg`)
        old.classList.add('going')
        old.inert = true
        setTimeout(() => old.remove(), 720)
      } else {
        old.remove()
      }
      $('.bits', stack).replaceWith(document.importNode(p.bits, true))
      $('#ledger').replaceWith(document.importNode(p.ledger, true))
      if (!isHome) $('.intro').replaceWith(document.importNode(p.intro, true))
      document.body.dataset.cycle = fresh.dataset.cycle
      stack.style.setProperty('--left', apart(date, `${date.slice(0, 4)}-12-31`))
      document.title = p.title
      if (push) history.pushState({ date }, '', p.url)
      dress()
    } catch (e) {
      sheet().style.transform = ''
      trouble(e.name === 'AbortError' ? '종이가 덜 뜯겼습니다. 연결이 느린 것 같습니다.' : navigator.onLine ? '종이가 덜 뜯겼습니다.' : '인터넷이 끊겨 다음 장을 못 뜯었습니다.',
        () => { stuck.hidden = true; show(date, { tear, push, fall }) })
    } finally {
      clearTimeout(slow)
      busy = false
    }
  }

  // ── 종이 한 장을 이 사람에게 맞춘다 ──

  function setPick(row) {
    const s = sheet(), name = $('.row-name', row)
    const link = $('.pick-name a', s)
    link.textContent = name.textContent
    link.parentElement.classList.toggle('long', name.textContent.length > 4)
    const to = new URL(name.href)
    to.searchParams.set('d', shown())
    link.href = $('.btn.go', s).href = to.href
    $('.pair', s).href = $('.row-meet', row).href
    // 장 이름은 두 줄까지. 나머지는 한 줄로 묶는다 (parts.html의 markets와 같은 모양)
    const markets = $$('.row-market > span', row)
    const lines = markets.slice(0, 2).map(m => {
      const li = document.createElement('li'), b = document.createElement('b')
      b.textContent = m.textContent
      li.append(b)
      if (m.dataset.since) {
        const span = document.createElement('span')
        span.textContent = `${m.dataset.since}년부터`
        li.append(span)
      }
      return li
    })
    if (markets.length > 2) {
      const li = document.createElement('li')
      li.className = 'more'
      li.textContent = `${markets.slice(2).map(m => m.textContent).join(', ')}도 함께 섭니다`
      lines.push(li)
    }
    $('.pick-markets', s).replaceChildren(...lines)
    $('.pick-line', s).textContent = row.dataset.line
    const count = $('.row-count', row), stamp = $('.stamp', s)
    if (count) { // 셀 답변이 없는 주에는 횟수도 도장도 없다
      const n = +row.dataset.called, wide = `${n}`.length, num = $('.num', stamp)
      $('.press a', s).href = count.href
      $('.press a', s).textContent = count.title
      stamp.classList.toggle('none', n === 0)
      stamp.setAttribute('aria-label', `AI가 부른 횟수 ${n}번`)
      num.textContent = n
      num.setAttribute('class', `num digits${wide}`)
      num.setAttribute('y', { 1: 85, 2: 85, 3: 79 }[wide] ?? 74)
    }
    $$('.row.now').forEach(r => r.classList.remove('now'))
    row.classList.add('now')
  }

  // 손으로 적은 것: 둘이 정한 약속이 먼저, 그다음 동그라미 쳐 둔 장
  function mine(date) {
    const out = store.get('promises', []).filter(p => p.date === date).map(p => {
      const a = document.createElement('a')
      a.href = promiseLink(p)
      a.textContent = `둘이 ${p.call}, ${p.time}`
      return a
    })
    return [...out, ...store.get('circles', []).filter(c => opens(c.days, date)).map(c => document.createTextNode(c.name))]
  }

  function dress() {
    const s = sheet(), date = shown(), spot = store.get('from', null)
    $$('#ledger .rows').forEach(list => {
      const rows = $$('.row', list)
      rows.forEach((r, i) => { r.dataset.i ??= i })
      const far = r => spot && r.dataset.lat ? km([spot.lat, spot.lng], [+r.dataset.lat, +r.dataset.lng]) : null
      rows.forEach(r => { $('.km', r).textContent = far(r) == null ? '' : ` · 직선 ${far(r)}km` })
      rows.sort((a, b) => spot ? (far(a) ?? 9e9) - (far(b) ?? 9e9) : a.dataset.i - b.dataset.i)
      list.append(...rows)
    })

    const all = $$('#ledger .row'), quiet = $$('#ledger .quiet .row')
    const choices = quiet.length > 2 ? quiet : all.slice(0, 5)
    const now = choices.find(r => r.dataset.town === $('.pick', s).dataset.town)
    setPick(spot || !now ? choices[0] : now)
    const other = $('.other', s)
    other.hidden = choices.length < 2
    other.onclick = () => {
      const i = choices.findIndex(r => r.classList.contains('now'))
      setPick(choices[(i + 1) % choices.length])
    }

    const notes = mine(date)
    if (notes.length) {
      $('.numeral', s).insertAdjacentHTML('beforeend', ring())
      const p = document.createElement('p')
      p.className = 'mine'
      p.append(...notes.flatMap((x, i) => i ? [', ', x] : [x]))
      $('.weekday', s).after(p)
    }

    const tear = $('a.tear', s)
    if (tear) tear.onclick = e => { e.preventDefault(); show(plus(date, 1), { tear: true }) }
    const back = $('.back')
    back.hidden = date <= first
    back.href = urlOf(plus(date, -1))
    back.onclick = e => { e.preventDefault(); show(plus(date, -1)) }
    when.value = date
    if (date < last) (window.requestIdleCallback ?? setTimeout)(() => page(plus(date, 1)).catch(() => {}))
  }

  // ── 바로 가기 ──

  const w = new Date(today).getUTCDay(), sat = plus(today, (6 - w + 7) % 7)
  const jumps = { 0: today, sat, sun: w === 0 ? today : plus(sat, 1) }
  for (const a of $$('[data-jump]')) {
    const date = jumps[a.dataset.jump]
    a.href = urlOf(date)
    a.onclick = e => { e.preventDefault(); show(date) }
  }
  when.onchange = () => when.value && show(when.value)
  addEventListener('popstate', () => {
    const m = location.pathname.match(/day\/(\d{4}-\d\d-\d\d)\/?$/)
    show(m ? m[1] : today, { push: false })
  })
  addEventListener('keydown', e => {
    if (e.target.closest?.('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey) return
    if (e.key === 'ArrowRight') show(plus(shown(), 1), { tear: true })
    if (e.key === 'ArrowLeft') show(plus(shown(), -1))
  })

  // ── 떠나는 곳 ──

  const saved = store.get('from', null)
  if (saved) {
    const same = [...from.options].find(o => o.value === `${saved.lat},${saved.lng}`)
    from.value = same ? same.value : 'here'
  }
  from.onchange = () => {
    if (!from.value) {
      store.set('from', null)
      return dress()
    }
    if (from.value !== 'here') {
      const [lat, lng] = from.value.split(',').map(Number)
      store.set('from', { name: from.selectedOptions[0].text, lat, lng })
      return dress()
    }
    if (!navigator.geolocation) return say('이 브라우저는 자리를 알려 주지 않습니다. 도시를 골라 주세요.')
    say('지금 자리를 묻는 중입니다.')
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        // 동네까지는 필요 없어 1km쯤으로 뭉뚱그려 이 기기에만 둔다
        store.set('from', { name: '내 자리', lat: +coords.latitude.toFixed(2), lng: +coords.longitude.toFixed(2) })
        dress()
      },
      () => { from.value = ''; say('자리를 알 수 없습니다. 도시를 골라 주세요.') },
      { timeout: 9000, maximumAge: 6e5 },
    )
  }

  // ── 손으로 뜯기: 옆으로 민다 ──

  let grip = null
  stack.addEventListener('pointerdown', e => {
    if (e.button || busy || e.target.closest('button')) return
    grip = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, on: false }
  })
  stack.addEventListener('pointermove', e => {
    if (!grip || e.pointerId !== grip.id) return
    grip.dx = e.clientX - grip.x
    if (!grip.on) {
      if (Math.abs(grip.dx) < 9 || Math.abs(grip.dx) < Math.abs(e.clientY - grip.y)) return
      grip.on = true
      stack.setPointerCapture(grip.id)
      sheet().classList.add('held')
    }
    sheet().style.transformOrigin = '50% 0'
    sheet().style.transform = `translateX(${grip.dx * .35}px) rotate(${grip.dx * -.02}deg)`
  })
  const letGo = () => {
    if (!grip) return
    const { on, dx } = grip
    grip = null
    if (!on) return
    const s = sheet()
    s.classList.remove('held')
    if (Math.abs(dx) > 84 && shown() < last) return show(plus(shown(), 1), { tear: true, fall: Math.sign(dx) * 120 })
    s.classList.add('back')
    s.style.transform = ''
    setTimeout(() => s.classList.remove('back'), 260)
  }
  stack.addEventListener('pointerup', letGo)
  stack.addEventListener('pointercancel', letGo)
  stack.addEventListener('dragstart', e => e.preventDefault())
  stack.addEventListener('click', e => {
    if (Math.abs(sheet().getBoundingClientRect().left - stack.getBoundingClientRect().left) > 9) e.preventDefault()
  }, true)

  // 가장 가까운 약속 하나를 일력 밑에 붙여 둔다
  const next = store.get('promises', []).filter(p => p.date >= today).sort((a, b) => a.date < b.date ? -1 : 1)[0]
  if (next) {
    const a = document.createElement('a'), span = document.createElement('span')
    a.href = promiseLink(next)
    a.textContent = `${short(next.date)} ${next.time}, 둘이 ${next.call}`
    span.textContent = `${until(next.date)}. ${next.set ? '둘 다 가기로 했습니다' : '약속장을 보냈고 답을 기다립니다'}`
    $('#promise').append(a, span)
    $('#promise').hidden = false
  }

  dress()
  if (isHome && shown() !== today) show(today, { push: false })
  // 사이트가 며칠째 다시 만들어지지 않으면 HTML에 적어 둔 알림도 없다. 그때는 여기서 알린다
  if (!$('.notice') && apart(html.dataset.week, today) >= 9) {
    trouble(`새 측정이 나왔을 때지만 아직 옮겨 싣지 못했습니다. 지금 보이는 횟수는 ${short(html.dataset.week)} 주에 센 것입니다.`)
  }
}

// ── 고을 ──

function town() {
  const el = $('#town'), { label, lat, lng } = el.dataset
  const markets = $$('.market', el).map(m => ({ ...m.dataset, days: m.dataset.days.split(',').map(Number), el: m })).sort((a, b) => a.since - b.since)
  const spot = store.get('from', null)
  if (spot && lat) $('.town-full').append(` · ${spot.name}에서 직선 ${km([spot.lat, spot.lng], [+lat, +lng])}km`)
  if (!markets.length) return

  // 사이트를 만든 날이 아니라 여는 날을 기준으로 다음 장날을 다시 꼽는다
  const want = new URLSearchParams(location.search).get('d')
  const coming = new Map()
  for (let d = isDate(want) && want >= today ? want : today; coming.size < 5; d = plus(d, 1)) {
    const open = markets.filter(m => opens(m.days, d))
    if (open.length) coming.set(d, open)
  }
  const list = $('#coming'), which = $('#which'), gcal = $('#gcal')

  // 고른 날짜와 장이 약속장, 길찾기, 달력에 그대로 실린다
  function head(date, m) {
    $('#pair').href = new URL(`meet/${m.id}/#${date}`, root).href
    $('#route').href = roadLink(m)
    const to = new URL(gcal.href)
    to.searchParams.set('text', `${m.call} 가는 날`)
    to.searchParams.set('dates', `${date}/${plus(date, 1)}`.replaceAll('-', ''))
    to.searchParams.set('location', m.address)
    gcal.href = to.href
  }

  function choose(date) {
    const open = coming.get(date)
    press(list, date)
    $('#plan-say').textContent = `${long(date)}(${until(date)}), ${open.map(m => m.name).join(' · ')}`
    which.hidden = open.length < 2
    which.replaceChildren(...open.map((m, i) => {
      const box = document.createElement('label'), input = document.createElement('input'), name = document.createElement('span')
      Object.assign(input, { type: 'radio', name: 'which', value: m.id, checked: i === 0, onchange: () => head(date, m) })
      name.textContent = m.name
      box.append(input, name)
      return box
    }))
    head(date, open[0])
    weather($('#weather'), { label, lat, lng }, date)
  }
  chips(list, [...coming.keys()], list.dataset.holidays.split(' '), choose)
  choose([...coming.keys()][0])

  for (const m of markets) {
    const b = $('.circle', m.el)
    const on = () => store.get('circles', []).some(c => c.id === m.id)
    const paint = () => {
      b.setAttribute('aria-pressed', on())
      b.textContent = on() ? '동그라미 지우기' : '내 일력에 동그라미'
    }
    b.hidden = false
    b.onclick = () => {
      const rest = store.get('circles', []).filter(c => c.id !== m.id)
      const adding = !on()
      store.set('circles', adding ? [...rest, { id: m.id, name: m.call, days: m.days }] : rest)
      paint()
      say(adding ? `${m.call} 장날마다 일력에 동그라미가 보입니다.` : '동그라미를 지웠습니다.')
    }
    paint()
  }
  const print = $('#print')
  print.hidden = false
  print.onclick = () => window.print()
}

const roadLink = m => m.lat
  ? `https://map.kakao.com/link/to/${encodeURIComponent(m.call)},${m.lat},${m.lng}`
  : `https://map.kakao.com/link/search/${encodeURIComponent(m.address)}`

// ── 약속장 ──
// 약속을 맡아 두는 서버는 없다. 날짜, 시각, 만날 곳, 답이 모두 주소에 적혀 있어 주소를 보내는 것이 곧 종이를 건네는 것이다.
//   ?say=come 같이 가자 / ?say=next&was=2026-12-26 그날은 어려우니 이날로 / ?say=yes 갈게요, 그리고 t=1000(시각) p=gate(만날 곳) #날짜

const promiseLink = p => new URL(`meet/${p.id}/?${new URLSearchParams({ say: p.set ? 'yes' : 'sent', t: p.t, p: p.p })}#${p.date}`, root).href

function meet() {
  const el = $('#meet'), { id, label, call, address, line, lat, lng } = el.dataset
  const days = el.dataset.days.split(',').map(Number), holidays = el.dataset.holidays.split(' ')
  const got = new URLSearchParams(location.search)
  const words = name => new Map($$(`[name=${name}]`).map(r => [r.value, r.nextElementSibling.textContent]))
  const times = words('t'), spots = words('p')
  const isDay = d => isDate(d) && opens(days, d)
  const coming = (n, d = today) => {
    const out = []
    for (; out.length < n; d = plus(d, 1)) if (opens(days, d)) out.push(d)
    return out
  }

  const asked = location.hash.slice(1)
  const plan = {
    date: isDay(asked) ? asked : coming(1)[0],
    t: times.has(got.get('t')) ? got.get('t') : '1000',
    p: spots.has(got.get('p')) ? got.get('p') : 'gate',
    was: isDay(got.get('was')) ? got.get('was') : '',
  }
  let state = ['come', 'next', 'yes', 'sent'].includes(got.get('say')) ? got.get('say') : 'make'
  let mineToSay = false // 내가 '갈게요'라고 했고 아직 답장을 안 보냄
  if (plan.date < today) {
    if (state === 'make') plan.date = coming(1)[0]
    else state = 'past'
  }

  const when = () => `${long(plan.date)} ${times.get(plan.t)}`
  const where = () => spots.get(plan.p)
  const titles = {
    make: () => ['둘이 이 장날 가기', '이대로 보내거나 밑에서 고치세요. 받은 사람은 같은 날을 달력에 넣거나, 다음 장날로 되보낼 수 있습니다.'],
    again: () => ['다음 장날로 되보내기', `${plan.was ? `${short(plan.was)} 대신 ` : ''}갈 수 있는 장날을 고르세요. 시각과 만날 곳은 그대로 갑니다.`],
    sent: () => ['반쪽을 보냈습니다', `상대가 ‘갈게요’로 답하면 두 반쪽이 맞습니다. 내 달력에도 ${short(plan.date)}을 넣어 두세요.`],
    come: () => [`${label} 장에 같이 가자는 약속장`, `${when()}, ${where()}에서 만나자고 합니다. 날짜 반쪽은 보낸 사람이 가지고 있습니다.`],
    next: () => ['다른 장날로 되보낸 약속장', `${plan.was ? `${short(plan.was)}은 어렵다고 합니다. ` : ''}${when()}는 어떤가요?`],
    yes: () => ['둘 다 갑니다', mineToSay ? '달력에 넣고, 보낸 사람에게 답장을 해 주세요.' : `${when()}, ${where()}에서 만납니다.`],
    past: () => ['지나간 장날입니다', `${short(plan.date)} 장은 지나갔습니다. 다음 장날을 골라 다시 보내 보세요.`],
  }

  // 미리 찍어 둔 장날보다 먼 날이면 첫 장을 베껴 날짜만 바꾼다
  function slip(date) {
    const ready = document.getElementById(date)
    if (ready) return ready
    const s = $('.slip', el).cloneNode(true)
    s.id = s.dataset.date = date
    s.className = `slip ${inkOf(date, holidays)}`
    for (const { children: [month, day, week] } of $$('.half', s)) {
      month.textContent = `${+date.slice(5, 7)}월`
      day.textContent = dayOf(date)
      week.textContent = `${weekday(date)}요일`
    }
    $$('.static', s).forEach(x => x.remove())
    $$('.slip', el).at(-1).after(s)
    return s
  }

  function draw() {
    const s = slip(plan.date), [title, text] = titles[state]()
    el.classList.add('live')
    el.dataset.state = state
    $$('.slip', el).forEach(x => x.classList.toggle('on', x === s))
    $('.slip-pen', s).textContent = `${times.get(plan.t)}, ${where()}에서`
    $('.gone', s).textContent = state === 'sent' ? '보낸 반쪽' : '보낸 사람이 가진 반쪽'
    $('.ring', s)?.remove()
    if (state === 'yes') $('.halves', s).insertAdjacentHTML('beforeend', ring())
    $('#meet-title').textContent = title
    $('#meet-say').textContent = text.replace(/(\d+월) (\d+일)/g, '$1\u00a0$2') // '1월 / 5일'로 줄이 갈리지 않게
    $('#make').hidden = state !== 'make'
    $('#answer').hidden = state !== 'come' && state !== 'next'
    $('#again').hidden = state !== 'again' && state !== 'past'
    $('#after').hidden = state !== 'sent' && state !== 'yes'
    $('#reply').hidden = !mineToSay
    $('#edit').hidden = state !== 'sent'
    $('#by-hand').hidden = true
    press(el, plan.date)
    $(`[name=t][value="${plan.t}"]`).checked = $(`[name=p][value="${plan.p}"]`).checked = true
    $('#to-google').href = googleLink()
    const sky = $('.slip-weather', s)
    if (state !== 'past' && !sky.asked) weather(sky, { label, lat, lng }, plan.date) // 시각만 바꿨을 때 또 묻지 않는다
  }

  // 화면이 바뀌면 맨 위의 종이부터 다시 보인다
  function go(to) {
    state = to
    draw()
    scrollTo(0, 0)
    $('#meet-title').focus({ preventScroll: true })
  }

  const link = kind => {
    const to = new URL(location.pathname, location.origin)
    to.search = new URLSearchParams({ say: kind, ...(kind === 'next' && { was: plan.was }), t: plan.t, p: plan.p })
    to.hash = plan.date
    return to.href
  }
  const letters = {
    come: () => `${when()}, 둘이 ${call} 갈래요? ${where()}에서 만나요. ${line}`,
    next: () => `${short(plan.was)}은 어려워요. 대신 ${when()} 장날은 어때요? ${call} ${where()}에서 만나요.`,
    yes: () => `갈게요. ${when()}, ${call} ${where()}에서 만나요.`,
  }
  async function send(kind) {
    const sent = await hand(`둘이 ${call} 가기`, letters[kind](), link(kind))
    if (sent === false) { // 공유도 복사도 막힌 브라우저: 손으로 옮길 수 있게 보여 준다
      $('#by-hand').hidden = false
      $('#by-hand input').value = link(kind)
      $('#by-hand input').select()
    }
    return sent
  }

  // 이 기기의 일력에 적어 둔다. 장마다 약속은 하나
  function keep(set) {
    const rest = store.get('promises', []).filter(p => p.id !== id && p.date >= today)
    store.set('promises', [...rest, { id, call, date: plan.date, t: plan.t, p: plan.p, time: times.get(plan.t), set }])
  }

  // ── 달력 ──

  const stamp = (hours = 0) => new Date(Date.parse(plan.date) + (+plan.t.slice(0, 2) + hours) * 36e5).toISOString().replace(/[-:]|\.\d+Z/g, '')
  const careful = `${call} ${days.map(d => d || 10).join('·')}일 장. 명절이나 궂은 날에는 장이 쉴 수 있으니 전날 확인하기.`
  function googleLink() {
    const to = new URL($('#to-google').href)
    to.searchParams.set('dates', `${stamp()}/${stamp(2)}`)
    to.searchParams.set('location', `${address} (${call} ${where()})`)
    to.searchParams.set('details', `${where()}에서 만나기. ${careful}\n${link('yes')}`)
    return to.href
  }
  function file() {
    const text = s => s.replace(/[\\;,]/g, '\\$&').replaceAll('\n', '\\n')
    // 달력 파일 규칙: 한 줄은 75바이트까지
    const fold = s => {
      let out = '', n = 0
      for (const c of s) {
        const size = new Blob([c]).size
        if (n + size > 73) { out += '\r\n '; n = 1 }
        out += c
        n += size
      }
      return out
    }
    return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ganeun-nari-jangnal//ko', 'BEGIN:VEVENT', `UID:${id}-${plan.date}@ganeun-nari-jangnal`,
      `DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d+/g, '')}`, `DTSTART:${stamp(-9)}Z`, `DTEND:${stamp(-7)}Z`, `SUMMARY:${text(`둘이 ${call} 가기`)}`,
      `LOCATION:${text(`${address} (${call} ${where()})`)}`, `DESCRIPTION:${text(careful)}`, `URL:${link('yes')}`,
      'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:-P1D', `DESCRIPTION:${text(`내일 ${call} 장날`)}`, 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR', ''].map(fold).join('\r\n')
  }
  $('#to-file').onclick = () => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([file()], { type: 'text/calendar' }))
    a.download = `${call} ${plan.date}.ics`
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 6e4)
  }

  // ── 단추 ──

  chips($('#make-days'), coming(5, plan.date > plus(today, 20) ? plan.date : today), holidays, date => { plan.date = date; draw() })
  for (const r of $$('[name=t], [name=p]', el)) r.onchange = () => { plan[r.name] = r.value; draw() }
  $('#send').onclick = async () => { if (await send('come')) { keep(false); go('sent') } }
  $('#yes').onclick = () => { mineToSay = true; keep(true); go('yes') }
  $('#no').onclick = () => other(plan.date)
  function other(from) {
    plan.was = from < today ? '' : from
    const dates = coming(6).filter(d => d !== from).slice(0, 5)
    chips($('#again-days'), dates, holidays, date => { plan.date = date; state = 'again'; draw() })
    if (state === 'past') return
    plan.date = dates.find(d => d > from) ?? dates[0]
    go('again')
  }
  $('#propose').onclick = async () => {
    if (state === 'past') plan.date = $('#again-days .chip').dataset.date
    if (await send(plan.was ? 'next' : 'come')) { keep(false); go('sent') }
  }
  $('#reply').onclick = async () => { if (await send('yes')) { mineToSay = false; draw() } }
  $('#edit').onclick = () => go('make')
  addEventListener('hashchange', () => {
    const date = location.hash.slice(1)
    if (isDay(date) && date >= today) { plan.date = date; draw() }
  })

  if (state === 'past') other(plan.date)
  if (state === 'yes') keep(true) // '갈게요' 답장을 열면 내 일력에도 약속이 적힌다
  draw()
}

// ── 없는 주소 ──

function missing() {
  const m = location.pathname.match(/day\/(\d{4}-\d\d-\d\d)/)
  if (!m) return
  const past = m[1] < today
  $('#missing-title').textContent = past ? '이미 뜯어낸 날입니다' : '아직 인쇄 전입니다'
  $('#missing-say').textContent = past ? `${short(m[1])} 장은 지나갔습니다. 오늘 서는 장을 보세요.` : `${short(m[1])} 종이는 아직 없습니다. 두 달 남짓 앞까지만 인쇄해 둡니다.`
}

fixLinks(document, document.baseURI)
if ($('#desk')) calendar()
if ($('#town')) town()
if ($('#meet')) meet()
if ($('#missing-title')) missing()
