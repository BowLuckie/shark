// Unity 2022.3, December 1 build. See tools/README.md for the field index.
(function () {
  const normalSpeed = 6;
  let multiplier = 1;
  let timer;

  function syncSpeed() {
    const module = window.myGameInstance?.Module;
    if (!module?.HEAPU32 || !module.HEAPF32 || !module.HEAPU8) return;
    // Re-read the views and references after memory growth or a scene change.
    const {HEAPU32: words, HEAPF32: floats, HEAPU8: bytes} = module;
    function ptr(base, offset = 0) {
      return base && words[(base + offset) / 4];
    }
    function isType(object, name) {
      const address = ptr(ptr(object), 8); // Il2CppClass.name
      if (!address || bytes[address + name.length] !== 0) return false;
      for (let i = 0; i < name.length; i++) {
        if (bytes[address + i] !== name.charCodeAt(i)) return false;
      }
      return true;
    }

    // SceneController.Awake (46417): class -> static fields -> instance.
    const scene = ptr(ptr(ptr(3565852), 92));
    const player = ptr(scene, 36);
    const settings = ptr(player, 64);
    if (!settings || !isType(scene, "SceneController") || !isType(player, "PlayerController") ||
        !isType(settings, "PlayerSettings")) return;

    // PlayerController.Update (46520) reads PlayerSettings.moveSpeed at +16.
    const speed = (settings + 16) / 4;
    const target = normalSpeed * multiplier;
    if (floats[speed] !== target) floats[speed] = target;
  }

  ModMenu.add({
    id: "playerSpeed", tab: "cheats", section: "movement", label: "Player speed",
    type: "range", min: 0.5, max: 3, step: 0.25, unit: "×", def: 1,
    apply(value) {
      const previous = multiplier;
      multiplier = Number.isFinite(value) && value >= this.min && value <= this.max ? value : 1;
      clearInterval(timer);
      if (previous !== 1 || multiplier !== 1) syncSpeed();
      if (multiplier !== 1) timer = setInterval(syncSpeed, 500);
    }
  });
  ModMenu.add({
    id: "resetSpeed", tab: "cheats", section: "movement", label: "Reset speed",
    type: "button", action: "reset", apply() {ModMenu.set("playerSpeed", 1);}
  });
})();
