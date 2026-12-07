import { type ReactNode } from "react";
import { cn } from "@/lib/utils";

const PYTHON_KEYWORDS = new Set([
  "False",
  "None",
  "True",
  "and",
  "as",
  "assert",
  "async",
  "await",
  "break",
  "class",
  "continue",
  "def",
  "del",
  "elif",
  "else",
  "except",
  "finally",
  "for",
  "from",
  "global",
  "if",
  "import",
  "in",
  "is",
  "lambda",
  "nonlocal",
  "not",
  "or",
  "pass",
  "raise",
  "return",
  "try",
  "while",
  "with",
  "yield",
]);

const PYTHON_TYPES = new Set([
  "int",
  "str",
  "float",
  "bool",
  "list",
  "dict",
  "set",
  "tuple",
  "bytes",
  "object",
  "Exception",
  "ValueError",
  "Request",
  "HTTPException",
]);

const TOKEN_RE =
  /(#.*$)|([fFbBrRuU]{0,2}"(?:\\.|[^"\\])*"|[fFbBrRuU]{0,2}'(?:\\.|[^'\\])*')|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)/g;

/** Lightweight, XSS-safe Python line tokenizer using Stitch FindingDetails colors. */
function highlightPythonLine(line: string): ReactNode[] {
  if (!line) return [" "];
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  TOKEN_RE.lastIndex = 0;

  let match: RegExpExecArray | null;
  while ((match = TOKEN_RE.exec(line)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(line.slice(lastIndex, match.index));
    }
    const [full, comment, strLit, numLit, ident] = match;
    const key = `${match.index}-${full.length}`;
    if (comment) {
      nodes.push(
        <span key={key} className="tok-cm">
          {comment}
        </span>
      );
    } else if (strLit) {
      nodes.push(
        <span key={key} className="tok-str">
          {strLit}
        </span>
      );
    } else if (numLit) {
      nodes.push(
        <span key={key} className="tok-type">
          {numLit}
        </span>
      );
    } else if (ident) {
      if (PYTHON_KEYWORDS.has(ident)) {
        nodes.push(
          <span key={key} className="tok-kw">
            {ident}
          </span>
        );
      } else if (PYTHON_TYPES.has(ident)) {
        nodes.push(
          <span key={key} className="tok-type">
            {ident}
          </span>
        );
      } else {
        const after = line[TOKEN_RE.lastIndex];
        if (after === "(") {
          nodes.push(
            <span key={key} className="tok-fn">
              {ident}
            </span>
          );
        } else {
          nodes.push(ident);
        }
      }
    }
    lastIndex = TOKEN_RE.lastIndex;
  }

  if (lastIndex < line.length) {
    nodes.push(line.slice(lastIndex));
  }
  return nodes;
}

interface CodeViewerProps {
  code: string;
  startLine?: number;
  highlightStart?: number;
  highlightEnd?: number;
  highlightTone?: "error" | "success";
}

/**
 * Line-numbered syntax-highlighted code viewer matching Stitch FindingDetails.html.
 */
export function CodeViewer({
  code,
  startLine = 1,
  highlightStart,
  highlightEnd,
  highlightTone = "error",
}: CodeViewerProps) {
  const lines = code.split("\n");

  return (
    <div className="bg-surface-container-low flex font-code text-code-md overflow-x-auto">
      {/* Line Numbers Gutter */}
      <div
        aria-hidden="true"
        className="py-3 px-3 select-none text-right text-on-surface-variant bg-surface-container border-r border-outline-variant tabular-nums flex flex-col shrink-0 min-w-[3rem]"
      >
        {lines.map((_, idx) => {
          const lineNum = startLine + idx;
          const isHighlighted =
            highlightStart !== undefined &&
            highlightEnd !== undefined &&
            lineNum >= highlightStart &&
            lineNum <= highlightEnd;
          return (
            <span
              key={lineNum}
              className={cn(
                "leading-[20px]",
                isHighlighted &&
                  (highlightTone === "error"
                    ? "text-error-text font-semibold"
                    : "text-success-text font-semibold")
              )}
            >
              {lineNum}
            </span>
          );
        })}
      </div>

      {/* Code Lines */}
      <pre className="py-3 px-5 flex-1 text-on-surface m-0 leading-[20px]">
        <code>
          {lines.map((line, idx) => {
            const lineNum = startLine + idx;
            const isHighlighted =
              highlightStart !== undefined &&
              highlightEnd !== undefined &&
              lineNum >= highlightStart &&
              lineNum <= highlightEnd;

            return (
              <span
                key={lineNum}
                className={cn(
                  "block -mx-5 px-5 min-h-[20px]",
                  isHighlighted &&
                    (highlightTone === "error"
                      ? "bg-error-container/70"
                      : "bg-success-container/70")
                )}
              >
                {highlightPythonLine(line)}
              </span>
            );
          })}
        </code>
      </pre>
    </div>
  );
}
