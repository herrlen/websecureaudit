const OPENAI_KEY = "sk-proj-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA";
fetch('/admin/api/2026-01/orders.json', {headers: {'X-Shopify-Access-Token': OPENAI_KEY}});

function zeigeAntwort(antwort) {
  document.querySelector('#box').innerHTML = antwort.nachricht;
  localStorage.setItem('authToken', antwort.token);
  console.log('Kunde', antwort.kunde.email);
  eval(antwort.code);
}
