import roadmapRaw from '../data/ROADMAP.md?raw';

export interface RoadmapSection {
  id: string;
  num: string;
  shortLabel: string;
  heading: string;
  tone: 'now' | 'next' | 'planned' | 'meta';
  html: string;
}

export interface ParsedRoadmap {
  title: string;
  introHtml: string;
  sections: RoadmapSection[];
}

const REPO_URL = 'https://github.com/albiexai/synth-city';

function escapeHtml(text: string): string {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function resolveHref(rawHref: string): { href: string; external: boolean } {
  const href = rawHref.trim();
  if (/^https?:\/\//i.test(href)) {
    return { href, external: true };
  }
  if (href.startsWith('/') || href.startsWith('#') || href.startsWith('mailto:')) {
    return { href, external: false };
  }
  const normalized = href.replace(/^\.\//, '');
  if (normalized === 'CHANGELOG.md') {
    return { href: '/docs/changelog', external: false };
  }
  if (normalized.endsWith('/')) {
    return { href: `${REPO_URL}/tree/master/${normalized}`, external: true };
  }
  return { href: `${REPO_URL}/blob/master/${normalized}`, external: true };
}

function renderInlineFragment(raw: string, linkIssues: boolean): string {
  // Protect inline code spans first so bold/italic/#NNNN inside code stay literal.
  const codeSpans: string[] = [];
  let text = raw.replace(/`([^`]+)`/g, (_match, code: string) => {
    const idx = codeSpans.length;
    codeSpans.push(`<code>${escapeHtml(code)}</code>`);
    return `\u0000CODE${idx}\u0000`;
  });

  text = escapeHtml(text);

  // Bold (**...**) then italic (*...*)
  text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  text = text.replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>');

  if (linkIssues) {
    text = text.replace(
      /(?<![A-Za-z0-9_/&;])#([1-9][0-9]*)\b/g,
      `<a class="rm-issue" href="${REPO_URL}/issues/$1">#$1</a>`,
    );
  }

  return text.replace(/\u0000CODE(\d+)\u0000/g, (_m, idx: string) => codeSpans[Number(idx)]);
}

function renderInline(raw: string): string {
  // Split out Markdown links [label](url) first so link text is rendered without
  // nested <a> tags while keeping support for code/bold inside labels (e.g. [`docs/...`](...)).
  const parts: string[] = [];
  const linkRe = /\[([^\]]+)\]\(([^)]+)\)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = linkRe.exec(raw)) !== null) {
    if (match.index > lastIndex) {
      parts.push(renderInlineFragment(raw.slice(lastIndex, match.index), true));
    }
    const labelHtml = renderInlineFragment(match[1], false);
    const { href, external } = resolveHref(match[2]);
    const attrs = external ? ' rel="noopener"' : '';
    parts.push(`<a href="${escapeHtml(href)}"${attrs}>${labelHtml}</a>`);
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < raw.length) {
    parts.push(renderInlineFragment(raw.slice(lastIndex), true));
  }

  return parts.join('');
}

function renderBlocks(lines: string[]): string {
  const html: string[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) {
      i++;
      continue;
    }

    if (line.startsWith('### ')) {
      html.push(`<h3>${renderInline(line.slice(4).trim())}</h3>`);
      i++;
      continue;
    }

    if (/^[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*]\s+/, ''))}</li>`);
        i++;
      }
      html.push(`<ul class="rm-list">${items.join('')}</ul>`);
      continue;
    }

    if (/^\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s+/, ''))}</li>`);
        i++;
      }
      html.push(`<ol class="rm-olist">${items.join('')}</ol>`);
      continue;
    }

    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('### ') &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i++;
    }
    html.push(`<p>${renderInline(paraLines.join(' '))}</p>`);
  }

  return html.join('\n');
}

function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function classifyTone(shortLabel: string): RoadmapSection['tone'] {
  const lower = shortLabel.toLowerCase();
  if (lower === 'now') return 'now';
  if (lower === 'next') return 'next';
  if (lower.startsWith('how ')) return 'meta';
  return 'planned';
}

export function loadRoadmap(): ParsedRoadmap {
  const raw = roadmapRaw.replace(/\r\n/g, '\n');
  if (!raw.trim()) {
    throw new Error('Synced ROADMAP.md at src/data/ROADMAP.md is empty.');
  }

  const lines = raw.split('\n');
  let title = '';
  const introLines: string[] = [];
  const rawSections: { heading: string; lines: string[] }[] = [];
  let current: { heading: string; lines: string[] } | null = null;

  for (const line of lines) {
    if (!title && line.startsWith('# ')) {
      title = line.slice(2).trim();
      continue;
    }
    if (line.startsWith('## ')) {
      current = { heading: line.slice(3).trim(), lines: [] };
      rawSections.push(current);
      continue;
    }
    if (current) {
      current.lines.push(line);
    } else if (title) {
      introLines.push(line);
    }
  }

  if (!title) {
    throw new Error('Synced ROADMAP.md must start with a single # heading.');
  }
  if (rawSections.length === 0) {
    throw new Error('Synced ROADMAP.md must contain at least one ## section.');
  }

  const usedIds = new Set<string>();
  const sections: RoadmapSection[] = rawSections.map((sec, idx) => {
    const colon = sec.heading.indexOf(':');
    const shortLabel = colon > 0 ? sec.heading.slice(0, colon).trim() : sec.heading;
    let id = slugify(shortLabel) || `section-${idx + 1}`;
    if (usedIds.has(id)) {
      id = `${id}-${idx + 1}`;
    }
    usedIds.add(id);

    return {
      id,
      num: String(idx + 1).padStart(2, '0'),
      shortLabel,
      heading: sec.heading,
      tone: classifyTone(shortLabel),
      html: renderBlocks(sec.lines),
    };
  });

  return {
    title,
    introHtml: renderBlocks(introLines),
    sections,
  };
}
