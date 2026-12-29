/* This is an explanatory diagram. It sends no data and never polls a node. */
(function () {
  "use strict";
  const lab = document.querySelector(".wire-lab");
  if (!lab) return;
  function choices(selector, action) {
    const buttons = document.querySelectorAll(selector);
    for (const button of buttons) {
      button.addEventListener("click", () => {
        for (const item of buttons) item.setAttribute("aria-pressed", String(item === button));
        action(button);
      });
    }
  }
  choices("[data-build-choice]", button => { lab.dataset.build = button.dataset.buildChoice; });
  choices("[data-step]", button => {
    for (const result of document.querySelectorAll("[data-result]")) {
      result.hidden = button.dataset.step !== result.dataset.result;
    }
  });
}());
