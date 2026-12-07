import { useRef, type DragEvent, type KeyboardEvent } from "react";

interface CodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  onFileDrop?: (file: File) => void;
  disabled?: boolean;
  placeholder?: string;
}

/**
 * Line-numbered Python code editor matching the Stitch QuickReview design.
 * Synchronizes gutter scroll with textarea scroll and supports 4-space Tab indentation.
 */
export function CodeEditor({
  value,
  onChange,
  onFileDrop,
  disabled = false,
  placeholder = "Paste Python code here or drop a .py file...",
}: CodeEditorProps) {
  const gutterRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const lines = value.length > 0 ? value.split("\n") : [""];
  const lineCount = Math.max(1, lines.length);

  function handleScroll() {
    if (gutterRef.current && textareaRef.current) {
      gutterRef.current.scrollTop = textareaRef.current.scrollTop;
    }
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Tab") {
      e.preventDefault();
      const target = e.currentTarget;
      const start = target.selectionStart;
      const end = target.selectionEnd;
      const updated = `${value.slice(0, start)}    ${value.slice(end)}`;
      onChange(updated);
      requestAnimationFrame(() => {
        if (textareaRef.current) {
          textareaRef.current.selectionStart = start + 4;
          textareaRef.current.selectionEnd = start + 4;
        }
      });
    }
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    if (!onFileDrop || disabled) return;
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      e.preventDefault();
      onFileDrop(dropped);
    }
  }

  return (
    <div
      onDragOver={(e) => {
        if (onFileDrop && !disabled) e.preventDefault();
      }}
      onDrop={handleDrop}
      className="flex-1 min-h-[460px] bg-surface-container-low flex font-code text-code-md overflow-hidden"
    >
      {/* Synchronized Line Number Gutter */}
      <div
        ref={gutterRef}
        aria-hidden="true"
        className="py-4 px-3 select-none text-right text-on-surface-variant bg-surface-container border-r border-outline-variant tabular-nums overflow-hidden shrink-0 min-w-[3rem]"
      >
        {Array.from({ length: lineCount }, (_, idx) => (
          <div key={idx + 1} className="leading-[20px]">
            {idx + 1}
          </div>
        ))}
      </div>

      {/* Editable Python Source Area */}
      <textarea
        ref={textareaRef}
        aria-label="Python source code editor"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onScroll={handleScroll}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        spellCheck={false}
        autoCapitalize="off"
        autoComplete="off"
        autoCorrect="off"
        placeholder={placeholder}
        className="flex-1 w-full h-full min-h-[460px] py-4 px-5 bg-transparent border-0 text-on-surface placeholder:text-on-surface-variant/60 font-code text-code-md leading-[20px] focus:ring-0 focus:outline-none resize-none overflow-auto whitespace-pre"
      />
    </div>
  );
}
