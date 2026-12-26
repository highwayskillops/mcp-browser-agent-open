const output = document.getElementById("count");
const button = document.getElementById("increment");

async function refresh() {
  const { count = 0 } = await chrome.storage.local.get("count");
  output.textContent = String(count);
}

function fail() {
  output.textContent = "Storage error";
  button.disabled = true;
}

button.addEventListener("click", async () => {
  button.disabled = true;
  try {
    const { count = 0 } = await chrome.storage.local.get("count");
    await chrome.storage.local.set({ count: count + 1 });
    await refresh();
    button.disabled = false;
  } catch {
    fail();
  }
});

refresh().then(() => { button.disabled = false; }).catch(fail);
