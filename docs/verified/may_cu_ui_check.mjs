// may_cu_ui_check — /vc trên iPhone cũ: Chromium thật, giả Safari đời cũ bằng cách bỏ đi những thứ Safari đó chưa có. Phần không
// cần trình duyệt ở may_cu_check.py. Trang là bản thật (may_cu_server.py), câu trả lời của API là mẫu vạn năng (hàm mau).
//
//   noi      iOS 13 – 14.4 (chưa có inset, gap của flex, aspect-ratio): hộp thoại phủ kín màn, nằm trọn trong màn và chạm được
//   khe      … mọi màn ở 390, 320 (iPhone SE đời đầu), 1024 px (iPad ngang): hai ô liền nhau không dính nhau, không tràn ngang
//   pdf      iOS dưới 15.4 (không đọc được pdf.js 3.11): màn Nhập đơn dùng bản cũ, file Lotte nhiều đơn vẫn tách đủ đơn
//   capnhat  iOS dưới 16.4 (chưa có import map): cập nhật xong thì lần mở ĐẦU đã là bản mới, từ shell tới lib/, components/, CSS;
//            chưa cập nhật gì thì mở lại không tải lại tệp nào; tab mở từ trước lần cập nhật vẫn chạy
//   quacu    iOS dưới 13.4 không đọc được mã của portal: nói đúng lý do, không để trang trắng
//
//     node docs/verified/may_cu_ui_check.mjs          (Chromium + Playwright có sẵn; không có thì BỎ QUA, thoát 0)
//     MAY_CU_NHOM=noi,khe node …                      chỉ chạy các nhóm đó (dùng khi thử phá)

import { spawn } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const CHON = (process.env.MAY_CU_NHOM || '').split(',').filter(Boolean);
const J = (x) => JSON.stringify(x);
const ngu = (ms) => new Promise((r) => { setTimeout(r, ms); });
let hong = 0;
const check = (ten, dk, ct = '') => {
  if (!dk) hong += 1;
  console.log(`  ${dk ? '✅' : '❌'} ${ten}${ct !== '' && !dk ? `  (${String(ct).slice(0, 1200)})` : ''}`);
};

const PW = '/opt/node22/lib/node_modules/playwright/index.js';
if (!existsSync(PW)) {
  console.log('  ⚠ BỎ QUA — máy này không có Playwright\nKẾT QUẢ: BỎ QUA — không có trình duyệt, KHÔNG kết luận gì');
  process.exit(0);
}
const { chromium } = createRequire(import.meta.url)(PW);
const CHROME = existsSync('/opt/pw-browsers/chromium') ? { executablePath: '/opt/pw-browsers/chromium' } : {};

// ── máy chủ trên BẢN CHÉP của app: nhóm capnhat sửa mã ngay trong đó ─────────────────────────────────────────────────
const TAM = mkdtempSync(join(tmpdir(), 'vanchuyen-maycu-'));
const mayChu = [];
process.on('exit', () => { mayChu.forEach((p) => p.kill()); rmSync(TAM, { recursive: true, force: true }); });
['SIGINT', 'SIGTERM'].forEach((s) => process.on(s, () => process.exit(1)));
/** Bật máy chủ trên thư mục `app` (cổng 0: tự chọn) → { p, goc }. */
function bat(app, cong) {
  const p = spawn('python3', ['-B', join(app, 'docs/verified/may_cu_server.py'), String(cong)], { stdio: ['ignore', 'pipe', 'pipe'] });
  mayChu.push(p);
  let log = '';
  p.stderr.on('data', (d) => { log += d; });
  return new Promise((ok, loi) => {
    p.stdout.on('data', (d) => { const m = /http:\/\/127\.0\.0\.1:\d+/.exec(log += d); if (m) ok({ p, goc: m[0] }); });
    p.on('exit', () => loi(new Error(`máy chủ thử dừng — ${log.slice(-600)}`)));
  });
}
async function moMayChu(ten) {
  const app = join(TAM, ten);
  ['vanchuyen', 'docs/verified'].forEach((d) => cpSync(join(REPO, d), join(app, d), { recursive: true, filter: (t) => !t.includes('__pycache__') }));
  const { p, goc } = await bat(app, 0);
  /** Như `bench restart`: mã Python nạp lại, địa chỉ giữ nguyên. */
  const khoiDongLai = async () => {
    p.kill();
    await new Promise((r) => { p.on('exit', r); });
    await bat(app, new URL(goc).port);
  };
  return { goc, app, khoiDongLai };
}

// ── câu trả lời mẫu ──────────────────────────────────────────────────────────────────────────────────────────────────
/** frappe.call giả. Vài API mà màn hình rẽ nhánh theo giá trị thì soạn riêng (RIENG); còn lại trả về một vật vừa là mảng hai phần
 *  tử, vừa có mọi khoá, vừa là chữ, vừa là số: màn nào cũng vẽ ra đủ khối của nó mà không phải soạn mẫu. */
const mau = () => {
  const NAY = new Date(Date.now() + 7 * 36e5).toISOString().slice(0, 10);
  const DS = /^(by|ds|cac)_|_(options|list|rows|items|ds|map|kinds|by_\w+)$|^(options|rows|items|list|ds|counts)$/i;
  const LOAI = [
    [/^(posting_date|ngay)$/, () => NAY],
    [/^(debit|credit)$/, (i) => 100000 * (i + 1)],
    [/(^|_)(thang|month|period|ky)(_|$)/i, () => NAY.slice(0, 7)],
    [/(^|_)(ngay|date|luc|creation|modified|due|hom_nay|from|to|tu|den|today|start|end)(_|$)|(Date|At)$/i, () => `${NAY} 08:30:00`],
    [/(^|_)(name|code|ma|id|key|type|status|hash|kind|voucher|item|customer|supplier|account|user|chain|bucket|tone|ext|loai|kieu)$|(Code|Id)$/i, (i) => `MA-${i}`],
    [/(^|_)(ten|title|label|desc|description|note|ghi_chu|ly_do|reason|company|uom|dvt|dia_chi|address|remarks?|url|route|text|message|nhan|city|hint)(_|$)|(Name|Label|Title|Text|Note)$/i, (i) => `Mẫu số ${i}`],
    [/(^|_)(tien|amount|total|tong|count|qty|sl|price|gia|days|pct|percent|rate|balance|outstanding|page|pages|tuoi|kg|so|value|sum|no|con|co)(_|$)|(Count|Total|Amount|Days|Pct)$|\d$/i, (i) => 10 + i],
  ];
  const CUA_CHU = 'split replace trim toLowerCase toUpperCase startsWith endsWith padStart match charAt substring localeCompare normalize search'.split(' ');
  let dem = 0;
  const vat = (ten, sau) => {
    const goc = {};
    const mang = () => [0, 1].map((i) => goc[i] || (goc[i] = vat(String(i), sau + 1)));
    const con = (k) => {
      const l = DS.test(k) ? null : LOAI.find(([mauTen]) => mauTen.test(k));
      dem = (dem + 1) % 90;
      return l ? l[1](dem) : sau > 7 ? null : vat(k, sau + 1);
    };
    return new Proxy(goc, {
      has: () => true,
      ownKeys: () => ['mot', 'hai'],
      getOwnPropertyDescriptor: (t, k) => ({ value: t[k] || (t[k] = con(k)), enumerable: true, configurable: true, writable: true }),
      get(t, k) {
        if (k === Symbol.toPrimitive) return (h) => (h === 'string' ? `Mẫu ${ten}` : 12);
        if (k === Symbol.iterator) return () => mang()[Symbol.iterator]();
        if (typeof k === 'symbol' || k === 'then') return undefined;
        if (k === 'length') return 2;
        if (/^\d+$/.test(k)) return mang()[k];
        if (k === 'toString' || k === 'toJSON') return () => `Mẫu ${ten}`;
        if (!(k in t)) {
          if (typeof [][k] === 'function') return (...a) => mang()[k](...a);
          if (CUA_CHU.includes(k)) return (...a) => `Mẫu ${ten}`[k](...a);
          if (k === 'toFixed' || k === 'toLocaleString') return (...a) => (1234)[k](...a);
          t[k] = con(k);
        }
        return t[k];
      },
    });
  };
  const CHANG = ['Tạo yêu cầu', 'Đã lấy hàng', 'Đã nhận hàng', 'Đang kiểm', 'Đã kiểm hàng', 'Đã nhập chứng từ', 'Xong'];
  const lo = (name) => ({ name, trang_thai: CHANG[0], chang: CHANG[0], ngay_yeu_cau: NAY, so_phieu_sieu_thi: 'XT-1', ly_do: 'Hàng date / cận date', customer: 'KH-A', customer_name: 'Siêu thị Mẫu',
    shipping_address_name: 'DC-1', ten_diem: 'Siêu thị Mẫu số 1', ma_diem: 'M1', dia_chi: '1 đường Mẫu', don_vi_thu_hoi: 'Viettel Post', ma_van_don: 'VD1', ngay_hen_lay: NAY, chi_tiet_hang: 'Mã hàng SL',
    so_dinh_kem: 2, tuoi: 7, co_ke_toan: true, khoa_ke_toan: false, chang_list: CHANG, files: ['pdf', 'xlsx'].map((e) => ({ name: e, file_name: `phieu.${e}`, ext: e, is_image: false, url: '/x' })),
    ...(name === 'TH-HUY' ? { trang_thai: 'Đã hủy', chang: 'Đã hủy', huy_tu: CHANG[0], ly_do_huy: 'Siêu thị rút lại', huy_boi: 'A', huy_luc: `${NAY} 09:00:00` } : {}) });
  const thanh = (...ds) => ds.map((label, i) => ({ label, count: 4 + i }));
  const RIENG = {
    'lai_xe.get_my_trips': () => ['CX-1', 'CX-2'].map((name, i) => ({ name, ngay_giao: NAY, xe: '29C-000.01', trang_thai: i ? 'Hoàn thành' : 'Đang giao', stops_giao: 1, stops_total: 2, tong_cuoc: 350000,
      stops: ['Đã giao', 'Khách hẹn'].map((trang_thai_giao, n) => ({ row_name: `r${n}`, khach_hang: 'Siêu thị Mẫu', dia_chi: '1 đường Mẫu, quận Thử', so_po: `PO-${n}`, so_kien: 12, the_tich: 1.2, hop_le: 3, trang_thai_giao, so_chung_tu: n })) })),
    'thu_hoi.get_lua_chon': () => ({ ly_do: ['Hàng date / cận date'], don_vi: ['Viettel Post', 'Nhất Tín'], today: NAY }),
    'thu_hoi.get_lo': (a) => lo(a.name),
    'thu_hoi.list_lo': () => ({ rows: ['TH-1', 'TH-HUY'].map(lo), total: 2, has_more: true, counts: { [CHANG[0]]: 1, 'Đã hủy': 1 }, chang_list: CHANG, co_ke_toan: true }),
    'tong_quan.get_overview': () => ({ total: 120, tong_kien: 900, the_tich: 33.5, chua_phan_cong: 10, ty_le_phan_cong: 91, dang_giao: 12, da_giao: 80, ty_le_giao: 66, da_nop: 40, trips_total: 14, su_co_mo: 3,
      by_status: thanh('Đang giao hàng', 'Đã nộp chứng từ'), by_type: thanh('Tự vận chuyển', 'Nhất Tín'), trips_by_status: thanh('Đang giao', 'Hoàn thành'), su_co_loai: thanh('Hàng hỏng', 'Giao chậm'),
      top_drivers: [1, 2].map((i) => ({ ten: `Người ${i}`, so_chuyen: 4, so_don: 20, the_tich: 8 })) }),
  };
  window.frappe = {
    csrf_token: 'x',
    call({ method, args, callback }) {
      const r = { message: (RIENG[method.replace('vanchuyen.api.', '')] || (() => vat('kq', 0)))(args || {}) };
      return new Promise((ok) => { setTimeout(() => { if (callback) callback(r); ok(r); }, 5); });
    },
  };
};

// ── Safari cũ ────────────────────────────────────────────────────────────────────────────────────────────────────────
/** CSS như Safari dưới 14.5 đọc: khối @supports not dành cho máy cũ thì có hiệu lực; khai báo máy đó không hiểu thì bỏ. */
const cssCu = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '')
  .replace(/@supports (not )?\(margin-inline: 0\)/g, (_, khong) => `@supports (color: ${khong ? 'red' : 'khong-co'})`)
  .replace(/(?<=[{;]\s*)(?:inset(?:-inline|-block)?\s*:[^;}]*|aspect-ratio\s*:[^;}]*|overflow-wrap:\s*anywhere|scroll-margin-top\s*:[^;}]*|[\w-]+\s*:[^;{}]*\d[dsl]v[hw]\b[^;}]*);?/g, '');
/** Sáu màn mang theo CSS của riêng nó trong một chuỗi: sửa đúng chuỗi đó. */
const jsCu = (s) => s.replace(/(const CSS(?:_TEXT)? = `)([\s\S]*?)(`;)/, (_, dau, css, cuoi) => dau + cssCu(css) + cuoi);

/** Chạy trước mọi mã của trang: khung flex nào hiện ra cũng bị gỡ gap (khung lưới thì không: máy đó hiểu), nhớ lại khe định đặt.
 *  Gỡ bằng một luật CSS chứ không sửa style của ô: luật thay thế cho khung viết thẳng trong JS nhìn vào chữ của style đó. */
const boGap = () => {
  window.__khe = new Map();
  const go = () => {
    if (!document.head) return;
    if (!document.getElementById('bo-gap')) {
      const st = document.createElement('style');
      st.id = 'bo-gap';
      st.textContent = '[data-bo-gap] { row-gap: 0 !important; column-gap: 0 !important; }';
      document.head.append(st);
    }
    document.querySelectorAll('body *:not([data-bo-gap])').forEach((e) => {
      const s = getComputedStyle(e);
      if (!/flex/.test(s.display) || !(parseFloat(s.rowGap) || parseFloat(s.columnGap))) return;
      window.__khe.set(e, [parseFloat(s.rowGap) || 0, parseFloat(s.columnGap) || 0]);
      e.setAttribute('data-bo-gap', '');
    });
  };
  new MutationObserver(go).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'open', 'hidden'] });
  window.addEventListener('load', go);
};
/** Các cặp ô liền nhau mà dính nhau, trong những khung flex có đặt khe từ 4px. */
const doKhe = () => {
  /** Phần nhìn thấy của một ô. Khung tự xuống dòng, không nền không viền: chỉ là khoảng các ô con của nó chiếm (ô con mang sẵn lề). */
  const hop = (n) => {
    if (n.nodeType !== 1) { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); }
    const s = getComputedStyle(n);
    const r = n.getBoundingClientRect();
    if (!/flex/.test(s.display) || s.flexWrap === 'nowrap' || s.borderTopStyle !== 'none' || s.backgroundColor !== 'rgba(0, 0, 0, 0)') return r;
    const con = [...n.children].map(hop).filter((c) => c.width && c.height);
    if (!con.length) return r;
    const [left, top] = ['left', 'top'].map((k) => Math.min(...con.map((c) => c[k])));
    const [right, bottom] = ['right', 'bottom'].map((k) => Math.max(...con.map((c) => c[k])));
    return { left, top, right, bottom, width: right - left, height: bottom - top };
  };
  const hien = (n) => (n.nodeType === 3 ? n.data.trim() : n.nodeType === 1 && getComputedStyle(n).display !== 'none' && !/absolute|fixed|sticky/.test(getComputedStyle(n).position));
  const ten = (n) => (n.nodeType === 3 ? `"${n.data.trim().slice(0, 14)}"` : `${n.tagName.toLowerCase()}.${n.className}`);
  const dinh = new Set();
  let cap = 0;
  [...window.__khe].forEach(([e, [dong, ngangGap]]) => {
    const s = getComputedStyle(e);
    const cot = /column/.test(s.flexDirection);
    if (!e.isConnected || !e.getClientRects().length || !/flex/.test(s.display) || (cot ? dong : ngangGap) < 4) return;
    const thuTu = (n) => (n.nodeType === 1 ? Number(getComputedStyle(n).order) : 0);       // xếp theo thứ tự hiện ra, không theo HTML
    const con = [...e.childNodes].filter(hien).sort((a, b) => thuTu(a) - thuTu(b)).map((n) => [n, hop(n)]).filter(([, r]) => r.width && r.height);
    for (let i = 1; i < con.length; i += 1) {
      const [a, x] = con[i - 1];
      const [b, y] = con[i];
      const ngang = !cot && y.top < x.bottom - 1 && y.left >= x.left;
      if (!cot && !ngang && dong < 4) continue;                          // đã xuống dòng, mà khung này không đặt khe giữa hai dòng
      cap += 1;
      if ((ngang ? y.left - x.right : y.top - x.bottom) < 3) dinh.add(`${e.className || e.getAttribute('style')}: ${ten(a)} | ${ten(b)}`);
    }
  });
  return { dinh: [...dinh], cap, tran: document.documentElement.scrollWidth - innerWidth };
};

let trinhDuyet;
/** Mở một trang. cu: đọc CSS như Safari dưới 14.5. */
async function mo(goc, duong, { rong = 390, cao = 664, cu = true, truoc = null, cho = true } = {}) {
  const ctx = await trinhDuyet.newContext({ viewport: { width: rong, height: cao }, isMobile: true, hasTouch: true });
  ctx.setDefaultTimeout(15000);
  const p = await ctx.newPage();
  const loi = [];
  p.on('pageerror', (e) => loi.push(e.message));
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (r) => r.abort());
  await ctx.addInitScript(mau);
  if (cu) {
    await ctx.addInitScript(boGap);
    await ctx.route((u) => u.href.startsWith(goc) && /(\.css|\/views\/[\w-]+\.js)$/.test(u.pathname), async (r) => {
      const t = await r.fetch();
      await r.fulfill({ response: t, body: (r.request().url().includes('.css') ? cssCu : jsCu)(await t.text()) });
    });
  }
  if (truoc) await truoc(p);
  await p.goto(goc + duong);
  if (cho) await vedu(p);
  return { ctx, p, loi };
}
/** Chờ màn vẽ xong: không còn khung xám chờ tải. */
async function vedu(p) {
  await p.waitForSelector('#vc-view > *');
  await p.waitForFunction(() => !document.querySelector('.vc-skeleton'));
  await ngu(300);
}

const MAN = ['/xep-chuyen', '/tai-khoan', '/chuyen', '/chuyen/CX-1', '/tong-quan', '/dieu-phoi', '/nhap-don', '/sx-theo-don', '/tra-cuoc', '/su-co', '/quan-ly-xe', '/quan-ly-xe/XE-1',
  '/thu-hoi', '/thu-hoi/new', '/thu-hoi/TH-1', '/thu-hoi/TH-HUY'].map((m) => `/vc#${m}`);

// ── noi ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
/** Nền phủ kín màn; bảng nằm trọn trong màn; nút nào trong bảng đang thấy cũng chạm trúng chính nó. Hộp thoại nằm trong #vc-view thì
 *  thanh trên, thanh dưới của portal đè lên nó: chỉ xét các nút ở khoảng giữa hai thanh đó. */
const xemHop = ([selNen, selBang]) => {
  const hop = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); };
  const nen = [...document.querySelectorAll(selNen)].filter((e) => getComputedStyle(e).display !== 'none').pop();
  if (!nen) return { loi: 'không có hộp thoại' };
  const [l, t, r, b] = hop(nen.querySelector(selBang));
  const trong = nen.closest('#vc-view');
  const tren = trong ? hop(document.querySelector('.vc-header'))[3] : 0;
  const duoi = trong ? hop(document.querySelector('.vc-bottom-nav'))[1] : innerHeight;
  const nut = [...nen.querySelectorAll('button')].map((e) => [e, hop(e)]).filter(([, o]) => o[3] > o[1] && (o[1] + o[3]) / 2 > Math.max(t, tren) && (o[1] + o[3]) / 2 < Math.min(b, duoi));
  const truot = nut.filter(([e, o]) => !e.contains(document.elementFromPoint((o[0] + o[2]) / 2, (o[1] + o[3]) / 2))).map(([e]) => e.textContent.trim().slice(0, 30));
  return { nen: hop(nen).join() === [0, 0, innerWidth, innerHeight].join(), trong: l >= 0 && t >= 0 && r <= innerWidth && b <= innerHeight && r - l > innerWidth * 0.7 && b - t > 80,
    nut: nut.length, truot, hop: [hop(nen), [l, t, r, b]] };
};
const dungHop = (k, it) => !k.loi && k.nen && k.trong && k.nut >= it && !k.truot.length;
const HOP = [ // tên, màn, cách mở, [nền, bảng], cách đóng, ít nhất mấy nút đang thấy
  ['"Thêm xe" (hộp thoại chung của portal)', '/quan-ly-xe', ['#qx-add'], ['.vc-modal-mount', '.vc-modal-content'], '[data-vc-close]', 3],
  ['"Chi tiết đơn hàng" (Điều hành)', '/dieu-phoi', ['.rvhg-btn-view:not(.rvhg-btn-suco)'], ['#rvhg-detail-modal', '.rvhg-modal-inner'], '#rvhg-detail-close-btn', 1],
  ['"Chức năng quản lý" (Điều hành)', '/dieu-phoi', ['#rvhg-invoice-list [data-action="checkbox"]', '#rvhg-sel-assign'], ['#rvhg-management-modal', '.rvhg-modal-inner'], '#rvhg-close-mgmt-btn', 1],
  ['"Chi tiền từ quỹ" (Trả cước)', '/tra-cuoc', ['#qd-btn-open-expense-mobile'], ['.qd-modal-overlay', '.qd-modal-content'], '#qd-btn-close-expense', 5],
];
async function nhomNoi({ goc }, rong, cao) {
  const tag = `[iOS 13 – 14.4, ${rong} × ${cao}]`;
  for (const [ten, man, bam, sel, dong, it] of HOP) {
    const { ctx, p, loi } = await mo(goc, `/vc#${man}`, { rong, cao });
    for (const s of bam) { await p.locator(s).first().evaluate((e) => e.click()); await ngu(60); }
    await ngu(420);                                      // hộp thoại trượt vào xong mới đo
    let k = await p.evaluate(xemHop, sel);
    check(`${tag} hộp thoại ${ten}: nền phủ kín, bảng nằm trọn trong màn hình, chạm được`, dungHop(k, it), J(k));
    k = await p.evaluate(doKhe);
    check(`${tag} … các ô không dính nhau, không tràn ngang`, !k.dinh.length && k.cap > 12 && k.tran <= 0, J(k));
    await p.locator(dong).first().evaluate((e) => e.click());
    await ngu(300);
    k = await p.evaluate(xemHop, sel);
    check(`${tag} … bấm nút đóng thì đóng, không lỗi JS`, k.loi === 'không có hộp thoại' && !loi.length, J([k, loi]));
    await ctx.close();
  }
}

// ── khe ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
async function nhomKhe({ goc }) {
  const tag = '[iOS 13 – 14.4]';
  const dinh = {};
  const tran = {};
  const loiJs = [];
  const it = [];
  let cap = 0;
  const viec = [390, 320, 1024].flatMap((rong) => MAN.map((m) => [m, rong]));
  await Promise.all([0, 1, 2].map(async () => {
    for (let v = viec.shift(); v; v = viec.shift()) {
      const [m, rong] = v;
      const { ctx, p, loi } = await mo(goc, m, { rong });
      // Mở mọi khối đang gập, chọn một đơn, một ngày: ô bên trong mới có chỗ để đo
      await p.evaluate(() => document.querySelectorAll('#vc-view details:not([open]) > summary, .vc-nav-group-btn[aria-expanded="false"], #rvhg-advanced-toggle, [data-action="checkbox"]').forEach((e) => e.click()));
      await ngu(150);
      const k = await p.evaluate(doKhe);
      const hu = await p.evaluate(() => [...document.querySelectorAll('.vc-empty')].map((e) => e.textContent.trim()).find((x) => /Không tải được/.test(x)) || '');
      cap += k.cap;
      if (k.dinh.length) dinh[`${m} @${rong}`] = k.dinh;
      if (k.tran > 0) tran[`${m} @${rong}`] = k.tran;
      if (k.cap < 4) it.push(`${m} @${rong}: ${k.cap}`);
      if (loi.length || hu) loiJs.push(`${m}: ${loi.join(' | ')} ${hu}`);
      await ctx.close();
    }
  }));
  check(`${tag} ${MAN.length} màn × ba cỡ máy, ${cap} cặp ô liền nhau: không cặp nào dính nhau`, cap > 1500 && !Object.keys(dinh).length, J([cap, dinh]));
  check(`${tag} … màn nào cũng vẽ ra đủ khối để đo, không lỗi JS`, !it.length && !loiJs.length, J([it, loiJs]));
  check(`${tag} … không màn nào tràn ngang`, !Object.keys(tran).length, J(tran));
}

// ── pdf ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
/** pdf.js giả: đọc file nào cũng ra ba trang của hai phiếu Lotte. */
const pdfGia = (ban) => {
  const trang = (so) => `Ord sheet FAX NO Ord slip no LOTTE ${so} 1-111111-000`;
  const T = ['010126-00001-00001', '010126-00002-00002', '010126-00002-00002'].map(trang);
  window.pdfjsLib = { version: ban, GlobalWorkerOptions: {},
    getDocument: ({ data }) => ({ promise: Promise.resolve({ numPages: data.byteLength ? T.length : 0, getPage: async (i) => ({ getTextContent: async () => ({ items: [{ str: T[i - 1] }] }) }) }) }) };
};
async function nhomPdf({ goc }) {
  /** docDuoc311: máy có đọc nổi pdf.js 3.11 không; cu: chưa có structuredClone (iOS dưới 15.4). */
  const thu = async ({ docDuoc311, cu }) => {
    const xin = [];
    const { ctx, p, loi } = await mo(goc, '/vc#/nhap-don', { cu, truoc: async (t) => {
      if (cu) await t.addInitScript(() => { window.structuredClone = undefined; Blob.prototype.arrayBuffer = undefined; });
      await t.route(/^https:\/\/cdn[^/]*\/.*\.js$/, async (r) => {
        const u = r.request().url();
        xin.push(u.split('/').slice(3).join('/'));
        const js = /jszip/.test(u) ? 'window.JSZip = {};' : /3\.11\.174/.test(u) && !docDuoc311 ? 'class A { #x = ; }' : `(${pdfGia})(${J(/@?(\d+\.\d+\.\d+)/.exec(u)[1])});`;
        await r.fulfill({ contentType: 'text/javascript', body: js });
      });
    } });
    await p.setInputFiles('#nd-input', { name: 'lotte.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-thu') });
    await p.waitForSelector('#nd-list .nd-file').catch(() => {});
    await ngu(200);
    const kq = await p.evaluate(() => ({ don: [...document.querySelectorAll('#nd-list .nd-file-name')].map((e) => e.textContent), ban: window.pdfjsLib?.version, worker: window.pdfjsLib?.GlobalWorkerOptions.workerSrc || '' }));
    const khe = cu ? await p.evaluate(doKhe) : null;
    await ctx.close();
    return { ...kq, xin, loi, khe };
  };
  const haiDon = (k) => k.don.length === 2 && /00001 \(trang 1\)/.test(k.don[0]) && /00002 \(trang 2–3\)/.test(k.don[1]);
  let k = await thu({ docDuoc311: false, cu: true });
  check('[iOS dưới 15.4] Nhập đơn: file Lotte hai đơn vẫn tách đủ hai đơn, đúng trang', haiDon(k) && !k.loi.length, J(k));
  check('[iOS dưới 15.4] … bằng pdf.js 2.16, không tải bản 3.11 mà máy không đọc nổi; worker cùng bản', k.ban === '2.16.105' && !k.xin.some((u) => u.includes('3.11')) && k.worker.includes('@2.16.105/legacy/build/pdf.worker'), J(k));
  check('[iOS dưới 15.4] … danh sách đơn không dính nhau', k.khe.cap > 12 && !k.khe.dinh.length, J(k.khe));
  k = await thu({ docDuoc311: false, cu: false });
  check('[máy có structuredClone mà vẫn vấp pdf.js 3.11] lùi về bản 2.16, tách đủ hai đơn', haiDon(k) && k.ban === '2.16.105' && k.worker.includes('@2.16.105/'), J(k));
  k = await thu({ docDuoc311: true, cu: false });
  check('[máy đời mới] vẫn dùng pdf.js 3.11, không tải thêm bản cũ', haiDon(k) && k.ban === '3.11.174' && k.worker.includes('/3.11.174/') && !k.xin.some((u) => u.includes('2.16')), J(k));
}

// ── capnhat ──────────────────────────────────────────────────────────────────────────────────────────────────────────
// KHÔNG chặn đường nào ở đây: route() của Playwright tắt bộ nhớ đệm HTTP, thứ đang cần thử. Địa chỉ ngoài 127.0.0.1 bị trình
// duyệt từ chối ngay từ bước tìm tên.
const MAN_DAU = 'views/thu-hoi.js';                      // màn mở ra lúc đầu: #/thu-hoi
const MAN_KHAC = 'views/su-co.js';                       // màn tab cũ chưa mở bao giờ: #/su-co
async function nhomCapNhat() {
  const tag = '[không có import map]';
  const { goc, app, khoiDongLai } = await moMayChu('cap-nhat');
  const b = await chromium.launch({ ...CHROME, args: ['--no-sandbox', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] });
  const ctx = await b.newContext({ viewport: { width: 390, height: 664 }, isMobile: true, hasTouch: true });
  ctx.setDefaultTimeout(15000);
  await ctx.addInitScript(mau);
  const choVe = async (M) => { await vedu(M.p).catch(() => {}); await ngu(100); };
  const moTab = async () => {
    const M = { p: await ctx.newPage(), loi: [], tep: [] };
    M.p.on('pageerror', (e) => M.loi.push(e.message));
    M.p.on('response', (r) => { if (/\.(js|css)(\?|$)/.test(r.url()) && r.url().startsWith(goc)) M.tep.push([r.url().slice(goc.length), r.headers()['cache-control']]); });
    await M.p.goto(`${goc}/vc#/thu-hoi`);
    await choVe(M);
    return M;
  };
  /** Trang đang chạy bản nào: có vẽ ra không, các tệp đã tự ghi tên, chữ lấy từ lib/ mới, CSS, có báo "bản cũ" không. */
  const ban = (M) => M.p.evaluate(() => ({ ve: !!document.querySelector('.vc-view-banner') && !/Không tải được/.test(document.querySelector('#vc-view').textContent), moi: [...new Set(window.__moi || [])].sort(),
    chu: window.__chuMoi || '', css: getComputedStyle(document.documentElement).getPropertyValue('--ban-moi').trim(), baoCu: !!document.querySelector('.vc-stale-banner') }));
  const taiLai = (M) => M.p.evaluate(() => performance.getEntriesByType('resource').filter((x) => /assets\/.+\.(js|css)/.test(x.name) && x.transferSize > 0).map((x) => new URL(x.name).pathname));
  const suaApp = (tep, ham) => { const t = join(app, 'vanchuyen', tep); writeFileSync(t, ham(readFileSync(t, 'utf8'))); };
  const sua = (tep, ham) => suaApp(`public/vanchuyen/${tep}`, ham);

  const A = await moTab();                               // tab này để mở suốt lần cập nhật
  const banA = await ban(A);
  check(`${tag} trình duyệt không có import map vẫn mở được`, banA.ve && !A.loi.length && !banA.baoCu && !await A.p.$('script[type="importmap"]'), J([banA, A.loi]));
  if (!banA.ve) { await b.close(); return; }             // không mở nổi thì các phép dưới chỉ là chờ hết giờ
  check(`${tag} mọi tệp ở cùng một địa chỉ mang phiên bản`, A.tep.length > 7 && new Set(A.tep.map(([u]) => /^\/vc-assets\/([0-9a-f]{12})\//.exec(u)?.[1] || u)).size === 1, J(A.tep.map(([u]) => u)));
  let N = await moTab();
  let lai = await taiLai(N);
  check(`${tag} chưa cập nhật gì, mở lại không tải lại tệp nào`, !lai.length && N.tep.length > 7, J(lai));
  await N.p.close();

  // Bản mới: màn đang mở dùng một thứ lib/ vừa có thêm (bản cũ của lib/ mà còn nằm trong máy thì màn hỏng ngay)
  const CAN = ['shell.js', 'lib/api.js', 'lib/dom.js', 'lib/format.js', 'lib/router.js', 'components/toast.js', 'components/thu-hoi-ui.js', MAN_DAU].sort();
  [...CAN, MAN_KHAC].forEach((t) => sua(t, (s) => `${s}\n(window.__moi = window.__moi || []).push('${t}');\n`));
  sua('lib/dom.js', (s) => `${s}export const CHU_MOI = 'chữ của bản mới';\n`);
  sua(MAN_DAU, (s) => `import { CHU_MOI } from '../lib/dom.js';\n${s}window.__chuMoi = CHU_MOI;\n`);
  sua('shell.css', (s) => `${s}\n:root { --ban-moi: 1; }\n`);
  sua('shell.js', (s) => s.replace(/const BUILD = "[^"]+"/, 'const BUILD = "ban-moi"'));
  suaApp('www/vc.py', (s) => s.replace(/SHELL_BUILD = "[^"]+"/, 'SHELL_BUILD = "ban-moi"'));
  await khoiDongLai();

  N = await moTab();
  let k = await ban(N);
  check(`${tag} cập nhật xong, lần mở ĐẦU: shell, lib/, components/, màn đang mở đều là bản mới`, k.ve && J(k.moi) === J(CAN) && k.chu === 'chữ của bản mới' && !N.loi.length, J([k, N.loi]));
  check(`${tag} … cả CSS; không hiện băng "Đang chạy bản cũ"`, k.css === '1' && !k.baoCu, J(k));
  await N.p.close();

  // Tab mở từ trước: sang một màn chưa mở bao giờ
  A.tep.length = 0;
  await A.p.evaluate(() => { window.location.hash = '#/su-co'; });
  await A.p.waitForFunction((t) => (window.__moi || []).includes(t), MAN_KHAC).catch(() => {});
  await choVe(A);
  k = await ban(A);
  check(`${tag} tab mở từ trước lần cập nhật sang màn chưa mở bao giờ vẫn chạy, tệp của màn đó là bản mới`, k.ve && k.moi.includes(MAN_KHAC) && !k.moi.includes('shell.js') && !A.loi.length, J([k, A.loi]));
  check(`${tag} … tệp đó không bị giữ lại dưới địa chỉ của phiên bản cũ`, A.tep.some(([u]) => u.endsWith(MAN_KHAC)) && A.tep.every(([, c]) => c === 'no-cache'), J(A.tep));
  N = await moTab();
  lai = await taiLai(N);
  k = await ban(N);
  check(`${tag} mở lại lần nữa: vẫn bản mới, không tải lại tệp nào`, J(k.moi) === J(CAN) && !N.loi.length && !lai.length, J([k, lai]));
  await b.close();
}

// ── quacu ────────────────────────────────────────────────────────────────────────────────────────────────────────────
async function nhomQuaCu({ goc }) {
  /** Trình duyệt không chạy được shell.js. khongHieu: vì chưa có ?. và ??; không thì vì tệp hỏng. */
  const bang = async (khongHieu) => {
    const { ctx, p } = await mo(goc, '/vc', { cho: false, truoc: async (t) => {
      await t.route((u) => u.pathname.endsWith('/shell.js'), (r) => r.fulfill({ contentType: 'text/javascript', body: 'let x = ;' }));
      if (khongHieu) await t.addInitScript(() => { const F = window.Function; window.Function = function Gia(...a) { if (/\?\.|\?\?/.test(a.join())) throw new SyntaxError('Unexpected token'); return new F(...a); }; });
    } });
    await ngu(300);
    const chu = await p.evaluate(() => document.querySelector('#vc-view').innerText);
    await ctx.close();
    return chu;
  };
  let chu = await bang(true);
  check('iOS dưới 13.4: nói máy quá cũ, cần iOS 13.4, không để trang trắng', /iOS 13\.4 trở lên/.test(chu), chu);
  chu = await bang(false);
  check('… tệp hỏng trên máy đời mới: không đổ cho máy cũ', !/iOS/.test(chu), chu);
}

// ── chạy ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
console.log('='.repeat(78));
console.log('may_cu_ui_check — /vc trên iPhone cũ, chạy thật trong Chromium');
console.log('='.repeat(78));
trinhDuyet = await chromium.launch({ ...CHROME, args: ['--no-sandbox'] });
try {
  const co = (n) => !CHON.length || CHON.includes(n);
  const S = ['noi', 'khe', 'pdf', 'quacu'].some(co) ? await moMayChu('chung') : null;
  const viec = [
    ...(co('noi') ? [['noi', () => nhomNoi(S, 390, 664)], ['noi', () => nhomNoi(S, 320, 454)]] : []),
    ...(co('khe') ? [['khe', () => nhomKhe(S)]] : []),
    ...(co('pdf') ? [['pdf', () => nhomPdf(S)]] : []),
    ...(co('quacu') ? [['quacu', () => nhomQuaCu(S)]] : []),
    ...(co('capnhat') ? [['capnhat', nhomCapNhat]] : []),
  ];
  await Promise.all([0, 1, 2].map(async () => {
    for (let v = viec.shift(); v; v = viec.shift()) {
      const [ten, chay] = v;
      await chay().catch((e) => check(`nhóm ${ten} chạy hết`, false, e.stack));
    }
  }));
} finally { await trinhDuyet.close(); }
console.log('='.repeat(78));
console.log(hong ? `KẾT QUẢ: CHƯA ĐẠT — ${hong} mục hỏng` : 'KẾT QUẢ: ĐẠT — cổng /vc hiện đúng trên iPhone cũ, cập nhật xong mở lần đầu đã là bản mới');
process.exit(hong ? 1 : 0);
