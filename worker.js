// Cloudflare Email Worker: пересылает входящие письма *@squled.ru в Squled Mail.
const INBOUND_URL = "https://squled.ru/api/inbound";
const INBOUND_SECRET = "ВСТАВЬ_INBOUND_SECRET";

export default {
  async email(message, env, ctx) {
    const raw = await new Response(message.raw).arrayBuffer();
    const r = await fetch(INBOUND_URL, {
      method: "POST",
      headers: { "X-Inbound-Secret": INBOUND_SECRET, "X-Rcpt-To": message.to, "Content-Type": "message/rfc822" },
      body: raw,
    });
    if (r.status === 404) {
      message.setReject("No such mailbox");
    } else if (!r.ok) {
      throw new Error("Squled Mail upstream " + r.status);
    }
  },
};
