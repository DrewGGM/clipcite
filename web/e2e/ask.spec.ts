import { expect, test, type Locator, type Page } from "@playwright/test";

import { es } from "../src/i18n/es";

interface AskBody {
  citations: { moment_id: number; slide_text: string | null }[];
}

async function ask(page: Page, question: string): Promise<AskBody> {
  await page.goto("/");
  await page.getByLabel(es.ask.label).fill(question);
  const response = page.waitForResponse("**/v1/ask");
  await page.getByLabel(es.ask.label).press("Enter");
  return (await (await response).json()) as AskBody;
}

function cards(page: Page): Locator {
  return page.getByRole("region", { name: es.results.heading }).getByRole("listitem");
}

function naturalWidth(img: Locator): Promise<number> {
  return img.evaluate((el: HTMLImageElement) => el.naturalWidth);
}

test("shows one card per citation", async ({ page }) => {
  const body = await ask(page, "clave primaria");

  expect(body.citations.length).toBeGreaterThan(1);
  await expect(cards(page)).toHaveCount(body.citations.length);
});

test("shows the moment text, its start as mm:ss and the thumbnail", async ({ page }) => {
  await ask(page, "¿Qué es la matrícula?");

  const card = cards(page);
  await expect(card).toHaveCount(1);
  await expect(card.getByRole("link")).toHaveText(es.citation.link("00:58", "clase-01"));
  await expect(card).toContainText("así la matrícula apunta al estudiante");
  await expect.poll(() => naturalWidth(card.getByRole("img"))).toBeGreaterThan(0);
});

test("moves the player to the start of the cited moment", async ({ page }) => {
  await ask(page, "¿Qué es la matrícula?");
  const before = page.url();

  await expect(page.getByText(es.player.idle)).toBeVisible();
  await cards(page).getByRole("link").click();

  await expect(page.getByText(es.player.at("clase-01", "58"))).toBeVisible();
  expect(page.url()).toBe(before);
});

test("reaches and follows the citation with the keyboard", async ({ page }) => {
  await ask(page, "¿Qué es la matrícula?");
  const link = cards(page).getByRole("link");
  await expect(link).toBeVisible();

  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(link).toBeFocused();
  await page.keyboard.press("Enter");

  await expect(page.getByText(es.player.at("clase-01", "58"))).toBeVisible();
});

test("gives the thumbnail the text of the slide as alt text", async ({ page }) => {
  const body = await ask(page, "¿Qué es la matrícula?");

  const slideText = body.citations[0]?.slide_text;
  expect(slideText).toMatch(/^Claves foráneas\n/);
  await expect(cards(page).getByRole("img")).toHaveAttribute("alt", slideText ?? "");
});

test("says so when no moment matches", async ({ page }) => {
  await ask(page, "fotosíntesis");

  await expect(page.getByRole("status")).toHaveText(es.results.empty);
  await expect(cards(page)).toHaveCount(0);
});

test("labels the page from web/src/i18n/es.ts", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toHaveText(es.title);
  await expect(page.getByRole("button")).toHaveText(es.ask.submit);
  await expect(page.getByRole("heading", { name: es.player.heading })).toBeVisible();
  await expect(page.getByRole("heading", { name: es.results.heading })).toBeVisible();
});

test("reports a failed request", async ({ page }) => {
  await page.route("**/v1/ask", (route) =>
    route.fulfill({
      status: 503,
      json: { error: { code: "UPSTREAM_UNAVAILABLE", message: "The database is unavailable" } },
    }),
  );

  await ask(page, "tablas");

  await expect(page.getByRole("status")).toHaveText(es.results.failed);
});

test("renders corpus text literally, never as HTML", async ({ page }) => {
  const markup = "Una <b>clave</b> foránea <img src=x onerror=alert(1)>";
  await page.route("**/v1/ask", (route) =>
    route.fulfill({
      json: {
        citations: [
          {
            moment_id: 1,
            video_slug: "clase-01",
            source_url: null,
            t_start_s: 58,
            t_end_s: 80,
            slide_idx: 2,
            keyframe_key: "mini/clase-01/keyframes/02.png",
            slide_text: markup,
            deep_link: null,
          },
        ],
        moments: [{ moment_id: 1, text: markup, score: 1 }],
      },
    }),
  );

  await ask(page, "clave");

  const card = cards(page);
  await expect(card.getByText(markup)).toBeVisible();
  await expect(card.getByRole("img")).toHaveAttribute("alt", markup);
  await expect(card.locator("b")).toHaveCount(0);
  await expect(card.getByRole("img")).toHaveCount(1);
});
