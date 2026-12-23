const express = require("express");
const helmet = require("helmet");
const http = require("http");
const { Server } = require("socket.io");
const crypto = require("crypto");
const path = require("path");
const { getNexcloudStatus } = require("./nexcloud/bridge");
const { createServer: createNexcloudServer } = require("./nexcloud/control-plane/server");

const app = express();
const server = http.createServer(app);
const io = new Server(server, {
  maxHttpBufferSize: 105 * 1024 * 1024,
  cors: { origin: true }
});

app.use(helmet({ contentSecurityPolicy: false }));
app.get(["/download", "/download/"], (_req, res) => {
  res.sendFile(path.join(__dirname, "public", "download", "index.html"));
});
app.use(express.static(path.join(__dirname, "public")));
const nexcloudServer = createNexcloudServer();
app.use("/nexcloud", (req, res) => {
  if (req.originalUrl.split("?")[0] === "/nexcloud") return res.redirect(308, "/nexcloud/");
  nexcloudServer.emit("request", req, res);
});
app.use("/vendor/qrcode", express.static(path.join(__dirname, "node_modules", "qrcode", "build")));
app.get("/health", (_req, res) => res.json({ ok: true, service: "NEXCHAT" }));
app.get("/api/nexcloud/status", async (_req, res) => {
  const status = await getNexcloudStatus();
  res.set("Cache-Control", "no-store").json(status);
});
app.get("/api/qr", async (req, res) => {
  const value = String(req.query.text || "");
  if (!value || value.length > 2048) return res.status(400).send("Invalid QR text");
  try {
    const png = await require("qrcode").toBuffer(value, {
      type: "png", width: 320, margin: 2,
      color: { dark: "#17181c", light: "#ffffff" }
    });
    res.type("png").set("Cache-Control", "no-store").send(png);
  } catch (error) {
    res.status(500).send("QR generation failed");
  }
});

// Rooms and messages live only in memory. Restarting the server clears them.
const rooms = new Map();
const MAX_USERS = 20;
const MAX_MESSAGE_LENGTH = 500;
const CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";

function makeCode() {
  let code;
  do {
    code = Array.from({ length: 7 }, () =>
      CODE_CHARS[crypto.randomInt(CODE_CHARS.length)]
    ).join("");
  } while (rooms.has(code));
  return code;
}
function cleanName(value) {
  return String(value || "").replace(/[<>]/g, "").trim().slice(0, 20) || "Guest";
}
function roomSnapshot(code) {
  const room = rooms.get(code);
  if (!room) return null;
  return {
    code,
    users: [...room.users.values()].map(u => ({ id: u.id, name: u.name })),
    count: room.users.size
  };
}
function emitRoomUpdate(code) {
  const snapshot = roomSnapshot(code);
  if (snapshot) io.to(code).emit("room:update", snapshot);
}
function leaveCurrentRoom(socket) {
  const code = socket.data.roomCode;
  if (!code) return;
  const room = rooms.get(code);
  socket.leave(code);
  socket.data.roomCode = null;
  if (room) {
    room.users.delete(socket.id);
    socket.to(code).emit("chat:system", { text: `${socket.data.name || "A user"} left the room.` });
    if (room.users.size === 0) rooms.delete(code);
    else emitRoomUpdate(code);
  }
}

io.on("connection", socket => {
  socket.data.lastMessageAt = 0;

  socket.on("room:create", ({ name } = {}, reply = () => {}) => {
    leaveCurrentRoom(socket);
    const code = makeCode();
    rooms.set(code, { users: new Map() });
    joinRoom(socket, code, name, reply);
  });

  socket.on("room:join", ({ code, name } = {}, reply = () => {}) => {
    const normalized = String(code || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 7);
    if (!rooms.has(normalized)) return reply({ ok: false, error: "방을 찾을 수 없어요. 초대 코드를 확인해 주세요." });
    leaveCurrentRoom(socket);
    joinRoom(socket, normalized, name, reply);
  });

  function joinRoom(socket, code, name, reply) {
    const room = rooms.get(code);
    if (!room) return reply({ ok: false, error: "방이 더 이상 존재하지 않아요." });
    if (room.users.size >= MAX_USERS) return reply({ ok: false, error: "이 방은 최대 인원(20명)에 도달했어요." });
    const safeName = cleanName(name);
    room.users.set(socket.id, { id: socket.id, name: safeName });
    socket.data.name = safeName;
    socket.data.roomCode = code;
    socket.join(code);
    socket.emit("chat:system", { text: `NEXCHAT에 오신 것을 환영해요, ${safeName}!` });
    socket.to(code).emit("chat:system", { text: `${safeName} joined the room.` });
    emitRoomUpdate(code);
    const baseUrl = getBaseUrl();
    reply({ ok: true, code, invite: baseUrl ? `${baseUrl}?room=${code}` : null });
  }

  socket.on("chat:send", ({ text } = {}, reply = () => {}) => {
    const code = socket.data.roomCode;
    if (!code || !rooms.has(code)) return reply({ ok: false, error: "먼저 채팅방에 입장해 주세요." });
    const now = Date.now();
    if (now - socket.data.lastMessageAt < 650) return reply({ ok: false, error: "메시지를 너무 빠르게 보내고 있어요." });
    const message = String(text || "").trim();
    if (!message) return;
    if (message.length > MAX_MESSAGE_LENGTH) return reply({ ok: false, error: "메시지는 500자까지 보낼 수 있어요." });
    socket.data.lastMessageAt = now;
    io.to(code).emit("chat:message", {
      id: crypto.randomUUID(),
      userId: socket.id,
      name: socket.data.name || "Guest",
      text: message,
      time: new Date().toISOString()
    });
    reply({ ok: true });
  });

  socket.on("file:send", ({ name, type, data } = {}, reply = () => {}) => {
    const code = socket.data.roomCode;
    if (!code || !rooms.has(code)) return reply({ ok: false, error: "먼저 채팅방에 입장해 주세요." });
    if (!(data instanceof Uint8Array)) return reply({ ok: false, error: "지원하지 않는 파일 형식이에요." });
    if (data.byteLength < 1 || data.byteLength > 100 * 1024 * 1024) {
      return reply({ ok: false, error: "파일은 100MB 이하만 보낼 수 있어요." });
    }
    const safeName = String(name || "attachment").replace(/[\\/\x00-\x1f]/g, "_").slice(0, 180);
    const safeType = String(type || "application/octet-stream").slice(0, 120);
    io.to(code).emit("chat:file", {
      id: crypto.randomUUID(),
      userId: socket.id,
      name: safeName,
      type: safeType,
      data,
      time: new Date().toISOString()
    });
    reply({ ok: true });
  });

  socket.on("disconnect", () => leaveCurrentRoom(socket));
});

function getBaseUrl() {
  return process.env.PUBLIC_URL || process.env.RENDER_EXTERNAL_URL || "";
}
const port = process.env.PORT || 3000;
server.listen(port, () => console.log(`NEXCHAT running on port ${port}`));
