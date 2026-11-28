/*
 * C01 ログイン：「ログイン情報を保存する」（要件定義書 11・15章）
 *
 * ブラウザのパスワード管理機能は「ログインフォームが通常送信され、ログインに
 * 成功して次の画面へ移った」ときに保存の確認を出す。そこで次のように分ける。
 *
 * 1. まずサーバーへ事前確認を送り、認証できるかだけを確認する。
 * 2. チェックあり・認証成功・変更後のパスワード（初期パスワードではない）の場合だけ、
 *    フォームを通常送信してログインする。→ ブラウザが「パスワードを保存」を確認する。
 * 3. それ以外（チェックなし・初期パスワード）はサーバー側でログイン済みになるので、
 *    そのまま移動する。フォームを通常送信しないため、アプリから保存を依頼しない。
 *
 * 自動ログインやアプリ独自の保存（localStorage 等）は行わない。
 * 既存の保存内容を消す処理も行わない。
 * JavaScript が使えない場合はフォームの通常送信でログインできる。
 */
(() => {
  "use strict";

  // 04章：打刻後の結果（種別と時刻）を読み上げでも伝える。
  // 表示済みのライブ領域の文字を入れ直し、支援技術に変更として通知させる。
  const clockResult = document.querySelector("[data-clock-result] span");
  if (clockResult) {
    const text = clockResult.textContent;
    clockResult.textContent = "";
    const announce = window.setTimeout(() => { clockResult.textContent = text; }, 300);
    window.addEventListener("pagehide", () => {
      window.clearTimeout(announce);
      clockResult.closest("[data-clock-result]").remove();
    }, { once: true });
  }

  const form = document.querySelector("[data-login-form]");
  if (!form || typeof window.fetch !== "function") return;

  const errorBox = document.getElementById("login-form-errors");
  const errorList = errorBox ? errorBox.querySelector("[data-login-error-list]") : null;
  const submitButton = form.querySelector('button[type="submit"]');
  const COMMON_ERROR = "社員番号またはパスワードを確認してください。";
  // アイコンを含む元の表示（テンプレートに書いた固定の HTML）を保存し、送信後に戻す。
  const originalLabel = submitButton ? submitButton.innerHTML : "";

  let submitting = false;
  // 事前確認のあと、ブラウザに保存を確認させるための通常送信を通すフラグ。
  let nativeSubmitAllowed = false;

  const setBusy = (busy) => {
    submitting = busy;
    if (!submitButton) return;
    submitButton.disabled = busy;
    if (busy) {
      submitButton.textContent = "ログイン中…";
    } else {
      submitButton.innerHTML = originalLabel;
    }
  };

  const showErrors = (messages) => {
    if (!errorBox || !errorList) return;
    errorList.replaceChildren(...messages.map((text) => {
      const paragraph = document.createElement("p");
      paragraph.textContent = text;
      return paragraph;
    }));
    errorBox.hidden = false;
    errorBox.focus();
  };

  const sameOrigin = (url) => {
    try {
      return new URL(url, window.location.href).origin === window.location.origin;
    } catch (error) {
      return false;
    }
  };

  const submitNatively = () => {
    nativeSubmitAllowed = true;
    // ユーザーの送信と同じ扱いになる requestSubmit() を優先する（submit イベントは
    // nativeSubmitAllowed で素通しする）。未対応のブラウザだけ submit() を使う。
    if (typeof form.requestSubmit === "function") {
      form.requestSubmit();
    } else {
      HTMLFormElement.prototype.submit.call(form);
    }
  };

  // 戻る操作でページが復元された場合に、送信中の状態を残さない。
  window.addEventListener("pageshow", () => {
    nativeSubmitAllowed = false;
    setBusy(false);
  });

  form.addEventListener("submit", async (event) => {
    if (nativeSubmitAllowed) return;

    event.preventDefault();
    if (submitting) return;
    setBusy(true);

    let data = null;
    try {
      const response = await fetch(form.getAttribute("action") || window.location.href, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        headers: {
          "Accept": "application/json",
          "X-Login-Mode": "preflight",
        },
      });
      const contentType = response.headers.get("Content-Type") || "";
      if (contentType.includes("application/json")) {
        data = await response.json();
      }
    } catch (error) {
      data = null;
    }

    if (data && data.ok && data.store_credential) {
      // チェックあり・認証成功・変更後のパスワード：通常送信でログインし、
      // ブラウザ標準の「パスワードを保存」確認を出させる。
      submitNatively();
      return;
    }

    if (data && data.ok && typeof data.redirect === "string" && sameOrigin(data.redirect)) {
      window.location.assign(data.redirect);
      return;
    }

    // 認証情報は再表示しない。チェックの状態はそのまま残す。
    if (form.elements.password) form.elements.password.value = "";
    setBusy(false);
    showErrors(data && Array.isArray(data.errors) && data.errors.length ? data.errors : [COMMON_ERROR]);
  });
})();
