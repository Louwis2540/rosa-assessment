/* ROSA score matrices (worksheet style): result page, live form preview, dashboard */
window.ROSA_M = (function () {
  let T = null;
  const css = `
  .rosa-mx{border-collapse:collapse;font-size:.8rem;margin:0 auto}
  .rosa-mx th,.rosa-mx td{border:1px solid #9aa7b8;text-align:center;min-width:1.9rem;padding:.18rem .3rem}
  .rosa-mx th{background:#e9eef5;font-weight:600}
  .rosa-mx td.lo{background:#e8f5e9}.rosa-mx td.mid{background:#fff3e0}.rosa-mx td.hi{background:#ffe0e0}
  .rosa-mx td.rc{outline:0}.rosa-mx th.hl{background:#ffd54f}
  .rosa-mx td.hit{background:#0d47a1!important;color:#fff;font-weight:700;box-shadow:inset 0 0 0 2px #ffd54f}
  .rosa-mx .corner{background:#fff;border:0;font-size:.7rem;color:#555}
  .mx-scroll{overflow-x:auto}.mx-eq{font-size:.9rem}
  .mx-eq b{display:inline-block;min-width:1.7rem;text-align:center;padding:0 .35rem;border-radius:.35rem;background:#e9eef5}
  .mx-eq b.res{background:#0d47a1;color:#fff}
  .mx-sum td,.mx-sum th{border:1px solid #9aa7b8;text-align:center;padding:.4rem .6rem}
  .mx-sum th{background:#9fb6d9}.mx-sum td{font-size:1.3rem;font-weight:700}
  .live-box{border:2px dashed #90a4c4;border-radius:.75rem;padding:1rem;background:#f7faff}`;
  document.head.insertAdjacentHTML('beforeend', '<style>' + css + '</style>');

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const sg = v => (v > 0 ? '+' + v : String(v));

  async function load() {
    if (T) return T;
    try { T = await (await fetch('/data/tables')).json(); } catch (e) { T = null; }
    return T;
  }

  function matrix(key, rv, cv) {
    const m = T[key];
    const r = rv == null ? null : clamp(rv, m.rows[0], m.rows[m.rows.length - 1]);
    const c = cv == null ? null : clamp(cv, m.cols[0], m.cols[m.cols.length - 1]);
    let h = `<div class="mx-scroll"><table class="rosa-mx"><tr><td class="corner">${m.row_label} ↓ / ${m.col_label} →</td>`;
    m.cols.forEach(x => { h += `<th class="${x === c ? 'hl' : ''}">${x}</th>`; });
    h += '</tr>';
    m.rows.forEach((rr, i) => {
      h += `<tr><th class="${rr === r ? 'hl' : ''}">${rr}</th>`;
      m.cols.forEach((cc, j) => {
        const v = m.data[i][j];
        const cls = (v <= 4 ? 'lo' : v === 5 ? 'mid' : 'hi') + (rr === r && cc === c ? ' hit' : '');
        h += `<td class="${cls}">${v}</td>`;
      });
      h += '</tr>';
    });
    return h + '</table></div>';
  }

  const eq = (parts) => '<div class="mx-eq mb-2">' + parts.join(' ') + '</div>';
  const b = (v, res) => `<b class="${res ? 'res' : ''}">${v}</b>`;

  function card(title, color, body) {
    return `<div class="card shadow-sm mb-3"><div class="card-header text-white fw-bold" style="background:${color}">${title}</div>
      <div class="card-body">${body}</div></div>`;
  }

  /* d: object with english result keys (see scorer) */
  function flow(d) {
    if (!T) return '';
    const n = k => (d[k] === '' || d[k] == null ? null : Number(d[k]));
    const secA = card('Section A – เก้าอี้ (Chair)', '#1565c0',
      eq([`ความสูงเบาะ ${b(n('chair_height_score'))} + ความลึกเบาะ ${b(n('pan_depth_score'))} = แกนตั้ง ${b(n('seat_pan_combined'), 1)}`]) +
      eq([`ที่วางแขน ${b(n('armrest_score'))} + พนักพิง ${b(n('back_support_score'))} = แกนนอน ${b(n('armrest_back_combined'), 1)}`]) +
      matrix('A', n('seat_pan_combined'), n('armrest_back_combined')) +
      `<div class="mt-2 mx-eq">ค่าจากตาราง ${b(n('table_a_score'))} + Duration ${b(sg(n('chair_duration')))} = <b class="res">Chair Score ${n('section_a_score')}</b></div>`);
    const secB = card('Section B – จอภาพและโทรศัพท์', '#2e7d32',
      eq([`จอภาพ ${b(n('monitor_score'))} + Duration ${b(sg(n('section_b_duration')))} = แกนนอน ${b(n('monitor_axis'), 1)}`]) +
      eq([`โทรศัพท์ ${b(n('phone_score'))} + Duration ${b(sg(n('section_b_duration')))} = แกนตั้ง ${b(n('phone_axis'), 1)}`]) +
      matrix('B', n('phone_axis'), n('monitor_axis')) +
      `<div class="mt-2 mx-eq"><b class="res">Section B Score ${n('section_b_score')}</b></div>`);
    const secC = card('Section C – เมาส์และคีย์บอร์ด', '#c62828',
      eq([`คีย์บอร์ด ${b(n('keyboard_score'))} + Duration ${b(sg(n('section_c_duration')))} = แกนนอน ${b(n('keyboard_axis'), 1)}`]) +
      eq([`เมาส์ ${b(n('mouse_score'))} + Duration ${b(sg(n('section_c_duration')))} = แกนตั้ง ${b(n('mouse_axis'), 1)}`]) +
      matrix('C', n('mouse_axis'), n('keyboard_axis')) +
      `<div class="mt-2 mx-eq"><b class="res">Section C Score ${n('section_c_score')}</b></div>`);
    const secD = card('Monitor and Peripherals Score (B × C)', '#ef6c00',
      matrix('D', n('section_b_score'), n('section_c_score')) +
      `<div class="mt-2 mx-eq">Monitor and Telephone ${b(n('section_b_score'))} × Mouse and Keyboard ${b(n('section_c_score'))} = <b class="res">${n('section_d_score')}</b></div>`);
    const secE = card('ROSA Final Score', '#37474f',
      matrix('E', n('section_a_score'), n('section_d_score')) +
      `<div class="mt-2 mx-eq">Chair ${b(n('section_a_score'))} × Peripherals and Monitor ${b(n('section_d_score'))} = <b class="res">ROSA Final ${n('rosa_final_score')}</b></div>`);
    const sum = `<div class="card shadow-sm mb-3"><div class="card-header bg-dark text-white fw-bold">ส่วนสรุป (Summary)</div><div class="card-body mx-scroll">
      <table class="mx-sum mx-auto"><tr><th>Chair</th><th>Monitor and Telephone</th><th>Mouse and Keyboard</th><th>Peripherals and Monitor</th><th>ROSA Final Score</th></tr>
      <tr><td>${n('section_a_score')}</td><td>${n('section_b_score')}</td><td>${n('section_c_score')}</td><td>${n('section_d_score')}</td><td style="background:#0d47a1;color:#fff">${n('rosa_final_score')}</td></tr></table>
      ${d.risk_level ? `<div class="text-center mt-2 fw-semibold">ระดับความเสี่ยง: ${d.risk_level}</div>` : ''}</div></div>`;
    return secA + secB + secC + secD + secE + sum;
  }

  /* dashboard record (Thai headers) -> english keys */
  const MAP = {
    chair_height_score: 'คะแนนความสูงเบาะ', pan_depth_score: 'คะแนนความลึกเบาะ', armrest_score: 'คะแนนแขนพัก',
    back_support_score: 'คะแนนพนักพิง', seat_pan_combined: 'คะแนนรวมA(เบาะ)', armrest_back_combined: 'คะแนนรวมA(แขน/หลัง)',
    table_a_score: 'คะแนนตารางA', chair_duration: 'Duration_A', section_a_score: 'คะแนนSection_A',
    monitor_score: 'คะแนนหน้าจอ', phone_score: 'คะแนนโทรศัพท์', monitor_axis: 'monitor_axis', phone_axis: 'phone_axis',
    section_b_duration: 'Duration_B', section_b_score: 'คะแนนSection_B', mouse_score: 'คะแนนเมาส์',
    keyboard_score: 'คะแนนคีย์บอร์ด', mouse_axis: 'mouse_axis', keyboard_axis: 'keyboard_axis',
    section_c_duration: 'Duration_C', section_c_score: 'คะแนนSection_C', section_d_score: 'คะแนนSection_D',
    rosa_final_score: 'ROSA_Final', risk_level: 'ระดับความเสี่ยง'
  };
  function fromRecord(r) { const d = {}; Object.keys(MAP).forEach(k => { d[k] = r[MAP[k]]; }); return d; }

  async function showResult(result, elId) {
    await load();
    const el = document.getElementById(elId);
    if (el) el.innerHTML = flow(result);
  }

  async function showRecord(r) {
    await load();
    const modal = document.getElementById('mx-modal');
    document.getElementById('mx-modal-title').textContent = `${r['ชื่อ-สกุล'] || ''}  (${r['วันที่'] || ''})`;
    document.getElementById('mx-modal-body').innerHTML = flow(fromRecord(r));
    bootstrap.Modal.getOrCreateInstance(modal).show();
  }

  /* ---------- live preview inside the form (worksheet-style area scores) ---------- */
  const val = id => { const v = document.getElementById(id)?.value; return v === '' || v == null ? null : parseInt(v, 10); };
  const ck = id => (document.getElementById(id)?.checked ? 1 : 0);
  const add = (...xs) => (xs.some(x => x == null) ? null : xs.reduce((a, x) => a + x, 0));

  function liveCalc() {
    const ch = add(val('chair_height_base'), ck('chair_under_desk'));
    const pd = add(val('pan_depth_base'), ck('pan_non_adjustable'));
    const ar = add(val('armrest_base'), ck('armrest_hard_surface'), ck('armrest_too_wide'), ck('armrest_non_adjustable'));
    const bs = add(val('back_base'), ck('back_surface_too_high'), ck('back_non_adjustable'));
    const mon = add(val('monitor_base'), ck('monitor_too_far'), ck('monitor_neck_twist'), ck('monitor_glare'), ck('monitor_no_doc_holder'), ck('monitor_non_adjustable'));
    const ph = add(val('phone_base'), ck('phone_neck_shoulder') * 2, ck('phone_no_hands_free'));
    const ms = add(val('mouse_base'), ck('mouse_diff_surfaces') * 2, ck('mouse_pinch_grip'), ck('mouse_palmrest'));
    const kb = add(val('keyboard_base'), ck('keyboard_deviation'), ck('keyboard_too_high'), ck('keyboard_overhead'), ck('keyboard_non_adjustable'));
    const dA = val('chair_duration'), dB = val('section_b_duration'), dC = val('section_c_duration');
    const d = { chair_height_score: ch, pan_depth_score: pd, armrest_score: ar, back_support_score: bs,
      monitor_score: mon, phone_score: ph, mouse_score: ms, keyboard_score: kb,
      chair_duration: dA, section_b_duration: dB, section_c_duration: dC };
    if (ch != null && pd != null) d.seat_pan_combined = clamp(ch + pd, 2, 8);
    if (ar != null && bs != null) d.armrest_back_combined = clamp(ar + bs, 2, 9);
    if (d.seat_pan_combined != null && d.armrest_back_combined != null) {
      const m = T.A; d.table_a_score = m.data[d.seat_pan_combined - 2][d.armrest_back_combined - 2];
      if (dA != null) d.section_a_score = clamp(d.table_a_score + dA, 1, 10);
    }
    if (mon != null && dB != null) d.monitor_axis = clamp(mon + dB, 0, 7);
    if (ph != null && dB != null) d.phone_axis = clamp(ph + dB, 0, 6);
    if (d.monitor_axis != null && d.phone_axis != null) d.section_b_score = T.B.data[d.phone_axis][d.monitor_axis];
    if (kb != null && dC != null) d.keyboard_axis = clamp(kb + dC, 0, 7);
    if (ms != null && dC != null) d.mouse_axis = clamp(ms + dC, 0, 7);
    if (d.keyboard_axis != null && d.mouse_axis != null) d.section_c_score = T.C.data[d.mouse_axis][d.keyboard_axis];
    if (d.section_b_score != null && d.section_c_score != null)
      d.section_d_score = T.D.data[clamp(d.section_b_score, 1, 9) - 1][clamp(d.section_c_score, 1, 9) - 1];
    if (d.section_a_score != null && d.section_d_score != null)
      d.rosa_final_score = Math.max(clamp(d.section_a_score, 1, 10), clamp(d.section_d_score, 1, 9));
    return d;
  }

  const q = v => (v == null ? '–' : v);
  function livePanels() {
    if (!T) return;
    const d = liveCalc();
    const A = document.getElementById('live-a'), B = document.getElementById('live-b'),
          C = document.getElementById('live-c'), S = document.getElementById('live-sum');
    if (A) A.innerHTML = `<div class="fw-bold mb-2">คะแนนรวมส่วน A (Score Matrix)</div>
      ${eq([`ความสูงเบาะ ${b(q(d.chair_height_score))}`, `ความลึกเบาะ ${b(q(d.pan_depth_score))}`, `ที่วางแขน ${b(q(d.armrest_score))}`, `พนักพิง ${b(q(d.back_support_score))}`, `Duration ${b(q(d.chair_duration == null ? null : sg(d.chair_duration)))}`])}
      ${matrix('A', d.seat_pan_combined, d.armrest_back_combined)}
      <div class="mx-eq mt-2">Chair Score = <b class="res">${q(d.section_a_score)}</b></div>`;
    if (B) B.innerHTML = `<div class="fw-bold mb-2">คะแนนรวมส่วน B (Score Matrix)</div>
      ${eq([`จอภาพ ${b(q(d.monitor_score))}`, `โทรศัพท์ ${b(q(d.phone_score))}`, `Duration ${b(q(d.section_b_duration == null ? null : sg(d.section_b_duration)))}`])}
      ${matrix('B', d.phone_axis, d.monitor_axis)}
      <div class="mx-eq mt-2">Section B Score = <b class="res">${q(d.section_b_score)}</b></div>`;
    if (C) C.innerHTML = `<div class="fw-bold mb-2">คะแนนรวมส่วน C (Score Matrix)</div>
      ${eq([`เมาส์ ${b(q(d.mouse_score))}`, `คีย์บอร์ด ${b(q(d.keyboard_score))}`, `Duration ${b(q(d.section_c_duration == null ? null : sg(d.section_c_duration)))}`])}
      ${matrix('C', d.mouse_axis, d.keyboard_axis)}
      <div class="mx-eq mt-2">Section C Score = <b class="res">${q(d.section_c_score)}</b></div>`;
    if (S) S.innerHTML = `<div class="fw-bold mb-2">ส่วนสรุป (ผลเบื้องต้นก่อนส่ง)</div>
      <table class="mx-sum mx-auto"><tr><th>Chair</th><th>Monitor and Telephone</th><th>Mouse and Keyboard</th><th>Peripherals and Monitor</th><th>ROSA Final</th></tr>
      <tr><td>${q(d.section_a_score)}</td><td>${q(d.section_b_score)}</td><td>${q(d.section_c_score)}</td><td>${q(d.section_d_score)}</td><td style="background:#0d47a1;color:#fff">${q(d.rosa_final_score)}</td></tr></table>`;
  }

  function mountLive() {
    const add2 = (sel, id) => {
      const body = document.querySelector(sel + ' .card-body');
      if (body && !document.getElementById(id)) body.insertAdjacentHTML('beforeend', `<div id="${id}" class="live-box mt-4"></div>`);
    };
    add2('#step-2', 'live-a'); add2('#step-3', 'live-b'); add2('#step-4', 'live-c');
    const rs = document.getElementById('review-summary');
    if (rs && !document.getElementById('live-sum')) rs.insertAdjacentHTML('afterend', '<div id="live-sum" class="live-box mt-3"></div>');
    const ref = () => setTimeout(livePanels, 0);
    ['click', 'change'].forEach(ev => document.addEventListener(ev, e => {
      if (e.target.closest && e.target.closest('#view-assess')) ref();
    }));
    load().then(livePanels);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountLive); else mountLive();
  return { load, flow, showResult, showRecord, livePanels };
})();
