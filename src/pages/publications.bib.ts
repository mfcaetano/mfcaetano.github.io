import type { APIRoute } from "astro";
import { publications } from "../lib/site";

export const GET: APIRoute = () => {
  const body = publications.map((publication) => publication.bibtex).join("\n\n") + "\n";
  return new Response(body, {
    headers: {
      "Content-Type": "application/x-bibtex; charset=utf-8",
    },
  });
};
