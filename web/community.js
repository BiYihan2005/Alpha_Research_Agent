// The community lives in the repository's public issues, so there is no account system here.
// Posts were written by strangers: they are shown as plain text and never as HTML.
import { el } from "./dom.js";

const REPO = "https://github.com/BiYihan2005/AlphaLens";
const API = "https://api.github.com/repos/BiYihan2005/AlphaLens/issues?state=open&sort=updated&per_page=50";
export const POSTS = {
  idea: ["分享检验", "发布检验报告，包括未通过的结果。"],
  question: ["提问", "咨询概念、报错或配置问题。"],
  resource: ["推荐资料", "推荐书籍、播客或文章。"],
};
const PREFIX = /^\[(分享检验|提问|推荐资料)\]\s*/;

// Kept apart from the drawing so it can be tested without a browser.
export function readPosts(items) {
  return (Array.isArray(items) ? items : []).filter((i) => i && !i.pull_request && typeof i.title === "string" && PREFIX.test(i.title)
    && typeof i.html_url === "string" && i.html_url.startsWith(REPO + "/issues/"))
    .map((i) => ({ kind: i.title.match(PREFIX)[1], title: i.title.replace(PREFIX, "").slice(0, 120) || "（没有标题）", url: i.html_url,
      author: String(i.user?.login ?? "匿名").slice(0, 40), replies: Number(i.comments) || 0, date: String(i.updated_at ?? "").slice(0, 10) }));
}

const outside = (href, text, style = "") => el("a", { href, class: style, target: "_blank", rel: "noopener noreferrer" }, text);

export function talkPage(offline) {
  const list = el("div", { class: "posts", "aria-live": "polite" });
  async function load() {
    list.replaceChildren(el("p", { class: "note" }, "正在加载帖子…"));
    let posts;
    try {
      const reply = await fetch(API, { headers: { Accept: "application/vnd.github+json" } });
      if (!reply.ok) throw new Error(String(reply.status));
      posts = readPosts(await reply.json());
    } catch {
      return list.replaceChildren(el("p", { class: "note" }, "无法加载帖子，请检查网络是否可以访问 GitHub。"), outside(REPO + "/issues", "前往 GitHub 查看", "act outline"));
    }
    if (!posts.length) return list.replaceChildren(el("div", { class: "empty" }, el("p", {}, "暂无帖子。")));
    list.replaceChildren(...posts.map((p) => el("article", { class: "post" }, el("span", { class: "post-kind" }, p.kind),
      el("div", {}, outside(p.url, p.title), el("small", {}, `${p.author} · ${p.date} · ${p.replies} 条回复`)))));
  }
  if (offline) list.replaceChildren(el("p", { class: "note" }, "当前为离线模式，不加载在线帖子。"), outside(REPO + "/issues", "前往 GitHub 查看", "act outline"));
  else load();
  return el("div", { class: "talk" },
    el("div", { class: "talk-new" }, Object.entries(POSTS).map(([id, [name, about]]) => outside(`${REPO}/issues/new?template=${id}.yml`, [el("strong", {}, name), el("span", {}, about)], "talk-card"))),
    el("p", { class: "note" }, "发帖和回复需使用 GitHub 账号，内容公开可见，请勿包含 Key、账户或持仓信息。讨论限于检验方法与学习交流，禁止荐股和收益宣传。"),
    el("h2", { class: "part-title" }, "最新讨论"), list);
}
