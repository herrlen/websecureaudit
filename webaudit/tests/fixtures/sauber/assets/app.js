async function zeigeAntwort() {
  const antwort = await fetch('/apps/mein-proxy/status').then(r => r.json());
  document.querySelector('#box').textContent = antwort.nachricht;
  document.querySelector('#kaufen').addEventListener('click', kaufen);
}
