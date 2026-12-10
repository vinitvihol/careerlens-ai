export type DescriptionBlock =
  | { type: "heading"; text: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; items: string[] };

/**
 * Formats an ISO timestamp string into a clean, readable date label.
 * Returns null if the input is null or invalid.
 */
export function formatPostedDate(iso: string | null): string | null {
  if (!iso) return null;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return null;

  const formatted = parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

  const diffDays = Math.floor((Date.now() - parsed.getTime()) / (1000 * 60 * 60 * 24));
  if (diffDays === 0) return `${formatted} (Today)`;
  if (diffDays > 0 && diffDays <= 30) return `${formatted} (${diffDays}d ago)`;
  return formatted;
}

/**
 * Formats snake_case or hyphenated enum strings like "full_time" -> "Full Time".
 */
export function formatEnumLabel(value: string | null): string | null {
  if (!value) return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  return trimmed
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

/**
 * Normalizes required_skills into individual, trimmed, deduplicated tags
 * while preserving original skill casing and composite tokens like "UI/UX" or "AI/ML".
 */
export function normalizeSkills(
  skills: string[] | string | null | undefined
): string[] {
  if (!skills) return [];

  const rawEntries = Array.isArray(skills) ? skills : [skills];
  const seen = new Set<string>();
  const normalized: string[] = [];

  for (const entry of rawEntries) {
    if (typeof entry !== "string") continue;
    // Split only on commas or semicolons if any upstream source bundled skills into a string;
    // never split on "/" so tokens like "UI/UX", "AI/ML", and "ruby/rails" stay intact.
    const parts = entry.split(/[,;]+/);
    for (const part of parts) {
      const cleaned = part.replace(/\s+/g, " ").trim();
      if (!cleaned) continue;
      const key = cleaned.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        normalized.push(cleaned);
      }
    }
  }

  return normalized;
}

const ENTITY_MAP: Record<string, string> = {
  "&amp;": "&",
  "&lt;": "<",
  "&gt;": ">",
  "&quot;": '"',
  "&#39;": "'",
  "&#x27;": "'",
  "&apos;": "'",
  "&nbsp;": " ",
  "&rsquo;": "\u2019",
  "&lsquo;": "\u2018",
  "&rdquo;": "\u201d",
  "&ldquo;": "\u201c",
  "&mdash;": "\u2014",
  "&ndash;": "\u2013",
  "&bull;": "\u2022",
  "&middot;": "\u00b7",
};

function decodeHtmlEntities(input: string): string {
  return input
    .replace(/\u00a0/g, " ")
    .replace(/&(?:amp|lt|gt|quot|apos|nbsp|rsquo|lsquo|rdquo|ldquo|mdash|ndash|bull|middot|#39|#x27);/gi, (match) => {
      return ENTITY_MAP[match.toLowerCase()] ?? match;
    })
    .replace(/&#(\d+);/g, (_match, dec: string) => {
      const code = Number.parseInt(dec, 10);
      return Number.isFinite(code) && code > 0 ? String.fromCodePoint(code) : "";
    })
    .replace(/&#x([0-9a-f]+);/gi, (_match, hex: string) => {
      const code = Number.parseInt(hex, 16);
      return Number.isFinite(code) && code > 0 ? String.fromCodePoint(code) : "";
    });
}

function stripTagsAndClean(htmlOrText: string): string {
  const withBreaks = htmlOrText.replace(/<\s*br\s*\/?>/gi, "\n");
  const withoutTags = withBreaks.replace(/<[^>]+>/g, " ");
  return decodeHtmlEntities(withoutTags)
    .replace(/[ \t]*\n[ \t]*/g, "\n")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

const BULLET_LINE_RE = /^[\u00b7\u2022\u2023\u25e6\u25aa\u2043\u2013\-\*]+\s*(.+)$/;

function isHeadingElement(tagName: string, attrs: string, innerHtml: string, text: string): boolean {
  if (/^h[1-6]$/i.test(tagName)) {
    return true;
  }
  if (/class\s*=\s*["'][^"']*\bh[1-4]\b[^"']*["']/i.test(attrs)) {
    return text.length > 0 && text.length <= 90;
  }
  if (text.length === 0 || text.length > 85 || /[.!?]$/.test(text)) {
    return false;
  }

  // Detect standalone bold paragraphs/divs like <p><strong>Duties</strong></p>
  const strippedOuter = innerHtml.trim();
  if (/^<(strong|b)\b[^>]*>[\s\S]*<\/\1>$/i.test(strippedOuter)) {
    return true;
  }
  if (
    /font-weight\s*:\s*(bold|[6-9]00)/i.test(strippedOuter) &&
    !/<\/(p|div|li)>/i.test(strippedOuter) &&
    text.split(/\s+/).length <= 10
  ) {
    return true;
  }
  return false;
}

/**
 * Safely parses raw HTML or plain-text job descriptions into structured headings,
 * paragraphs, and bullet lists without injecting HTML into the DOM.
 */
export function parseDescriptionBlocks(raw: string): DescriptionBlock[] {
  if (!raw || !raw.trim()) return [];

  const blocks: DescriptionBlock[] = [];
  let pendingListItems: string[] = [];

  const flushList = () => {
    if (pendingListItems.length > 0) {
      blocks.push({ type: "list", items: pendingListItems });
      pendingListItems = [];
    }
  };

  const pushTextLine = (text: string, forceHeading = false) => {
    const cleaned = text.trim();
    if (!cleaned) return;

    if (forceHeading) {
      flushList();
      blocks.push({ type: "heading", text: cleaned });
      return;
    }

    const bulletMatch = cleaned.match(BULLET_LINE_RE);
    if (bulletMatch) {
      const itemText = bulletMatch[1].trim();
      if (itemText) {
        pendingListItems.push(itemText);
      }
      return;
    }

    flushList();
    blocks.push({ type: "paragraph", text: cleaned });
  };

  const hasHtmlBlocks = /<\s*(?:p|div|li|h[1-6]|ul|ol|br)\b/i.test(raw);

  if (hasHtmlBlocks) {
    // Tokenize top-level or sequential semantic HTML elements in document order.
    const blockTokenRe =
      /<(h[1-6]|li|p|div)\b([^>]*)>([\s\S]*?)<\/\1>/gi;

    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = blockTokenRe.exec(raw)) !== null) {
      const between = raw.slice(lastIndex, match.index);
      const betweenText = stripTagsAndClean(between);
      if (betweenText) {
        for (const line of betweenText.split(/\n{2,}/)) {
          pushTextLine(line);
        }
      }

      const [, tagName, attrs, innerHtml] = match;
      const lowerTag = tagName.toLowerCase();

      // If a wrapper div contains nested blocks (<p>, <li>, etc.), parse inner content instead.
      if (lowerTag === "div" && /<\s*(p|div|ul|ol|li|h[1-6])\b/i.test(innerHtml)) {
        const nested = parseDescriptionBlocks(innerHtml);
        for (const nb of nested) {
          if (nb.type === "list") {
            for (const item of nb.items) {
              pendingListItems.push(item);
            }
          } else {
            flushList();
            blocks.push(nb);
          }
        }
      } else {
        const text = stripTagsAndClean(innerHtml);
        if (text) {
          if (lowerTag === "li") {
            const bulletFree = text.replace(BULLET_LINE_RE, "$1").trim();
            if (bulletFree) {
              pendingListItems.push(bulletFree);
            }
          } else if (isHeadingElement(lowerTag, attrs, innerHtml, text)) {
            pushTextLine(text, true);
          } else {
            for (const line of text.split(/\n+/)) {
              pushTextLine(line);
            }
          }
        }
      }

      lastIndex = blockTokenRe.lastIndex;
    }

    const trailing = stripTagsAndClean(raw.slice(lastIndex));
    if (trailing) {
      for (const line of trailing.split(/\n+/)) {
        pushTextLine(line);
      }
    }
  } else {
    const plain = decodeHtmlEntities(raw).replace(/\r\n/g, "\n");
    for (const chunk of plain.split(/\n{2,}/)) {
      const lines = chunk
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      if (lines.length === 0) continue;

      if (lines.every((line) => BULLET_LINE_RE.test(line))) {
        for (const line of lines) {
          pushTextLine(line);
        }
      } else if (
        lines.length === 1 &&
        lines[0].length <= 70 &&
        lines[0].endsWith(":")
      ) {
        pushTextLine(lines[0].slice(0, -1), true);
      } else {
        for (const line of lines) {
          pushTextLine(line);
        }
      }
    }
  }

  flushList();
  return blocks;
}

/**
 * Converts raw or HTML-formatted job descriptions into readable plain text.
 */
export function toReadableDescription(raw: string): string {
  const blocks = parseDescriptionBlocks(raw);
  return blocks
    .map((block) => {
      if (block.type === "heading") return block.text;
      if (block.type === "paragraph") return block.text;
      return block.items.map((item) => `• ${item}`).join("\n");
    })
    .join("\n\n");
}

/**
 * Validates that an external posting URL uses http:// or https://.
 */
export function isSafeHttpUrl(url: string | null): url is string {
  if (!url) return false;
  const trimmed = url.trim();
  return trimmed.startsWith("https://") || trimmed.startsWith("http://");
}
