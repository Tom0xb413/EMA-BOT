/**
 * 轻微入场与交互动效。
 * @author Tom
 * @since 2026-07-15
 */
(function () {
  document.documentElement.classList.add("js-ready");
  const chips = document.querySelectorAll(".chip span");
  chips.forEach((el) => {
    el.addEventListener("click", () => {
      el.animate(
        [{ transform: "scale(1)" }, { transform: "scale(0.96)" }, { transform: "scale(1)" }],
        { duration: 160, easing: "ease-out" }
      );
    });
  });
})();
