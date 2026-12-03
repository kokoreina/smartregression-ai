export function notifyRefresh() {
  window.dispatchEvent(new Event('sr:notifications-refresh'))
}
