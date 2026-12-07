import { FileCode2, FolderOpen } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ReviewFileSummary } from "@/types/review";

interface TreeNode {
  name: string;
  fullPath: string;
  file?: ReviewFileSummary;
  children: Map<string, TreeNode>;
}

function buildTree(files: ReviewFileSummary[]): TreeNode {
  const root: TreeNode = { name: "", fullPath: "", children: new Map() };
  for (const file of files) {
    const parts = file.file_path.split("/").filter(Boolean);
    let current = root;
    parts.forEach((part, idx) => {
      const isLeaf = idx === parts.length - 1;
      const nextPath = current.fullPath ? `${current.fullPath}/${part}` : part;
      let child = current.children.get(part);
      if (!child) {
        child = {
          name: part,
          fullPath: nextPath,
          file: isLeaf ? file : undefined,
          children: new Map(),
        };
        current.children.set(part, child);
      } else if (isLeaf) {
        child.file = file;
      }
      current = child;
    });
  }
  return root;
}

interface FileTreeProps {
  files: ReviewFileSummary[];
  selectedFileId: string;
  onSelectFile: (fileId: string) => void;
}

/** Hierarchical project file explorer matching Stitch ProjectAnalysisResults.html. */
export function FileTree({ files, selectedFileId, onSelectFile }: FileTreeProps) {
  const root = buildTree(files);
  const filesWithFindings = files.filter((f) => f.finding_count > 0).length;

  function renderNode(node: TreeNode, depth: number) {
    const sortedChildren = Array.from(node.children.values()).sort((a, b) => {
      const aDir = a.children.size > 0 && !a.file;
      const bDir = b.children.size > 0 && !b.file;
      if (aDir !== bDir) return aDir ? -1 : 1;
      return a.name.localeCompare(b.name);
    });

    if (node.file) {
      const file = node.file;
      const isSelected = selectedFileId === file.id;
      return (
        <button
          key={file.id}
          type="button"
          onClick={() => onSelectFile(isSelected ? "" : file.id)}
          style={{ paddingLeft: `${depth * 16 + 10}px` }}
          className={cn(
            "w-full flex items-center justify-between pr-2.5 py-1.5 rounded text-left transition-colors duration-state-change border",
            isSelected
              ? "bg-surface-container-high text-on-surface border-outline-variant"
              : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high/60"
          )}
        >
          <span className="flex items-center gap-2 min-w-0">
            <FileCode2
              className={cn(
                "w-4 h-4 shrink-0",
                isSelected ? "text-primary-accent" : "text-on-surface-variant"
              )}
              aria-hidden="true"
            />
            <span className="truncate">{node.name}</span>
          </span>
          {file.parse_error ? (
            <Badge variant="warning" className="rounded px-1.5 py-0.5 text-label-sm">
              Skipped
            </Badge>
          ) : (
            <Badge variant="numeric">{file.finding_count}</Badge>
          )}
        </button>
      );
    }

    return (
      <div key={node.fullPath} className="flex flex-col gap-0.5">
        {node.name && (
          <div
            style={{ paddingLeft: `${depth * 16 + 8}px` }}
            className="flex items-center gap-2 pr-2 py-1.5 text-on-surface-variant"
          >
            <FolderOpen className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span className="truncate">{node.name}/</span>
          </div>
        )}
        {sortedChildren.map((child) => renderNode(child, node.name ? depth + 1 : depth))}
      </div>
    );
  }

  return (
    <aside
      aria-label="Project file explorer"
      className="lg:col-span-4 bg-surface-container border border-outline-variant rounded-lg overflow-hidden"
    >
      <header className="px-4 py-3 bg-surface-container-high border-b border-outline-variant flex items-center justify-between">
        <span className="font-title text-title-sm text-on-surface">Project files</span>
        <span className="font-code text-code-sm text-on-surface-variant tabular-nums">
          {filesWithFindings} with findings
        </span>
      </header>

      <div className="p-2 flex flex-col gap-1 font-code text-code-sm max-h-[640px] overflow-y-auto">
        <button
          type="button"
          onClick={() => onSelectFile("")}
          className={cn(
            "w-full flex items-center justify-between px-2.5 py-1.5 rounded text-left transition-colors duration-state-change border",
            selectedFileId === ""
              ? "bg-surface-container-high text-on-surface border-outline-variant"
              : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high/60"
          )}
        >
          <span>All project files</span>
          <Badge variant="numeric">{files.length}</Badge>
        </button>

        {renderNode(root, 0)}
      </div>
    </aside>
  );
}
