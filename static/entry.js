// Shift-entry form: clone/remove worker+hours rows.
function addRow() {
  const rows = document.getElementById('rows');
  const tmpl = rows.firstElementChild.cloneNode(true);
  tmpl.querySelectorAll('select, input').forEach(el => { el.value = ''; });
  rows.appendChild(tmpl);
  tmpl.querySelector('select').focus();
}

function removeRow(btn) {
  const rows = document.getElementById('rows');
  if (rows.children.length > 1) {
    btn.closest('.entry-row').remove();
  } else {
    // keep at least one row, just clear it
    btn.closest('.entry-row').querySelectorAll('select, input').forEach(el => { el.value = ''; });
  }
}
