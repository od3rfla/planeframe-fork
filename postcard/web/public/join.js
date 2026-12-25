// An invite link ends in #code. The part after # never leaves the browser on
// its own, so it stays out of server logs; it is sent once, from here.
const form = document.getElementById("join"), code = document.getElementById("code");
const note = document.getElementById("note");

async function enter(value) {
  note.hidden = true;
  let message = "That did not go through. Check your connection and try again.";
  try {
    const reply = await fetch("/api/join", {method: "POST", body: value.trim()});
    if (reply.ok) { location.replace("/"); return; }
    if (reply.status === 403) { message = "That invite does not work. Ask for a new one."; }
  } catch { /* the message covers it */ }
  note.textContent = message;
  note.hidden = false;
}

form.addEventListener("submit", (e) => { e.preventDefault(); enter(code.value); });
function fromLink() {
  if (location.hash.length < 2) { return; }
  let value = location.hash.slice(1);
  try { value = decodeURIComponent(value); } catch { /* use it as it is */ }
  history.replaceState(null, "", "/join");
  enter(value);
}
addEventListener("hashchange", fromLink);
fromLink();
