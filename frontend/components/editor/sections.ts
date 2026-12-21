import type { Profile } from "@/lib/types";

export type FieldKind =
  | "text"
  | "email"
  | "url"
  | "date"
  | "textarea"
  | "lines"
  | "tags"
  | "checkbox";

export type Field = {
  name: string;
  label: string;
  kind: FieldKind;
  required?: boolean;
  wide?: boolean;
  hint?: string;
};

type Item = Record<string, unknown>;

export type SectionConfig = {
  key: string;
  title: string;
  endpoint: string;
  single?: boolean;
  profileKey: keyof Profile;
  fields: Field[];
  itemTitle: (item: Item) => string;
  itemSubtitle?: (item: Item) => string;
  addLabel?: string;
};

const s = (v: unknown) => (typeof v === "string" ? v : "");
const year = (v: unknown) => s(v).slice(0, 4);
const span = (item: Item, from = "start_date", to = "end_date") => {
  const start = year(item[from]);
  const end = item.is_current ? "now" : year(item[to]);
  return [start, end].filter(Boolean).join(" to ");
};

export const SECTIONS: SectionConfig[] = [
  {
    key: "personal",
    title: "Personal info",
    endpoint: "/api/personal-info/",
    single: true,
    profileKey: "personal_info",
    itemTitle: (i) => s(i.full_name) || "Your name",
    itemSubtitle: (i) => [s(i.professional_title), s(i.location)].filter(Boolean).join(", "),
    fields: [
      { name: "full_name", label: "Full name", kind: "text", required: true },
      { name: "professional_title", label: "Title", kind: "text" },
      { name: "email", label: "Email", kind: "email", required: true },
      { name: "phone", label: "Phone", kind: "text" },
      { name: "location", label: "Location", kind: "text" },
      { name: "linkedin_url", label: "LinkedIn", kind: "url" },
      { name: "github_url", label: "GitHub", kind: "url" },
      { name: "website_url", label: "Website", kind: "url" },
    ],
  },
  {
    key: "summary",
    title: "Summary",
    endpoint: "/api/summary/",
    single: true,
    profileKey: "summary",
    itemTitle: (i) => s(i.summary_text).slice(0, 90) || "No summary yet",
    fields: [
      { name: "summary_text", label: "Summary", kind: "textarea", required: true, wide: true },
    ],
  },
  {
    key: "experience",
    title: "Experience",
    endpoint: "/api/experiences/",
    profileKey: "experiences",
    addLabel: "Add job",
    itemTitle: (i) => [s(i.job_title), s(i.company_name)].filter(Boolean).join(", "),
    itemSubtitle: (i) => span(i),
    fields: [
      { name: "job_title", label: "Job title", kind: "text", required: true },
      { name: "company_name", label: "Company", kind: "text", required: true },
      { name: "location", label: "Location", kind: "text" },
      { name: "employment_type", label: "Type", kind: "text" },
      { name: "start_date", label: "Start date", kind: "date", required: true },
      { name: "end_date", label: "End date", kind: "date" },
      { name: "is_current", label: "I work here now", kind: "checkbox", wide: true },
      { name: "description", label: "Description", kind: "textarea", wide: true },
      { name: "achievements", label: "Bullets", kind: "lines", wide: true, hint: "One bullet per line." },
      { name: "technologies_used", label: "Technologies", kind: "tags", wide: true, hint: "Separate with commas." },
    ],
  },
  {
    key: "education",
    title: "Education",
    endpoint: "/api/education/",
    profileKey: "education",
    addLabel: "Add school",
    itemTitle: (i) => [s(i.degree), s(i.institution_name)].filter(Boolean).join(", "),
    itemSubtitle: (i) => span(i),
    fields: [
      { name: "institution_name", label: "School", kind: "text", required: true },
      { name: "degree", label: "Degree", kind: "text", required: true },
      { name: "field_of_study", label: "Field of study", kind: "text" },
      { name: "grade", label: "Grade", kind: "text" },
      { name: "start_date", label: "Start date", kind: "date" },
      { name: "end_date", label: "End date", kind: "date" },
      { name: "is_current", label: "I study here now", kind: "checkbox", wide: true },
      { name: "location", label: "Location", kind: "text" },
      { name: "description", label: "Description", kind: "textarea", wide: true },
    ],
  },
  {
    key: "projects",
    title: "Projects",
    endpoint: "/api/projects/",
    profileKey: "projects",
    addLabel: "Add project",
    itemTitle: (i) => s(i.project_name),
    itemSubtitle: (i) => span(i),
    fields: [
      { name: "project_name", label: "Project name", kind: "text", required: true },
      { name: "project_url", label: "Link", kind: "url" },
      { name: "github_url", label: "Code", kind: "url" },
      { name: "start_date", label: "Start date", kind: "date" },
      { name: "end_date", label: "End date", kind: "date" },
      { name: "description", label: "Description", kind: "textarea", required: true, wide: true },
      { name: "highlights", label: "Bullets", kind: "lines", wide: true, hint: "One bullet per line." },
      { name: "technologies_used", label: "Technologies", kind: "tags", wide: true, hint: "Separate with commas." },
    ],
  },
  {
    key: "skills",
    title: "Skills",
    endpoint: "/api/technical-skills/",
    profileKey: "technical_skills",
    addLabel: "Add skill group",
    itemTitle: (i) => s(i.category),
    itemSubtitle: (i) => (Array.isArray(i.skills) ? i.skills.join(", ") : ""),
    fields: [
      { name: "category", label: "Group", kind: "text", required: true },
      { name: "skills", label: "Skills", kind: "tags", required: true, wide: true, hint: "Separate with commas." },
    ],
  },
  {
    key: "certifications",
    title: "Certifications",
    endpoint: "/api/certifications/",
    profileKey: "certifications",
    addLabel: "Add certification",
    itemTitle: (i) => s(i.certification_name),
    itemSubtitle: (i) => s(i.issuing_organization),
    fields: [
      { name: "certification_name", label: "Name", kind: "text", required: true },
      { name: "issuing_organization", label: "Issued by", kind: "text", required: true },
      { name: "issue_date", label: "Issue date", kind: "date" },
      { name: "expiry_date", label: "Expiry date", kind: "date" },
      { name: "credential_id", label: "Credential ID", kind: "text" },
      { name: "credential_url", label: "Credential link", kind: "url" },
      { name: "description", label: "Description", kind: "textarea", wide: true },
    ],
  },
  {
    key: "publications",
    title: "Publications",
    endpoint: "/api/publications/",
    profileKey: "publications",
    addLabel: "Add publication",
    itemTitle: (i) => s(i.title),
    itemSubtitle: (i) => s(i.publication_venue),
    fields: [
      { name: "title", label: "Title", kind: "text", required: true, wide: true },
      { name: "authors", label: "Authors", kind: "text" },
      { name: "publication_venue", label: "Published in", kind: "text" },
      { name: "publication_date", label: "Date", kind: "date" },
      { name: "doi", label: "DOI", kind: "text" },
      { name: "url", label: "Link", kind: "url", wide: true },
      { name: "description", label: "Description", kind: "textarea", wide: true },
    ],
  },
  {
    key: "custom",
    title: "Other sections",
    endpoint: "/api/custom-sections/",
    profileKey: "custom_sections",
    addLabel: "Add section",
    itemTitle: (i) => s(i.section_title),
    fields: [
      { name: "section_title", label: "Section title", kind: "text", required: true },
      { name: "content", label: "Content", kind: "textarea", required: true, wide: true },
    ],
  },
];

// form values -> API payload
export function toPayload(fields: Field[], form: FormData): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = form.get(f.name);
    if (f.kind === "checkbox") {
      out[f.name] = raw === "on";
      continue;
    }
    const v = typeof raw === "string" ? raw.trim() : "";
    if (f.kind === "lines") {
      out[f.name] = v.split("\n").map((x) => x.trim()).filter(Boolean);
    } else if (f.kind === "tags") {
      out[f.name] = v.split(",").map((x) => x.trim()).filter(Boolean);
    } else {
      out[f.name] = v === "" ? null : v;
    }
  }
  return out;
}

// API value -> form default
export function toDefault(field: Field, value: unknown): string {
  if (value == null) return "";
  if (Array.isArray(value)) return value.join(field.kind === "lines" ? "\n" : ", ");
  if (field.kind === "date") return String(value).slice(0, 10);
  return String(value);
}
