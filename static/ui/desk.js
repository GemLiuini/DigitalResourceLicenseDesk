(() => {
  "use strict";
  const $ = (selector, parent = document) => parent.querySelector(selector);
  const all = (selector, parent = document) => [...parent.querySelectorAll(selector)];
  const html = text => new DOMParser().parseFromString(text, "text/html");
  const get = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
  const set = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private mode */ } };
  const details = $("#details");
  const confirmBox = $("#confirm");
  const account = $(".account");
  const catalogForm = $("#catalog-filters");
  const reader = $(".reader-shell");
  let serverOffset = Number(document.body.dataset.now) * 1000 - Date.now();
  let pendingConfirm;
  let clockRefresh = false;
  let pendingUpdate;
  let detailQuery;

  function autoHide(el) {
    const hide = () => el.remove();
    el.querySelector("button")?.addEventListener("click", hide);
    setTimeout(hide, el.classList.contains("error") ? 6500 : 3700);
  }
  function toast(text, error = false) {
    const el = document.createElement("div");
    el.className = error ? "toast error" : "toast";
    el.textContent = text;
    $("#toast").replaceChildren(el);
    autoHide(el);
  }
  all(".toast").forEach(autoHide);

  function setLayout(mode) {
    document.body.classList.toggle("list-mode", mode === "list");
    all("[data-layout]").forEach(item => item.setAttribute("aria-pressed", String(mode === item.dataset.layout)));
  }
  if (catalogForm) {
    setLayout(get("ld-view") || "grid");
    catalogForm.addEventListener("change", e => {
      if (e.target.name !== "q") catalogForm.requestSubmit();
    });
    catalogForm.addEventListener("submit", event => {
      event.preventDefault();
      const uri = new URL(catalogForm.action);
      for (const [k,v] of new FormData(catalogForm)) {
        if (v.trim()) uri.searchParams.set(k,v.trim());
      }
      update(uri.href, true);
    });
    $("#search-input").addEventListener("search", e => {
      if (e.target.value === "") catalogForm.requestSubmit();
    });
    window.addEventListener("popstate", () => location.reload());
  }

  // Keep membership and live seat counts coherent across tabs. Never replace a focused form.
  async function update(url = location.href, filtering = false) {
    const target = $("[data-refresh]");
    if (!target || (!filtering && (document.hidden || $("dialog[open]") ||
        target.contains(document.activeElement) || pendingUpdate || $(".table-tools input:focus")))) return;
    if (!filtering && $(".table-tools")) {
      const values = new FormData($(".table-tools"));
      const params = new URL(location.href).searchParams;
      if ([...values].some(([k, v]) => v !== (params.get(k) || ""))) return;
    }
    pendingUpdate?.abort();
    const controller = new AbortController();
    pendingUpdate = controller;
    try {
      const res = await fetch(url, {signal:controller.signal,cache:"no-store"});
      if (!res.ok || res.redirected) {
        if (res.redirected || res.status === 403) location.reload();
        else throw new Error("refresh");
        return;
      }
      const doc = html(await res.text());
      if (doc.body.dataset.user !== document.body.dataset.user) {
        location.reload();
        return;
      }
      const fragment = $("[data-refresh]", doc);
      if (!fragment || controller.signal.aborted) return;
      if (filtering && url !== location.href) history.pushState({}, "", url);
      serverOffset = Number(doc.body.dataset.now) * 1000 - Date.now();
      if (!filtering && (target.contains(document.activeElement) || $("dialog[open]"))) return;
      const scrolls = all(".table-scroll", target).map(el => el.scrollLeft);
      target.replaceWith(fragment);
      all(".table-scroll", fragment).forEach((el,i) => {el.scrollLeft = scrolls[i] || 0;});
      if ($(".bell") && $(".bell", doc)) $(".bell").replaceWith($(".bell",doc));
      clockRefresh = false;
      countDown();
    } catch (err) {
      if (err.name !== "AbortError" && filtering) location.assign(url);
    } finally {
      if (controller === pendingUpdate) pendingUpdate = null;
    }
  }

  async function showDetail(link) {
    detailQuery?.abort();
    detailQuery = new AbortController();
    const url = new URL(link.href);
    url.searchParams.set("next", location.pathname + location.search);
    try {
      const response = await fetch(url, {headers:{"X-Fragment":"details"},signal:detailQuery.signal});
      if (!response.ok) throw new Error("details");
      $("#detail-body").innerHTML = await response.text();
      details.showModal();
    } catch (err) {
      if (err.name !== "AbortError") location.assign(link.href);
    }
  }

  async function saveBookmark(form) {
    const button = $("button",form);
    if (button.disabled) return;
    button.disabled = true;
    try {
      const res = await fetch(form.action,{method:"POST",body:new FormData(form),headers:{"X-Fragment":"bookmark"}});
      if (res.redirected) { location.assign(res.url); return; }
      if (!res.ok) throw new Error("bookmark");
      const data = await res.json();
      all(".bookmark-form").filter(f => f.dataset.id === form.dataset.id).forEach(f => {
        $("button",f).setAttribute("aria-pressed",String(data.saved));
        $("button",f).title = data.saved ? "取消收藏" : "收藏";
        $("input[name=save]",f).value = data.saved ? "0" : "1";
      });
      if ($("[data-favorites]") && !data.saved) location.reload();
      else if (!details.open) toast(data.message);
    } catch {
      toast("未能更新收藏，请刷新后重试。",true);
    } finally { button.disabled = false; }
  }

  document.addEventListener("submit", e => {
    const form=e.target;
    if (form.matches(".bookmark-form")) {
      e.preventDefault();
      saveBookmark(form);
    } else if (form.dataset.confirm) {
      e.preventDefault();
      pendingConfirm=form;
      $("#confirm-title").textContent=$("button",form).textContent.trim();
      $("p",confirmBox).textContent=form.dataset.confirm;
      confirmBox.showModal();
    }
  });
  $("#yes").addEventListener("click", () => {
    confirmBox.close();
    if (pendingConfirm) pendingConfirm.submit();
    pendingConfirm = null;
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && account) account.open=false;
    if (e.key === "/" && catalogForm && !$("dialog[open]") &&
        !e.target.matches("input, textarea, select") && !(e.metaKey || e.ctrlKey || e.altKey)) {
      e.preventDefault();
      $("#search-input").focus();
    }
  });
  document.addEventListener("click", event => {
    const el=event.target;
    if (account && !account.contains(el)) account.open=false;
    if (el.closest("[data-close]")) el.closest("dialog").close();
    if (el.matches("dialog")) {
      const {top,left,right,bottom}=el.getBoundingClientRect();
      if(event.clientX<left || event.clientX>right || event.clientY<top || event.clientY>bottom) el.close();
    }
    const link=el.closest("a[data-detail]");
    if (link && !(event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)) {
      event.preventDefault();
      showDetail(link);
    }
    const mode=el.closest("[data-layout]")?.dataset.layout;
    if (mode) { setLayout(mode); set("ld-view",mode); }
    const fontChange=el.closest("[data-size]");
    if (fontChange) setFontSize(Number(get("ld-size")||18)+Number(fontChange.dataset.size));
  });

  function setFontSize(px) {
    const size = Math.min(26,Math.max(14,px || 18));
    document.documentElement.style.setProperty("--reading-size",size+"px");
    set("ld-size",String(size));
  }
  function lock(offline = false) {
    if (!reader || reader.dataset.locked) return;
    reader.dataset.locked = "1";
    $(".reader-paper")?.remove();
    $(".reading-bar")?.remove();
    if (offline) {
      $(".locked h3").textContent="暂时无法核验席位";
      $(".locked p").textContent="阅读已暂停。连接恢复后，请从我的席位继续阅读。";
    }
    $(".locked").hidden=false;
    if (confirmBox.open) confirmBox.close();
  }
  const fmt = n => String(n).padStart(2,"0");
  function countDown() {
    all("[data-clock]").forEach(el=>{
      const seconds = Math.max(0,Math.ceil(Number(el.dataset.clock) - (Date.now()+serverOffset)/1000));
      el.textContent = [Math.floor(seconds/3600), Math.floor(seconds/60)%60, seconds%60].map(fmt).join(":");
      if (!seconds) {
        if (reader) lock();
        else if (!clockRefresh) {
          clockRefresh=true;
          setTimeout(() => {clockRefresh=false;update();}, 1000);
        }
      }
    });
  }
  async function verify() {
    if (reader.dataset.locked || document.hidden) return;
    try {
      const response=await fetch(reader.dataset.verify,{cache:"no-store",signal:AbortSignal.timeout(5000)});
      if (!response.ok) return lock(response.status >= 500);
      const data=await response.json();
      if (!data.active) return lock();
      if (reader.dataset.locked) return;
      const badge=$("[data-badge]");
      if (badge) {
        badge.hidden=!data.unread;
        badge.textContent=String(data.unread);
        $(".bell").setAttribute("aria-label",`通知，${data.unread} 条未读`);
      }
      $(".reader-paper").hidden=document.hidden;
      $("[data-clock]",reader).dataset.clock=String(data.expires);
      serverOffset=data.now*1000-Date.now();
      countDown();
    } catch { lock(true); }
  }
  countDown();
  // An offer can arrive on an initially empty timer list while the page stays open.
  if (reader || $(".tabs") || $("[data-clock]")) setInterval(countDown,1000);
  if (reader) {
    setFontSize(Number(get("ld-size")||18));
    setInterval(verify,4000);
    window.addEventListener("pagehide", () => {const paper=$(".reader-paper"); if (paper) paper.hidden=true;});
    window.addEventListener("pageshow",e=>{if(e.persisted)verify();});
    document.addEventListener("visibilitychange",()=>{
      const paper=$(".reader-paper");
      if (document.hidden && paper) paper.hidden=true;
      else verify();
    });
  } else if ($("[data-refresh]")) {
    setInterval(()=>update(),13000);
    document.addEventListener("visibilitychange",()=>{if(!document.hidden)update();});
    window.addEventListener("pageshow",e=>{if(e.persisted)location.reload();});
  }
})();
