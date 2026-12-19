// Share one parsed copy of the active save between HUD widgets.
window.saveHud = (function () {
  var dot = document.getElementById("vd"), idle;
  var raw, current = null, listeners = [];
  var failed = new Set();

  function indicate(key, ok) {
    if (ok) failed.delete(key);
    else failed.add(key);
    clearTimeout(idle);
    dot.className = failed.size ? "failed" : "saved";
    dot.setAttribute("aria-label", failed.size ? "Save failed" : "Saved");
    if (!failed.size) idle = setTimeout(function () {
      dot.className = "";
      dot.setAttribute("aria-label", "Save idle");
    }, 900);
  }

  function update(value) {
    if (raw === value) return;
    raw = value;
    try {current = JSON.parse(value);} catch (e) {current = null;}
    listeners.forEach(function (fn) {fn(current);});
  }

  function read() {
    try {update(localStorage.getItem("savesData"));}
    catch (e) {indicate("savesData", false);}
  }

  window.addEventListener("shark:saved", function (e) {
    indicate(e.detail.key, true);
    if (e.detail.key === "savesData") update(e.detail.value);
  });
  window.addEventListener("shark:save-error", function (e) {indicate(e.detail, false);});
  window.addEventListener("storage", function (e) {
    if (e.key === "savesData" || e.key === null) read();
  });
  read();
  // Property assignments and removeItem bypass the setItem hook in this tab.
  setInterval(read, 1000);

  return {
    current: function () {return current;},
    subscribe: function (fn) {listeners.push(fn); fn(current);}
  };
})();
