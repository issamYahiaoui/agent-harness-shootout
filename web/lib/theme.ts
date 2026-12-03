/**
 * Dark is the default for everyone; a visitor can switch to light and the choice is kept.
 * The switch itself is the design system's (`window.ink.theme`), which stores the choice
 * under this key.
 */
export const THEME_STORAGE_KEY = "theme";

/** Runs in <head> before first paint, so a light-theme visitor never sees a dark flash. */
export const THEME_INIT_SCRIPT = `try{if(localStorage.getItem("${THEME_STORAGE_KEY}")==="light")document.documentElement.dataset.theme="light"}catch(e){}`;
