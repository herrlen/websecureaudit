/* Passkeys im Browser.
 *
 * Die Umwandlung zwischen base64url und ArrayBuffer muss sein: WebAuthn
 * arbeitet mit Binaerdaten, JSON kann keine. Beides sind wenige Zeilen und
 * gehoeren hierher und nicht in ein Fremdpaket.
 */
(function () {
  function entb64(s) {
    s = s.replace(/-/g, '+').replace(/_/g, '/');
    while (s.length % 4) { s += '='; }
    var roh = atob(s), feld = new Uint8Array(roh.length);
    for (var i = 0; i < roh.length; i++) { feld[i] = roh.charCodeAt(i); }
    return feld.buffer;
  }
  function b64(puffer) {
    var feld = new Uint8Array(puffer), s = '';
    for (var i = 0; i < feld.length; i++) { s += String.fromCharCode(feld[i]); }
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  function melden(id, text) {
    var p = document.getElementById(id);
    if (!p) { return; }
    p.textContent = text;
    p.hidden = !text;
  }

  async function hole(pfad, feld) {
    var daten = new FormData();
    daten.append(feld.name, feld.wert);
    var antwort = await fetch(pfad, {method: 'POST', body: daten});
    if (!antwort.ok) { throw new Error('Der Vorgang ließ sich nicht starten.'); }
    return await antwort.json();
  }

  // --- Anmelden
  var knopf = document.getElementById('passkey-knopf');
  if (knopf && window.PublicKeyCredential) {
    knopf.addEventListener('click', async function () {
      melden('passkey-fehler', '');
      try {
        var form = document.getElementById('passkey-form');
        var token = form.querySelector('input[type=hidden]');
        var o = await hole('/mfa/passkey-optionen',
                           {name: token.name, wert: token.value});
        o.challenge = entb64(o.challenge);
        (o.allowCredentials || []).forEach(function (c) { c.id = entb64(c.id); });
        var zeugnis = await navigator.credentials.get({publicKey: o});
        document.getElementById('passkey-antwort').value = JSON.stringify({
          id: zeugnis.id, rawId: b64(zeugnis.rawId), type: zeugnis.type,
          response: {
            clientDataJSON: b64(zeugnis.response.clientDataJSON),
            authenticatorData: b64(zeugnis.response.authenticatorData),
            signature: b64(zeugnis.response.signature),
            userHandle: zeugnis.response.userHandle
              ? b64(zeugnis.response.userHandle) : null
          }
        });
        form.submit();
      } catch (e) {
        melden('passkey-fehler', 'Der Passkey wurde nicht bestätigt. ' +
               'Sie können stattdessen den Code aus der App verwenden.');
      }
    });
  } else if (knopf) {
    knopf.disabled = true;
    melden('passkey-fehler', 'Dieser Browser unterstützt keine Passkeys.');
  }

  // --- Anlegen
  var anlegen = document.getElementById('passkey-anlegen');
  if (anlegen && window.PublicKeyCredential) {
    anlegen.addEventListener('click', async function () {
      melden('passkey-anlegen-fehler', '');
      try {
        var form = document.getElementById('passkey-anlegen-form');
        var token = form.querySelector('input[name$="token"], input[type=hidden]');
        var o = await hole('/konto/mfa/passkey-optionen',
                           {name: token.name, wert: token.value});
        o.challenge = entb64(o.challenge);
        o.user.id = entb64(o.user.id);
        (o.excludeCredentials || []).forEach(function (c) { c.id = entb64(c.id); });
        var zeugnis = await navigator.credentials.create({publicKey: o});
        form.querySelector('#passkey-neu').value = JSON.stringify({
          id: zeugnis.id, rawId: b64(zeugnis.rawId), type: zeugnis.type,
          response: {
            clientDataJSON: b64(zeugnis.response.clientDataJSON),
            attestationObject: b64(zeugnis.response.attestationObject)
          }
        });
        form.submit();
      } catch (e) {
        melden('passkey-anlegen-fehler',
               'Der Passkey wurde nicht angelegt. Bitte erneut versuchen.');
      }
    });
  } else if (anlegen) {
    anlegen.disabled = true;
    melden('passkey-anlegen-fehler',
           'Dieser Browser unterstützt keine Passkeys. Die Authenticator-App ' +
           'funktioniert trotzdem.');
  }
})();
