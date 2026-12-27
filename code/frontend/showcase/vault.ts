const enc = new TextEncoder();
const b64 = (bytes: Uint8Array) => {
  let text = "";
  for (let offset = 0; offset < bytes.length; offset += 8192)
    text += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
  return btoa(text);
};
const bytes = (str: string) =>
  new Uint8Array([...atob(str)].map((c) => c.charCodeAt(0)));
async function key(password: string, salt: Uint8Array<ArrayBuffer>) {
  if (password.length < 12) throw Error("Use at least 12 characters.");
  const root = await crypto.subtle.importKey(
    "raw",
    enc.encode(password),
    "PBKDF2",
    false,
    ["deriveKey"],
  );
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt, hash: "SHA-256", iterations: 600000 },
    root,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
}
export async function seal(payload: object, password: string) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    await key(password, salt),
    enc.encode(JSON.stringify(payload)),
  );
  return {
    format: "PortClear-AES256GCM-PBKDF2-SHA256-600000-v1",
    iv: b64(iv),
    salt: b64(salt),
    data: b64(new Uint8Array(data)),
  };
}
export async function openFile(input: any, password: string) {
  if (!input.format) return input;
  if (input.format !== "PortClear-AES256GCM-PBKDF2-SHA256-600000-v1")
    throw Error("File format");
  const plain = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: bytes(input.iv) },
    await key(password, bytes(input.salt)),
    bytes(input.data),
  );
  return JSON.parse(new TextDecoder().decode(plain));
}
