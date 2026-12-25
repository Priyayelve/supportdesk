import { chromium } from "playwright-core";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 950 } });
  p.setDefaultTimeout(5000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  async function layout(page) {
    for (const width of [1440, 1024, 768, 390, 320]) {
      await p.setViewportSize({ width, height: 844 });
      await p.evaluate(
        () =>
          new Promise((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(resolve)),
          ),
      );
      const issues = await p.evaluate(() => {
        const issues = [];
        if (document.documentElement.scrollWidth > innerWidth)
          issues.push(
            "document overflow " +
              document.documentElement.scrollWidth +
              " " +
              Array.from(document.querySelectorAll("*"))
                .filter(
                  (el) => el.getBoundingClientRect().right > innerWidth + 1,
                )
                .slice(0, 5)
                .map((el) => el.tagName + "." + el.className),
          );
        for (const el of document.querySelectorAll("button:not(.update)")) {
          if (!el.offsetWidth) continue;
          if (el.scrollWidth > el.clientWidth + 1)
            issues.push(el.textContent + " clipped");
          if (el.textContent.trim() === "Post") {
            const range = document.createRange();
            range.selectNodeContents(el);
            if (
              range.getClientRects().length !== 1 ||
              el.getBoundingClientRect().right > innerWidth
            )
              issues.push("Post wrapped or offscreen");
          }
        }
        return issues;
      });
      if (issues.length)
        throw Error(page + " " + width + ": " + issues.join(","));
    }
    await p.setViewportSize({ width: 1440, height: 950 });
  }
  await p.goto(process.env.BASE_URL || "http://127.0.0.1:5050");
  const click = (name) =>
    p.getByRole("button", { name, exact: true }).first().click();
  await p.getByText("Recent tickets").waitFor();
  await p.screenshot({ path: "instance/preview.png" });
  await layout("Dashboard");
  await click("SLA compliance");
  await p.getByText("SLA policy", { exact: true }).waitFor();
  await click("Close");
  await p.locator("tbody tr").first().click();
  await p.getByText("Local rules", { exact: true }).waitFor();
  await p.locator(".assist summary").first().click();
  await click("Close");
  await click("Recent activity");
  await p.locator(".update").first().waitFor();
  await click("Mark as read");
  await p.getByText("0 unread").waitFor();
  await click("Close");
  await click("Reports");
  await p.getByText("Technician workload").waitFor();
  await layout("Reports");
  const download = p.waitForEvent("download");
  await click("Export CSV");
  await download;
  await click("Knowledge Base");
  await layout("Knowledge Base");
  await p.getByPlaceholder("Search articles and categories").fill("VPN");
  await p.locator("summary").first().click();
  await click("Dashboard");
  await click("Users");
  await layout("Users");
  await click("Start sandbox");
  await click("Create sandbox");
  await p.getByLabel("Switch role").waitFor();
  await p.locator("tbody tr").first().click();
  await click("Edit ticket");
  await layout("Edit ticket");
  await click("Use suggestions in form");
  await click("Save changes");
  await p.getByRole("dialog").waitFor({ state: "hidden" });
  await p.getByLabel("Switch role").selectOption("Employee");
  await p
    .getByText("Employee", { exact: true })
    .last()
    .waitFor({ state: "attached" });
  await p.waitForFunction(
    () =>
      document.querySelector('[aria-label="Switch role"]')?.value ===
        "Employee" &&
      !document.querySelector("aside").innerText.includes("Reports"),
  );
  await click("New ticket");
  await p.fill("[name=title]", "Fictional browser test");
  await p.fill("[name=description]", "VPN outage affecting all users");
  await p
    .getByText("VPN", { exact: true })
    .first()
    .waitFor({ state: "attached" });
  await p.locator(".assist").getByText("VPN", { exact: true }).waitFor();
  if ((await p.inputValue("[name=priority]")) !== "Medium")
    throw Error("Unapproved change");
  await click("Use suggestions in form");
  if (
    (await p.inputValue("[name=priority]")) !== "Critical" ||
    (await p.inputValue("[name=category]")) !== "VPN"
  )
    throw Error("Suggestion not applied");
  await layout("New ticket");
  await click("Create ticket");
  await p.getByText("Fictional browser test").click();
  await p.getByText("Activity history").waitFor();
  await layout("Detail");
  await p.setViewportSize({ width: 320, height: 700 });
  await p.fill("[name=body]", "A fictional comment");
  await click("Post");
  await p
    .locator(".entry")
    .filter({ hasText: "A fictional comment" })
    .waitFor();
  await click("Close");
  await layout("Tickets");
  await p.setViewportSize({ width: 390, height: 844 });
  await p.screenshot({ path: "instance/mobile.png" });
  if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth))
    throw Error("Overflow");
  if (errors.length) throw Error(errors.join(", "));
  console.log("Smoke passed");
} finally {
  await browser.close();
}
