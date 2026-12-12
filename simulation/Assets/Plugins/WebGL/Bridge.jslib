// Unity → page web : chaque événement de la scène devient un événement navigateur « castinglab-unity »,
// écouté par le module Simulation de la plateforme (React).
mergeInto(LibraryManager.library, {
  CastingLabEmit: function (eventNamePtr, payloadPtr) {
    var detail = { event: UTF8ToString(eventNamePtr), payload: UTF8ToString(payloadPtr) };
    window.dispatchEvent(new CustomEvent("castinglab-unity", { detail: detail }));
  },
});
