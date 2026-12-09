import { readFileSync } from "node:fs";
import { load as loadYamlText } from "js-yaml";

import profileJson from "../data/profile.json";
import publicationsJson from "../data/publications.json";
import projectsJson from "../data/projects.json";
import supervisionsJson from "../data/supervisions.json";
import serviceJson from "../data/service.json";
import teachingJson from "../data/teaching.json";
import metaJson from "../data/meta.json";

export type PublicationType = "journal" | "conference" | "chapter" | "book";

export interface Publication {
  id: string;
  type: PublicationType;
  typeRank: number;
  title: string;
  authors: string[];
  year: number;
  venue: string;
  volume?: string;
  number?: string;
  pages?: string;
  doi?: string;
  isbn?: string;
  publisher?: string;
  city?: string;
  bibkey: string;
  bibtex: string;
}

export interface Project {
  id: string;
  title: string;
  start: number | null;
  end: number | null;
  status: "ongoing" | "completed";
  nature: string;
  description: string;
  team: { name: string; coordinator: boolean }[];
  teamSize: number;
  funders: string[];
  role: string;
  titleEn: string;
  summaryEn: string;
  theme: string;
  featured: boolean;
}

export interface Supervision {
  year: number | null;
  title: string;
  student: string;
  institution: string;
  course: string;
  level: string;
}

export interface Theme {
  id: string;
  title: string;
  summary: string;
  tags: string[];
}

export interface AgendaItem {
  date: string;
  type: string;
  title: string;
  detail: string;
  status: string;
  order: number;
}

export interface SiteConfig {
  bio: string[];
  researchStatement: string;
  themes: Theme[];
  selectedPublications: { doi: string }[];
  contact: {
    office: string;
    address: string[];
    email: string;
    note: string;
  };
  teachingNote: string;
}

const contentDir = `${process.cwd()}/content/`;

function loadYaml<T>(name: string): T {
  return loadYamlText(readFileSync(`${contentDir}${name}`, "utf8")) as T;
}

export const profile = profileJson as unknown as {
  name: string;
  displayName: string;
  givenName: string;
  familyName: string;
  shortName: string;
  citationName: string;
  title: string;
  department: string;
  institution: string;
  institutionShort: string;
  location: string;
  email: string;
  lattesId: string;
  lattesUrl: string;
  lattesUpdated: string;
  orcid: string;
  orcidUrl: string;
  scholarUrl: string;
  github: string;
  githubUrl: string;
  sigaaUrl: string;
  photo: string;
  photoSmall: string;
  photoWebp: string;
  areas: string[];
  languages: { name: string; native: boolean; reading: string; writing: string; speaking: string }[];
  formation: {
    degree: string;
    course: string;
    courseEn: string;
    institution: string;
    year: string;
    thesis: string;
    thesisOriginal: string;
    advisor: string;
  }[];
  positions: {
    role: string;
    institution: string;
    start: string;
    end: string;
    current: boolean;
    period: string;
  }[];
  roles: { role: string; roleOriginal: string; unit: string; start: string; end: string; period: string }[];
  awards: { title: string; titleOriginal: string; entity: string; year: string }[];
  badge: string;
  tagline: string;
};

export const meta = metaJson as unknown as {
  source: string;
  lattesId: string;
  updated: string;
  generated: string;
  counts: Record<string, number>;
};

export const site = loadYaml<SiteConfig>("site.yml");
export const agenda = loadYaml<AgendaItem[]>("agenda.yml").sort((a, b) => a.order - b.order);

interface ProjectCuration {
  title?: string;
  summary?: string;
  theme?: string;
  featured?: boolean;
}

const curatedProjects = loadYaml<Record<string, ProjectCuration>>("projects.yml");

export const publications = publicationsJson as unknown as Publication[];

export const projects: Project[] = (projectsJson as unknown as Omit<Project, "titleEn" | "summaryEn" | "theme" | "featured">[]).map(
  (project) => {
    const extra = curatedProjects[project.id] ?? {};
    return {
      ...project,
      titleEn: extra.title ?? project.title,
      summaryEn: extra.summary ?? project.description,
      theme: extra.theme ?? "wireless",
      featured: extra.featured ?? false,
    };
  },
);

export const supervisions = supervisionsJson as unknown as {
  concluded: Supervision[];
  ongoing: Supervision[];
};

export const service = serviceJson as unknown as {
  programCommittees: { year: number; name: string; raw: string }[];
  consultancies: { year: number; title: string; institution: string }[];
  organizingCommittees: { year: number; title: string; kind: string; city: string; institution: string }[];
  reviewers: string[];
  universityService: { description: string; descriptionOriginal: string; start: string; end: string; current: boolean; period: string }[];
  examinationBoards: {
    year: number;
    level: string;
    title: string;
    candidate: string;
    institution: string;
    course: string;
  }[];
  examinationCounts: Record<string, number>;
};

export const teaching = teachingJson as unknown as {
  source: string;
  updated: string;
  nextTerm: string;
  undergraduate: {
    code: string;
    nameOriginal: string;
    name: string;
    hours: number | null;
    terms: string[];
    category: "core" | "topics" | "projects" | "other";
    lastTerm: string;
  }[];
  graduate: {
    code: string;
    nameOriginal: string;
    name: string;
    hours: number | null;
    terms: string[];
    category: string;
  }[];
  extension: {
    code: string;
    title: string;
    titleOriginal: string;
    year: number;
    role: string;
  }[];
};

export const counts = meta.counts;

export const typeLabels: Record<PublicationType, string> = {
  journal: "Journal article",
  conference: "Conference paper",
  chapter: "Book chapter",
  book: "Book",
};

export const typeShortLabels: Record<PublicationType, string> = {
  journal: "Journal",
  conference: "Conference",
  chapter: "Chapter",
  book: "Book",
};

export const publicationYears = [...new Set(publications.map((p) => p.year))].sort((a, b) => b - a);

export const publicationsByYear = publicationYears.map((year) => ({
  year,
  items: publications.filter((p) => p.year === year),
}));

export const selectedPublications = site.selectedPublications
  .map(({ doi }) => publications.find((p) => p.doi?.toLowerCase() === doi.toLowerCase()))
  .filter((p): p is Publication => Boolean(p));

export const themesWithCounts = site.themes.map((theme) => ({
  ...theme,
  projectCount: projects.filter((p) => p.theme === theme.id).length,
}));

export const ongoingProjects = projects.filter((p) => p.status === "ongoing");
export const completedProjects = projects.filter((p) => p.status === "completed");
export const featuredProjects = projects.filter((p) => p.featured);

export const currentCourses = teaching.undergraduate.filter((course) =>
  course.terms.includes(teaching.nextTerm),
);

export const latestNewsLimit = 4;

export function formatYearRange(project: Pick<Project, "start" | "end" | "status">): string {
  if (!project.start) return "";
  if (project.status === "ongoing" || !project.end) return `${project.start}–present`;
  if (project.start === project.end) return `${project.start}`;
  return `${project.start}–${project.end}`;
}

export function formatDate(value: string): string {
  const date = new Date(`${value}T12:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function formatPages(pages?: string): string {
  return pages ? pages.replace(/-/g, "–") : "";
}

export function themeName(id: string): string {
  return site.themes.find((theme) => theme.id === id)?.title ?? "Research";
}

export function doiUrl(doi?: string): string | null {
  return doi ? `https://doi.org/${doi}` : null;
}

const lowercaseParticles = new Set(["de", "da", "do", "das", "dos", "e", "del", "van", "von"]);

function titleCaseName(value: string): string {
  return value
    .toLowerCase()
    .replace(/\p{L}[\p{L}'’.-]*/gu, (word, offset) => {
      if (offset > 0 && lowercaseParticles.has(word)) return word;
      return word.charAt(0).toUpperCase() + word.slice(1);
    });
}

export function displayJournal(name: string): string {
  return (name ?? "")
    .toLowerCase()
    .replace(/\b\p{L}/gu, (letter) => letter.toUpperCase());
}

export function displayAuthor(name: string): string {
  const raw = (name ?? "").trim();
  if (!raw) return "";
  if (raw.includes(",")) {
    const [surname, ...rest] = raw.split(",");
    const given = rest.join(",").trim();
    return given ? `${titleCaseName(given)} ${titleCaseName(surname)}` : titleCaseName(raw);
  }
  return titleCaseName(raw);
}

export function authorLine(authors: string[]): string {
  if (authors.length === 0) return "";
  if (authors.length <= 3) return authors.map(displayAuthor).join(", ");
  return `${authors.slice(0, 3).map(displayAuthor).join(", ")}, et al.`;
}

export function isSelf(name: string): boolean {
  return /caetano/i.test(name);
}

export const navigation = [
  { href: "/about/", label: "About" },
  { href: "/research/", label: "Research" },
  { href: "/publications/", label: "Publications" },
  { href: "/teaching/", label: "Teaching" },
  { href: "/service/", label: "Service" },
  { href: "/cv/", label: "CV" },
  { href: "/news/", label: "News" },
  { href: "/agenda/", label: "Agenda" },
  { href: "/contact/", label: "Contact" },
];
