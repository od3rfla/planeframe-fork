// Keeps the pages live without reloading them. Everything also works without it.
"use strict";
(function () {
  function every(seconds, job) {
    setInterval(function () { if (!document.hidden) { job(); } }, seconds * 1000);
  }

  // The Now page: swap in fresh contents every few seconds.
  var live = document.getElementById("live");
  if (live) {
    every(3, function () {
      fetch("/", {credentials: "same-origin"}).then(function (r) { return r.text(); }).then(function (t) {
        var fresh = new DOMParser().parseFromString(t, "text/html").getElementById("live");
        if (!fresh) { return; }
        ["doing", "picture", "sky", "recent"].forEach(function (id) {
          var a = document.getElementById(id), b = fresh.querySelector("#" + id);
          if (a && a.contains(document.activeElement)) { return; }   // a button there is in use
          if (a && b && a.innerHTML !== b.innerHTML) { a.innerHTML = b.innerHTML; }
        });
      }).catch(function () {});
    });
  }

  // The button that opens the borderless view, sized like the real screen.
  var open = document.getElementById("frame-link");
  if (open) {
    open.addEventListener("click", function (e) {
      e.preventDefault();
      window.open("/frame", "postcard", "popup,width=" + open.dataset.width + ",height=" + open.dataset.height);
    });
  }

  // The borderless view itself. A click or tap switches full screen on and off.
  var picture = document.getElementById("frame-picture");
  if (picture) {
    var hint = document.getElementById("hint"), root = document.documentElement;
    if (!root.requestFullscreen) { hint.textContent = "Tap to hide this"; }
    document.addEventListener("click", function () {
      hint.hidden = true;
      if (document.fullscreenElement) { document.exitFullscreen(); }
      else if (root.requestFullscreen) { root.requestFullscreen().catch(function () {}); }
    });
    setTimeout(function () { hint.hidden = true; }, 6000);
    every(2, function () {
      fetch("/state", {credentials: "same-origin"}).then(function (r) { return r.json(); }).then(function (s) {
        picture.style.visibility = s.dark ? "hidden" : "visible";
        if (s.picture !== picture.dataset.picture) {
          picture.dataset.picture = s.picture;
          picture.src = "/current.png?" + s.picture;
        }
      }).catch(function () {});
    });
  }
})();
