const thread = document.querySelector("#thread");
const composer = document.querySelector("#composer");
const messageInput = document.querySelector("#message");
const sendButton = document.querySelector("#send");
const environment = document.querySelector("#environment");
const developer = document.querySelector("#developer");

const messages = [];

function addMessage(role, text) {
  const article = document.createElement("article");
  article.className = `message ${role}`;

  const speaker = document.createElement("p");
  speaker.className = "speaker";
  speaker.textContent = role === "user" ? "あなた" : "アシスタント";

  const body = document.createElement("p");
  body.className = "text";
  body.textContent = text;

  article.append(speaker, body);
  thread.append(article);
  thread.scrollTop = thread.scrollHeight;
}

async function loadMeta() {
  try {
    const response = await fetch("/api/meta");
    if (!response.ok) {
      return;
    }
    const meta = await response.json();
    environment.textContent = meta.environment || "learn";
    developer.textContent = meta.developer || "yuj-tanaka";
  } catch (_error) {
    environment.textContent = "learn";
    developer.textContent = "yuj-tanaka";
  }
}

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = messageInput.value.trim();
  if (!text || sendButton.disabled) {
    return;
  }

  messages.push({ role: "user", content: text });
  addMessage("user", text);
  messageInput.value = "";
  sendButton.disabled = true;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages }),
    });
    const payload = await response.json();
    const reply = payload.content || "返答を表示できませんでした。";
    messages.push({ role: "assistant", content: reply });
    addMessage("assistant", reply);
  } catch (_error) {
    const reply = "通信に失敗しました。もう一度送信してください。";
    messages.push({ role: "assistant", content: reply });
    addMessage("assistant", reply);
  } finally {
    sendButton.disabled = false;
    messageInput.focus();
  }
});

messageInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    composer.requestSubmit();
  }
});

loadMeta();
