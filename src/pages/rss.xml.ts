import rss from "@astrojs/rss";
import { getCollection } from "astro:content";
import { profile } from "../lib/site";

export async function GET(context: { site: URL }) {
  const news = (await getCollection("news")).sort(
    (a, b) => a.data.order - b.data.order || b.data.date.getTime() - a.data.date.getTime(),
  );

  return rss({
    title: `${profile.shortName} — News`,
    description: `News from ${profile.name}, ${profile.title} at the ${profile.institution}.`,
    site: context.site,
    items: news.map((entry) => ({
      title: entry.data.title,
      pubDate: entry.data.date,
      description: entry.data.summary,
      link: `/news/${entry.id.replace(/\.md$/, "")}/`,
    })),
    customData: "<language>en-us</language>",
  });
}
