// Has to be in the head tag, otherwise a flicker effect will occur.

let systemDark = window.matchMedia("(prefers-color-scheme: dark)");


// The visitor's own choice, or null to follow the system setting. Earlier
// versions stored the string "null", so only real theme names count.
let chosenTheme = () => {
  const theme = localStorage.getItem("theme");
  return theme == "dark" || theme == "light" ? theme : null;
}


let toggleTheme = () => {
  const theme = document.documentElement.getAttribute("data-theme") == "dark" ? "light" : "dark";
  localStorage.setItem("theme", theme);
  setTheme(theme);
}


let setTheme = (theme) =>  {
  transTheme();
  document.documentElement.setAttribute("data-theme", theme);

  // Updates the background of medium-zoom overlay.
  if (typeof medium_zoom !== 'undefined') {
    medium_zoom.update({
      background: getComputedStyle(document.documentElement)
          .getPropertyValue('--global-bg-color') + 'ee',  // + 'ee' for trasparency.
    })
  }
};


let transTheme = () => {
  document.documentElement.classList.add("transition");
  window.setTimeout(() => {
    document.documentElement.classList.remove("transition");
  }, 500)
}


let initTheme = () => {
  setTheme(chosenTheme() || (systemDark.matches ? "dark" : "light"));
}


systemDark.addEventListener("change", initTheme);
initTheme();
