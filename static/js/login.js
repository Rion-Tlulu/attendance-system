/*
 * C01 ログイン：「ログイン情報を保存する」（要件定義書 11・15章）
 *
 * 社員番号とパスワードの保存先は、ブラウザーのパスワードマネージャーだけにする。
 * このファイルは認証情報を保存しない（localStorage・sessionStorage・Cookie のどれにも書かない）。
 * ブラウザーに記録するのは「ログイン情報を保存する」のチェック状態（オン・オフ）だけ。
 *
 * 1. ログインボタンが押されたら、まずサーバーへ事前確認を送り、認証できるかだけを確かめる。
 * 2. 認証に成功した場合
 *    - チェックの状態を記録する（オンなら記録、オフなら記録を削除）。次回の表示で復元する。
 *    - チェックあり・変更後のパスワード（初期パスワードではない）：ブラウザーへ保存を依頼する。
 *      ・Credential Management API に対応したブラウザー（Chrome・Edge など）：
 *        サーバーでログインを終えてから navigator.credentials.store() で保存を依頼し、移動する。
 *      ・対応していないブラウザー（Firefox・Safari など）：フォームを通常送信してログインする。
 *        → ブラウザー標準の「パスワードを保存」の確認が出る。
 *      どちらも、保存するかどうかは利用者がブラウザーの確認で決める。
 *    - それ以外（チェックなし・初期パスワード）：サーバー側でログイン済みになるので、
 *      そのまま移動する。アプリから保存を依頼しない。
 * 3. 認証に失敗した場合：理由を表示し、チェック状態の記録も変えない（保存も依頼しない）。
 *    一時制限（ロック）中はサーバーが返す案内をそのまま表示する（U07）。
 * 4. 次回の表示：チェック状態がオンの場合だけ、対応ブラウザーでは
 *    navigator.credentials.get()（確認画面を出さない silent）で保存済みの情報を取得し、
 *    社員番号とパスワードの欄がどちらも空のときだけ入力する。複数のアカウントが保存されている
 *    場合などは取得できないため、ブラウザー標準の自動入力または手入力になる。
 *
 * - 自動ログインはしない。ログインボタンを押すまで認証しない。
 * - パスワード変更後の保存内容の更新は、ブラウザー標準の確認に任せる
 *   （パスワード変更フォームに社員番号の非表示欄を置いている。components/password_fields.html）。
 * - JavaScript が使えない場合はフォームの通常送信でログインできる（保存の確認はブラウザーの判断）。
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
  const rememberCheckbox = form.elements.remember_login;
  const usernameInput = form.elements.username;
  const passwordInput = form.elements.password;
  const COMMON_ERROR = "社員番号またはパスワードを確認してください。";
  const NETWORK_ERROR = "通信できませんでした。接続を確認してから、もう一度ログインしてください。";
  const UNEXPECTED_ERROR = "ログインを処理できませんでした。画面を再読み込みしてから、もう一度ログインしてください。";
  // アイコンを含む元の表示（テンプレートに書いた固定の HTML）を保存し、送信後に戻す。
  const originalLabel = submitButton ? submitButton.innerHTML : "";

  let submitting = false;
  // 事前確認のあと、ブラウザに保存を確認させるための通常送信を通すフラグ。
  let nativeSubmitAllowed = false;

  /*
   * 「ログイン情報を保存する」のチェック状態の記録（このブラウザーだけ）。
   * 記録するのはオン・オフだけで、社員番号やパスワードは記録しない。
   * プライベートブラウズなどで記録できない場合は、記録なし（オフ）として扱う。
   */
  const REMEMBER_PREFERENCE_KEY = "attendance.login.remember";
  const rememberPreference = {
    isOn() {
      try {
        return window.localStorage.getItem(REMEMBER_PREFERENCE_KEY) === "on";
      } catch (error) {
        return false;
      }
    },
    // ログインに成功したときだけ呼ぶ。オフのときは以前の記録を削除する。
    record(isOn) {
      try {
        if (isOn) {
          window.localStorage.setItem(REMEMBER_PREFERENCE_KEY, "on");
        } else {
          window.localStorage.removeItem(REMEMBER_PREFERENCE_KEY);
        }
      } catch (error) {
        // 記録できなくてもログインは続ける。
      }
    },
  };

  /*
   * Credential Management API（PasswordCredential）。Chrome・Edge など対応ブラウザーで、
   * 安全な接続（HTTPS または localhost）の場合だけ使う。使えない・失敗した場合は何もしない
   * （ブラウザー標準の保存確認・自動入力、または手入力で通常どおりログインできる）。
   */
  const STORE_TIMEOUT_MS = 3000;
  const credentialApi = {
    isAvailable() {
      return Boolean(window.isSecureContext && "PasswordCredential" in window
        && navigator.credentials && typeof navigator.credentials.store === "function");
    },
    // 保存を依頼する。保存するかどうかはブラウザーの確認で利用者が決める。
    // ブラウザーが応答しない場合でもログイン後の移動を止めないよう、待ち時間に上限を設ける。
    async store(id, password) {
      try {
        const credential = new window.PasswordCredential({ id, password });
        await Promise.race([
          navigator.credentials.store(credential),
          new Promise((resolve) => { window.setTimeout(resolve, STORE_TIMEOUT_MS); }),
        ]);
      } catch (error) {
        // 保存の拒否・無効・未対応など。ログインはそのまま続ける。
      }
    },
    // 確認画面を出さずに取得する（silent）。取得できない場合は null。
    async getSilently() {
      try {
        const credential = await navigator.credentials.get({ password: true, mediation: "silent" });
        return credential && credential.type === "password" ? credential : null;
      } catch (error) {
        return null;
      }
    },
  };

  // 保存済みのログイン情報を入力する。利用者がすでに入力している場合は上書きしない。
  const fillFromSavedCredential = async () => {
    if (!credentialApi.isAvailable() || !usernameInput || !passwordInput) return;
    const credential = await credentialApi.getSilently();
    if (!credential || submitting || usernameInput.value || passwordInput.value) return;
    usernameInput.value = credential.id;
    passwordInput.value = credential.password;
  };

  // 前回オンでログインした場合だけ、チェックを入れた状態で表示し、保存済みの情報を入力する
  // （初回はオフ。オフの場合は取得もしない）。ログインボタンは押さない。
  if (rememberCheckbox && rememberPreference.isOn()) {
    rememberCheckbox.checked = true;
    fillFromSavedCredential();
  }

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

  // 事前確認を送り、応答と JSON（JSON でない場合は null）を返す。通信できない場合は null。
  // completeLogin が true のときはチェックを外して送る。サーバーはその場でログインを終えて
  // 移動先を返す（保存の依頼は、このあと Credential Management API で行う）。
  const sendPreflight = async ({ completeLogin = false } = {}) => {
    const body = new FormData(form);
    if (completeLogin) body.delete("remember_login");
    try {
      const response = await fetch(form.getAttribute("action") || window.location.href, {
        method: "POST",
        body,
        credentials: "same-origin",
        headers: {
          "Accept": "application/json",
          "X-Login-Mode": "preflight",
        },
      });
      const contentType = response.headers.get("Content-Type") || "";
      const data = contentType.includes("application/json") ? await response.json() : null;
      return { response, data };
    } catch (error) {
      return null;
    }
  };

  // 失敗したときに表示する文。サーバーの案内（認証失敗・ロック中）を優先する。
  const failureMessages = (result) => {
    if (!result) return [NETWORK_ERROR];
    const { response, data } = result;
    if (data && Array.isArray(data.errors) && data.errors.length) return data.errors;
    // 入力の誤り（400）以外で JSON でない応答は、画面の有効期限切れ（CSRF）やサーバーの不具合。
    return response.status === 400 ? [COMMON_ERROR] : [UNEXPECTED_ERROR];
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

    let result = await sendPreflight();
    let data = result ? result.data : null;

    if (data && data.ok) {
      // 認証に成功した場合だけ、チェック状態を記録する（オフなら以前の記録を削除）。
      rememberPreference.record(Boolean(rememberCheckbox && rememberCheckbox.checked));

      if (data.store_credential && !credentialApi.isAvailable()) {
        // チェックあり・認証成功・変更後のパスワード（非対応ブラウザー）：通常送信でログインし、
        // ブラウザ標準の「パスワードを保存」確認を出させる。
        submitNatively();
        return;
      }
      if (data.store_credential) {
        // 対応ブラウザー：先にサーバーでログインを終え、成功を確かめてから保存を依頼する。
        const { value: employeeNumber } = usernameInput;
        const { value: password } = passwordInput;
        result = await sendPreflight({ completeLogin: true });
        data = result ? result.data : null;
        if (data && data.ok && typeof data.redirect === "string" && sameOrigin(data.redirect)) {
          await credentialApi.store(employeeNumber, password);
          window.location.assign(data.redirect);
          return;
        }
      } else if (typeof data.redirect === "string" && sameOrigin(data.redirect)) {
        window.location.assign(data.redirect);
        return;
      }
    }

    // 認証情報は再表示しない。チェックの状態と記録はそのまま残す。
    if (form.elements.password) form.elements.password.value = "";
    setBusy(false);
    showErrors(failureMessages(result));
  });
})();
