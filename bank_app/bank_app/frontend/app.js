"use strict";
/* SPA личного кабинета банка: чистый JS + Bootstrap, роутинг по location.hash.
   Весь пользовательский текст выводится через esc() — защита от XSS. */

const state = { me: null };
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (n) => new Intl.NumberFormat("ru-RU", { style: "currency", currency: "RUB" }).format(n);
const dateStr = (s) => (s ? new Date(s + "Z").toLocaleString("ru-RU") : "—");
const go = (h) => (location.hash === h ? route() : (location.hash = h));
const flash = (msg, type = "danger") => ($("#flash").innerHTML = `<div class="alert alert-${type}">${esc(msg)}</div>`);

const KIND = { deposit: "Пополнение", withdraw: "Снятие", transfer: "Перевод", loan: "Кредит" };
const STATUS = {
  pending: ["warning text-dark", "На рассмотрении"],
  approved: ["success", "Одобрена"],
  rejected: ["danger", "Отклонена"],
};
const badge = (st) => `<span class="badge bg-${STATUS[st][0]}">${STATUS[st][1]}</span>`;

/* ---------- работа с API ---------- */
function errorText(data) {
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) return data.detail.map((e) => `${(e.loc || []).slice(1).join(".")}: ${e.msg}`).join("; ");
  return "Ошибка запроса";
}

async function api(path, { method = "GET", body, auth = true } = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = localStorage.getItem("token");
  if (auth && token) headers.Authorization = "Bearer " + token;
  const res = await fetch("/api" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && auth) {
      localStorage.removeItem("token");
      state.me = null;
      go("#/login");
    }
    throw new Error(errorText(data));
  }
  return data;
}

function onSubmit(selector, handler) {
  $(selector).addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await handler(Object.fromEntries(new FormData(e.target)));
    } catch (err) {
      flash(err.message);
    }
  });
}

function logout() {
  localStorage.removeItem("token");
  state.me = null;
  go("#/login");
}

/* ---------- навигация ---------- */
function renderNav() {
  const me = state.me;
  let links = `<a class="nav-link text-white" href="#/login">Вход</a><a class="nav-link text-white" href="#/register">Регистрация</a>`;
  if (me && me.role === "admin") links = `<a class="nav-link text-white" href="#/admin">Панель администратора</a>`;
  if (me && me.role === "client")
    links = `<a class="nav-link text-white" href="#/accounts">Счета</a><a class="nav-link text-white" href="#/transfer">Перевод</a><a class="nav-link text-white" href="#/loans">Кредиты</a>`;
  const right = me
    ? `<span class="navbar-text text-white me-3">${esc(me.full_name)}</span><button id="logout" class="btn btn-outline-light btn-sm">Выйти</button>`
    : "";
  $("#nav").innerHTML = `<div class="container flex-wrap"><a class="navbar-brand" href="#/">🏦 Банк</a><div class="navbar-nav flex-row gap-3 me-auto">${links}</div><div class="d-flex align-items-center">${right}</div></div>`;
  const btn = $("#logout");
  if (btn) btn.onclick = logout;
}

/* ---------- страницы ---------- */
const field = (label, name, attrs = "") =>
  `<div class="mb-3"><label class="form-label">${label}</label><input name="${name}" class="form-control" ${attrs}></div>`;

function viewLogin() {
  $("#app").innerHTML = `<div class="card mx-auto" style="max-width:420px"><div class="card-body">
    <h4 class="mb-3">Вход</h4><form id="f">
    ${field("Email", "email", 'type="email" required')}${field("Пароль", "password", 'type="password" required')}
    <button class="btn btn-primary w-100">Войти</button></form></div></div>`;
  onSubmit("#f", async (d) => {
    const t = await api("/auth/login", { method: "POST", body: d, auth: false });
    localStorage.setItem("token", t.access_token);
    state.me = await api("/auth/me");
    go(state.me.role === "admin" ? "#/admin" : "#/accounts");
  });
}

function viewRegister() {
  $("#app").innerHTML = `<div class="card mx-auto" style="max-width:420px"><div class="card-body">
    <h4 class="mb-3">Регистрация</h4><form id="f">
    ${field("ФИО", "full_name", "required minlength=2 maxlength=120")}
    ${field("Email", "email", 'type="email" required')}
    ${field("Пароль (мин. 8 символов, буквы и цифры)", "password", 'type="password" required minlength=8')}
    <button class="btn btn-primary w-100">Создать аккаунт</button></form></div></div>`;
  onSubmit("#f", async (d) => {
    await api("/auth/register", { method: "POST", body: d, auth: false });
    const t = await api("/auth/login", { method: "POST", body: { email: d.email, password: d.password }, auth: false });
    localStorage.setItem("token", t.access_token);
    state.me = await api("/auth/me");
    go("#/accounts");
  });
}

async function viewAccounts() {
  const accs = await api("/accounts");
  const cards = accs
    .map(
      (a) => `<div class="col-md-6"><div class="card h-100"><div class="card-body">
      <div class="text-muted small">${esc(a.name)}</div><div class="fs-3">${money(a.balance)}</div>
      <div class="small text-muted mb-2">${esc(a.number)}</div>
      <a class="btn btn-outline-primary btn-sm" href="#/accounts/${a.id}">Открыть</a></div></div></div>`
    )
    .join("");
  $("#app").innerHTML = `<h4 class="mb-3">Мои счета</h4>
    <div class="row g-3 mb-4">${cards || '<p class="text-muted">Счетов пока нет — откройте первый.</p>'}</div>
    <div class="card"><div class="card-body"><h6>Открыть новый счёт</h6>
    <form id="f" class="row g-2"><div class="col"><input name="name" class="form-control" placeholder="Название, например «Накопительный»" required maxlength="60"></div>
    <div class="col-auto"><button class="btn btn-primary">Открыть</button></div></form></div></div>`;
  onSubmit("#f", async (d) => {
    await api("/accounts", { method: "POST", body: d });
    await viewAccounts();
    flash("Счёт открыт", "success");
  });
}

async function viewAccount(id) {
  const a = await api(`/accounts/${id}`);
  $("#app").innerHTML = `<a href="#/accounts">← Все счета</a>
    <div class="card my-3"><div class="card-body">
      <div class="text-muted">${esc(a.name)}</div><div class="display-6">${money(a.balance)}</div>
      <div class="small text-muted">Номер счёта: ${esc(a.number)}</div></div></div>
    <div class="row g-3 mb-4">
      <div class="col-md-4"><form id="dep" class="card card-body"><h6>Пополнить</h6>
        <input name="amount" type="number" step="0.01" min="0.01" class="form-control mb-2" required><button class="btn btn-success btn-sm">Пополнить</button></form></div>
      <div class="col-md-4"><form id="wd" class="card card-body"><h6>Снять</h6>
        <input name="amount" type="number" step="0.01" min="0.01" class="form-control mb-2" required><button class="btn btn-warning btn-sm">Снять</button></form></div>
      <div class="col-md-4"><form id="ren" class="card card-body"><h6>Переименовать</h6>
        <input name="name" class="form-control mb-2" value="${esc(a.name)}" required maxlength="60"><button class="btn btn-secondary btn-sm">Сохранить</button></form></div>
    </div>
    <h5>История операций</h5>
    <div class="table-responsive"><table class="table table-sm bg-white"><thead><tr><th>Дата</th><th>Тип</th><th>Описание</th><th class="text-end">Сумма</th></tr></thead><tbody id="tx"></tbody></table></div>
    <div class="d-flex gap-2 mb-4"><button id="prev" class="btn btn-outline-secondary btn-sm">← Назад</button><button id="next" class="btn btn-outline-secondary btn-sm">Вперёд →</button></div>
    <button id="close" class="btn btn-outline-danger btn-sm">Закрыть счёт</button>`;

  const PAGE = 10;
  let page = 0;
  async function loadTx() {
    const txs = await api(`/accounts/${id}/transactions?skip=${page * PAGE}&limit=${PAGE}`);
    $("#tx").innerHTML =
      txs
        .map((t) => {
          const income = t.to_account_id === a.id;
          return `<tr><td>${dateStr(t.created_at)}</td><td>${KIND[t.kind]}</td><td>${esc(t.description)}</td>
            <td class="text-end ${income ? "text-success" : "text-danger"}">${income ? "+" : "−"}${money(t.amount)}</td></tr>`;
        })
        .join("") || '<tr><td colspan="4" class="text-muted">Операций нет</td></tr>';
    $("#prev").disabled = page === 0;
    $("#next").disabled = txs.length < PAGE;
  }
  $("#prev").onclick = () => { page--; loadTx().catch((e) => flash(e.message)); };
  $("#next").onclick = () => { page++; loadTx().catch((e) => flash(e.message)); };
  await loadTx();

  const act = (sel, path, method, msg) =>
    onSubmit(sel, async (d) => {
      await api(`/accounts/${id}${path}`, { method, body: d });
      await viewAccount(id);
      flash(msg, "success");
    });
  act("#dep", "/deposit", "POST", "Счёт пополнен");
  act("#wd", "/withdraw", "POST", "Средства сняты");
  act("#ren", "", "PATCH", "Название изменено");
  $("#close").onclick = async () => {
    if (!confirm("Закрыть счёт? Остаток должен быть нулевым.")) return;
    try {
      await api(`/accounts/${id}`, { method: "DELETE" });
      go("#/accounts");
    } catch (e) { flash(e.message); }
  };
}

async function viewTransfer() {
  const accs = await api("/accounts");
  if (!accs.length) { $("#app").innerHTML = '<p>Сначала <a href="#/accounts">откройте счёт</a>.</p>'; return; }
  const opts = accs.map((a) => `<option value="${a.id}">${esc(a.name)} — ${money(a.balance)}</option>`).join("");
  $("#app").innerHTML = `<div class="card mx-auto" style="max-width:520px"><div class="card-body"><h4 class="mb-3">Перевод по номеру счёта</h4>
    <form id="f"><div class="mb-3"><label class="form-label">Со счёта</label><select name="from_account_id" class="form-select">${opts}</select></div>
    ${field("Номер счёта получателя (20 цифр)", "to_account_number", 'required pattern="\\d{20}" maxlength=20')}
    ${field("Сумма, ₽", "amount", 'type="number" step="0.01" min="0.01" required')}
    ${field("Комментарий", "description", "maxlength=255")}
    <button class="btn btn-primary w-100">Перевести</button></form></div></div>`;
  onSubmit("#f", async (d) => {
    await api("/transfers", { method: "POST", body: { ...d, from_account_id: Number(d.from_account_id), description: d.description || null } });
    await viewTransfer();
    flash("Перевод выполнен", "success");
  });
}

async function viewLoans() {
  const [loans, accs] = await Promise.all([api("/loans"), api("/accounts")]);
  const rows = loans
    .map(
      (l) => `<tr><td>${l.id}</td><td>${money(l.amount)}</td><td>${l.term_months} мес.</td><td>${money(l.monthly_payment)}</td>
      <td>${esc(l.purpose)}</td><td>${badge(l.status)}<div class="small text-muted">${esc(l.admin_comment)}</div></td>
      <td>${l.status === "pending" ? `<button class="btn btn-outline-danger btn-sm" data-del="${l.id}">Отозвать</button>` : ""}</td></tr>`
    )
    .join("");
  const opts = accs.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join("");
  $("#app").innerHTML = `<h4 class="mb-3">Кредиты</h4>
    <div class="table-responsive mb-4"><table class="table table-sm bg-white"><thead><tr><th>№</th><th>Сумма</th><th>Срок</th><th>Платёж/мес</th><th>Цель</th><th>Статус</th><th></th></tr></thead>
    <tbody>${rows || '<tr><td colspan="7" class="text-muted">Заявок пока нет</td></tr>'}</tbody></table></div>
    <div class="card"><div class="card-body"><h6>Подать заявку</h6>
    ${accs.length ? `<form id="f" class="row g-2">
      <div class="col-md-3"><select name="account_id" class="form-select">${opts}</select></div>
      <div class="col-md-3"><input name="amount" type="number" step="0.01" min="1000" max="5000000" placeholder="Сумма, ₽" class="form-control" required></div>
      <div class="col-md-2"><input name="term_months" type="number" min="3" max="120" placeholder="Срок, мес." class="form-control" required></div>
      <div class="col-md-3"><input name="purpose" placeholder="Цель кредита" class="form-control" required minlength=3 maxlength=255></div>
      <div class="col-md-1"><button class="btn btn-primary w-100">OK</button></div></form>
      <div class="form-text">Ставка 15% годовых, аннуитетный платёж. Деньги придут на выбранный счёт после одобрения.</div>`
      : '<p class="text-muted mb-0">Для заявки нужен открытый счёт.</p>'}</div></div>`;
  if (accs.length)
    onSubmit("#f", async (d) => {
      await api("/loans", { method: "POST", body: { ...d, account_id: Number(d.account_id), term_months: Number(d.term_months) } });
      await viewLoans();
      flash("Заявка отправлена", "success");
    });
  $("#app").onclick = async (e) => {
    const id = e.target.dataset && e.target.dataset.del;
    if (!id || !confirm("Отозвать заявку?")) return;
    try { await api(`/loans/${id}`, { method: "DELETE" }); await viewLoans(); flash("Заявка отозвана", "success"); }
    catch (err) { flash(err.message); }
  };
}

async function viewAdmin(query = "") {
  const [stats, users, loans] = await Promise.all([
    api("/admin/stats"),
    api("/admin/users" + (query ? `?q=${encodeURIComponent(query)}` : "")),
    api("/admin/loans?status=pending"),
  ]);
  const stat = (t, v) => `<div class="col-6 col-md-3"><div class="card text-center"><div class="card-body py-2"><div class="small text-muted">${t}</div><div class="fs-5">${v}</div></div></div></div>`;
  const loanRows = loans
    .map(
      (l) => `<tr><td>${l.id}</td><td>${esc(l.applicant_email)}</td><td>${money(l.amount)}</td><td>${l.term_months} мес.</td><td>${esc(l.purpose)}</td>
      <td class="text-nowrap"><button class="btn btn-success btn-sm" data-act="approve" data-id="${l.id}">Одобрить</button>
      <button class="btn btn-danger btn-sm" data-act="reject" data-id="${l.id}">Отклонить</button></td></tr>`
    )
    .join("");
  const userRows = users
    .map(
      (u) => `<tr><td>${u.id}</td><td>${esc(u.email)}</td><td>${esc(u.full_name)}</td><td>${u.role}</td>
      <td>${u.is_active ? '<span class="badge bg-success">Активен</span>' : '<span class="badge bg-secondary">Заблокирован</span>'}</td>
      <td>${u.id === state.me.id ? "" : `<button class="btn btn-outline-secondary btn-sm" data-act="${u.is_active ? "block" : "unblock"}" data-id="${u.id}">${u.is_active ? "Заблокировать" : "Разблокировать"}</button>`}</td></tr>`
    )
    .join("");
  $("#app").innerHTML = `<h4 class="mb-3">Панель администратора</h4>
    <div class="row g-2 mb-4">${stat("Клиентов", stats.users)}${stat("Счетов", stats.accounts)}${stat("Средства на счетах", money(stats.total_balance))}${stat("Операций", stats.transactions)}
      ${stat("Заявок на рассмотрении", stats.loans_pending)}${stat("Одобрено", stats.loans_approved)}${stat("Отклонено", stats.loans_rejected)}</div>
    <h5>Заявки на кредит (на рассмотрении)</h5>
    <div class="table-responsive mb-4"><table class="table table-sm bg-white"><thead><tr><th>№</th><th>Клиент</th><th>Сумма</th><th>Срок</th><th>Цель</th><th></th></tr></thead>
    <tbody>${loanRows || '<tr><td colspan="6" class="text-muted">Нет заявок</td></tr>'}</tbody></table></div>
    <h5>Пользователи</h5>
    <form id="search" class="row g-2 mb-2"><div class="col"><input name="q" class="form-control" placeholder="Поиск по email или ФИО" value="${esc(query)}"></div><div class="col-auto"><button class="btn btn-outline-primary">Найти</button></div></form>
    <div class="table-responsive"><table class="table table-sm bg-white"><thead><tr><th>ID</th><th>Email</th><th>ФИО</th><th>Роль</th><th>Статус</th><th></th></tr></thead><tbody>${userRows}</tbody></table></div>`;
  onSubmit("#search", (d) => viewAdmin(d.q.trim()));
  $("#app").onclick = async (e) => {
    const { act, id } = e.target.dataset || {};
    if (!act) return;
    try {
      if (act === "approve" || act === "reject") {
        const comment = prompt("Комментарий к решению (необязательно):") || null;
        await api(`/admin/loans/${id}/${act}`, { method: "POST", body: { comment } });
      } else {
        await api(`/admin/users/${id}`, { method: "PATCH", body: { is_active: act === "unblock" } });
      }
      await viewAdmin(query);
      flash("Готово", "success");
    } catch (err) { flash(err.message); }
  };
}

/* ---------- маршрутизатор ---------- */
// [шаблон, обработчик, доступ]: public | any | client | admin
const routes = [
  [/^#\/login$/, viewLogin, "public"],
  [/^#\/register$/, viewRegister, "public"],
  [/^#\/accounts$/, viewAccounts, "client"],
  [/^#\/accounts\/(\d+)$/, viewAccount, "client"],
  [/^#\/transfer$/, viewTransfer, "client"],
  [/^#\/loans$/, viewLoans, "client"],
  [/^#\/admin$/, () => viewAdmin(), "admin"],
];

async function route() {
  $("#flash").innerHTML = "";
  $("#app").onclick = null;
  renderNav();
  const hash = location.hash;
  if (!hash || hash === "#" || hash === "#/") return go(!state.me ? "#/login" : state.me.role === "admin" ? "#/admin" : "#/accounts");
  for (const [re, handler, access] of routes) {
    const m = hash.match(re);
    if (!m) continue;
    if (access !== "public" && !state.me) return go("#/login");
    if (access === "admin" && state.me.role !== "admin") return go("#/accounts");
    if (access === "client" && state.me.role !== "client") return go("#/admin");
    try { await handler(...m.slice(1)); } catch (e) { flash(e.message); }
    return;
  }
  $("#app").innerHTML = "<h4>Страница не найдена</h4>";
}

async function init() {
  if (localStorage.getItem("token")) {
    try { state.me = await api("/auth/me"); } catch { localStorage.removeItem("token"); }
  }
  window.addEventListener("hashchange", route);
  route();
}
init();
