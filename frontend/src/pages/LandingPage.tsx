import { Link } from "react-router-dom";
import { ArrowRight, Code2, FolderArchive, FolderOpen } from "lucide-react";
import logoUrl from "@/assets/logo.png";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Public Landing Page ("/") faithfully preserving Stitch LandingPageRedesign.html. */
export function LandingPage() {
  return (
    <div className="min-h-screen flex flex-col augment-canvas text-on-surface font-body antialiased">
      {/* Sticky Navigation Bar */}
      <header className="sticky top-0 z-40 border-b border-outline-variant/60 bg-surface/90">
        <div className="max-w-[1200px] mx-auto px-6 h-16 flex items-center justify-between gap-6">
          <Link to="/" className="flex items-center gap-2.5 shrink-0">
            <img
              src={logoUrl}
              alt="ReviewAI logo"
              className="w-7 h-7 rounded object-contain border border-outline-variant shrink-0"
            />
            <span className="font-headline text-title-md text-on-surface">ReviewAI</span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-8">
            <a
              href="#preview"
              className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
            >
              Product
            </a>
            <a
              href="#capabilities"
              className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
            >
              Features
            </a>
            <a
              href="#how-it-works"
              className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
            >
              How it works
            </a>
            <Link
              to="/history"
              className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change"
            >
              Review History
            </Link>
          </nav>

          <div className="flex items-center gap-3 shrink-0">
            <Link
              to="/dashboard"
              className={cn(
                buttonVariants({ variant: "secondary", size: "sm" }),
                "bg-surface-container-low"
              )}
            >
              Dashboard
            </Link>
            <Link
              to="/quick-review"
              className="inline-flex items-center justify-center px-4 py-2 rounded bg-on-surface text-surface hover:bg-on-primary-container font-label text-label-lg transition-colors duration-state-change"
            >
              Start Quick Review
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 flex flex-col">
        {/* Hero Section */}
        <section className="pt-16 pb-20 px-6">
          <div className="max-w-[1120px] mx-auto flex flex-col items-center text-center gap-6">
            <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-surface-container-low border border-outline-variant">
              <span className="font-code text-code-sm text-on-surface-variant uppercase tracking-wider">
                AI CODE REVIEW: PYTHON AST + OPENAI
              </span>
            </div>

            <h1 className="font-display hero-headline text-on-surface-variant max-w-4xl text-balance">
              Better <span className="text-on-surface font-normal">Code.</span> Better{" "}
              <span className="text-on-surface font-normal">Reviews.</span>
              <br />
              Better <span className="text-on-surface font-normal">Software.</span>
            </h1>

            <p className="font-body text-body-md text-on-surface-variant max-w-xl text-pretty">
              An AI-powered Python code review platform combining static AST rules with OpenAI
              explanations to help you spot potential bugs, security risks, and code quality issues
              without executing uploaded code.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
              <Link
                to="/quick-review"
                className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-on-surface text-surface hover:bg-on-primary-container font-label text-label-lg transition-colors duration-state-change"
              >
                <Code2 className="w-4 h-4" aria-hidden="true" />
                <span>Quick Python Review</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                to="/project-review"
                className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-surface-container-low text-on-surface border border-outline-variant hover:bg-surface-container-high font-label text-label-lg transition-colors duration-state-change"
              >
                <FolderArchive className="w-4 h-4 text-primary-accent" aria-hidden="true" />
                <span>Upload ZIP Project</span>
              </Link>
            </div>
          </div>

          {/* Illustrative 3-Pane IDE Preview matching LandingPageRedesign.html */}
          <div id="preview" className="max-w-[1120px] mx-auto mt-14">
            <div className="bg-surface-container border border-outline-variant rounded-xl overflow-hidden ide-shadow">
              <div className="h-10 px-4 bg-surface-container-low border-b border-outline-variant flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-outline" />
                  <span className="w-2.5 h-2.5 rounded-full bg-outline" />
                  <span className="w-2.5 h-2.5 rounded-full bg-outline" />
                  <span className="ml-3 font-code text-code-sm text-on-surface-variant">
                    ReviewAI Workspace · Illustrative Preview
                  </span>
                </div>
                <span className="font-code text-code-sm text-on-surface-variant">
                  Python AST + OpenAI
                </span>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 min-h-[340px]">
                {/* Left: File Tree */}
                <div className="lg:col-span-3 bg-surface-container-low border-b lg:border-b-0 lg:border-r border-outline-variant p-3 flex flex-col gap-1 font-code text-code-sm">
                  <span className="px-2 py-1 font-label text-label-sm text-on-surface-variant uppercase tracking-wider">
                    Project files
                  </span>
                  <div className="flex items-center gap-1.5 px-2 py-1 text-on-surface-variant">
                    <FolderOpen className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>src/db</span>
                  </div>
                  <div className="flex items-center justify-between px-3 py-1.5 rounded bg-surface-container-high text-on-surface border border-outline-variant">
                    <span>queries.py</span>
                    <span className="text-error-text tabular-nums">1</span>
                  </div>
                  <div className="flex items-center gap-1.5 px-2 py-1 text-on-surface-variant mt-1">
                    <FolderOpen className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>src/api</span>
                  </div>
                  <div className="flex items-center justify-between px-3 py-1 text-on-surface-variant">
                    <span>auth.py</span>
                    <span className="text-warning-text tabular-nums">1</span>
                  </div>
                </div>

                {/* Center: Flagged Python Code */}
                <div className="lg:col-span-5 bg-surface border-b lg:border-b-0 lg:border-r border-outline-variant flex flex-col min-w-0">
                  <div className="px-4 py-2 bg-surface-container-low border-b border-outline-variant flex items-center justify-between">
                    <span className="font-code text-code-sm text-on-surface">src/db/queries.py</span>
                    <span className="font-code text-code-sm text-error-text tabular-nums">
                      L5 flagged
                    </span>
                  </div>
                  <div className="flex-1 flex font-code text-code-sm overflow-x-auto p-3 gap-3">
                    <div
                      aria-hidden="true"
                      className="select-none text-right text-on-surface-variant tabular-nums flex flex-col leading-[20px]"
                    >
                      <span>1</span>
                      <span>2</span>
                      <span>3</span>
                      <span>4</span>
                      <span className="text-error-text">5</span>
                      <span>6</span>
                    </div>
                    <pre className="m-0 text-on-surface min-w-0 leading-[20px]">
                      <code>
                        <span className="tok-kw">from</span> sqlalchemy{" "}
                        <span className="tok-kw">import</span> text
                        {"\n\n"}
                        <span className="tok-kw">def</span>{" "}
                        <span className="tok-fn">get_tenant_billing</span>(db, tid:{" "}
                        <span className="tok-type">str</span>):
                        {"\n"}
                        <span className="block bg-error-container/60 -mx-2 px-2">
                          {"    "}sql ={" "}
                          <span className="tok-str">
                            f&quot;SELECT * FROM billing WHERE id=&apos;&#123;tid&#125;&apos;&quot;
                          </span>
                        </span>
                        <span className="block bg-error-container/60 -mx-2 px-2">
                          {"    "}
                          <span className="tok-kw">return</span> db.execute(text(sql))
                        </span>
                      </code>
                    </pre>
                  </div>
                </div>

                {/* Right: Sample Findings */}
                <div className="lg:col-span-4 bg-surface-container-low p-4 flex flex-col justify-between gap-4">
                  <div className="flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <span className="font-label text-label-md text-on-surface">
                        Example Findings
                      </span>
                      <span className="font-code text-code-sm text-on-surface-variant">
                        AST + AI
                      </span>
                    </div>

                    <div className="bg-surface-container border border-outline-variant rounded p-3 flex flex-col gap-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-label text-label-sm text-error-text">
                          Critical · SEC-001
                        </span>
                        <span className="font-code text-code-sm text-on-surface-variant">
                          L4–L5
                        </span>
                      </div>
                      <p className="font-title text-title-sm text-on-surface">
                        Dynamic SQL string in text()
                      </p>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        Replace string interpolation with parameterized SQL bindings.
                      </p>
                    </div>

                    <div className="bg-surface-container border border-outline-variant rounded p-3 flex flex-col gap-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-label text-label-sm text-warning-text">
                          High · BUG-001
                        </span>
                        <span className="font-code text-code-sm text-on-surface-variant">
                          auth.py
                        </span>
                      </div>
                      <p className="font-title text-title-sm text-on-surface">
                        Mutable default argument
                      </p>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        Default to None and initialize inside the function body.
                      </p>
                    </div>
                  </div>

                  <Link
                    to="/quick-review"
                    className="font-label text-label-md text-primary-accent hover:underline"
                  >
                    Try with your own Python code →
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Capabilities Section */}
        <section id="capabilities" className="border-t border-outline-variant py-20 px-6">
          <div className="max-w-[1120px] mx-auto flex flex-col gap-16">
            <div className="flex flex-col gap-2 max-w-2xl">
              <h2 className="font-headline text-headline-lg text-on-surface">
                Built for safe, structured Python code review.
              </h2>
              <p className="font-body text-body-md text-on-surface-variant">
                Deterministic Python AST checks paired with validated OpenAI explanations across
                single files and zipped repositories.
              </p>
            </div>

            {/* Capability 1 */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
              <div className="lg:col-span-5 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">
                  01 · Static AST Analysis
                </span>
                <h3 className="font-headline text-headline-md text-on-surface">
                  Detect common bugs and risky patterns safely.
                </h3>
                <p className="font-body text-body-md text-on-surface-variant text-pretty">
                  Uses Python&apos;s built-in AST parser in memory without ever importing or
                  executing uploaded code—catching mutable defaults, bare except blocks, loop I/O,
                  and risky calls like eval() or shell=True.
                </p>
              </div>
              <div className="lg:col-span-7 bg-surface-container-low border border-outline-variant rounded-lg p-5 font-code text-code-sm">
                <div className="flex items-center justify-between pb-3 mb-3 border-b border-outline-variant">
                  <span className="text-on-surface">cache.py · BUG-001</span>
                  <span className="text-warning-text">Static AST · High</span>
                </div>
                <pre className="m-0 text-on-surface overflow-x-auto">
                  <code>
                    <span className="tok-kw">def</span>{" "}
                    <span className="tok-fn">register_hooks</span>(target:{" "}
                    <span className="tok-type">str</span>, hooks:{" "}
                    <span className="tok-type">list</span> = []):{" "}
                    <span className="tok-cm"># shared across calls</span>
                    {"\n"}
                    {"    "}hooks.append(target)
                  </code>
                </pre>
              </div>
            </div>

            {/* Capability 2 */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
              <div className="lg:col-span-7 order-2 lg:order-1 bg-surface-container-low border border-outline-variant rounded-lg p-5 flex flex-col gap-3">
                <div className="flex items-center justify-between pb-3 border-b border-outline-variant">
                  <span className="font-code text-code-sm text-on-surface">
                    Validated AI Explanations &amp; Fixes
                  </span>
                  <span className="font-code text-code-sm text-primary-accent">
                    AST + AI Sources
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="bg-surface-container border border-outline-variant rounded p-3 flex flex-col gap-1">
                    <span className="font-code text-code-sm text-error-text">CWE-89 · SEC-001</span>
                    <span className="font-body text-body-sm text-on-surface">
                      Dynamic SQL query construction
                    </span>
                  </div>
                  <div className="bg-surface-container border border-outline-variant rounded p-3 flex flex-col gap-1">
                    <span className="font-code text-code-sm text-warning-text">
                      CWE-327 · SEC-005
                    </span>
                    <span className="font-body text-body-sm text-on-surface">
                      Insecure JWT &quot;none&quot; algorithm
                    </span>
                  </div>
                </div>
              </div>
              <div className="lg:col-span-5 order-1 lg:order-2 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">
                  02 · AI Explanations &amp; Suggested Patches
                </span>
                <h3 className="font-headline text-headline-md text-on-surface">
                  Understand why an issue fails before fixing it.
                </h3>
                <p className="font-body text-body-md text-on-surface-variant text-pretty">
                  OpenAI responses are schema-validated against actual source line bounds, clearly
                  distinguished from static AST findings, and paired with suggested patches for
                  manual review.
                </p>
              </div>
            </div>

            {/* Capability 3 */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
              <div className="lg:col-span-5 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">
                  03 · Repository ZIP Ingestion
                </span>
                <h3 className="font-headline text-headline-md text-on-surface">
                  Analyze multi-file Python archives safely.
                </h3>
                <p className="font-body text-body-md text-on-surface-variant text-pretty">
                  Upload .zip projects up to 50 MB with Zip-Slip path validation, symlink rejection,
                  ZIP-bomb limits, automatic exclusion of .venv and __pycache__, and grouped results
                  saved in PostgreSQL.
                </p>
              </div>
              <div className="lg:col-span-7 bg-surface-container-low border border-outline-variant rounded-lg p-5 flex flex-wrap items-center justify-center gap-3 font-code text-code-sm">
                <div className="px-3 py-2 rounded bg-surface-container border border-outline-variant text-on-surface">
                  project.zip (≤ 50 MB)
                </div>
                <ArrowRight className="w-4 h-4 text-primary-accent" aria-hidden="true" />
                <div className="px-3 py-2 rounded bg-primary-container border border-outline-variant text-on-primary-container">
                  Safe AST + Security Scan
                </div>
                <ArrowRight className="w-4 h-4 text-primary-accent" aria-hidden="true" />
                <div className="px-3 py-2 rounded bg-surface-container border border-outline-variant text-on-surface">
                  File-Grouped Findings
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works Section */}
        <section id="how-it-works" className="border-t border-outline-variant bg-surface-container-low py-20 px-6">
          <div className="max-w-[1120px] mx-auto flex flex-col gap-10">
            <div className="flex flex-col gap-2">
              <h2 className="font-headline text-headline-lg text-on-surface">From code to clarity.</h2>
              <p className="font-body text-body-md text-on-surface-variant">
                Three steps from Python source to persisted, reviewable findings.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-stretch">
              <div className="bg-surface-container border border-outline-variant rounded-lg p-6 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">Step 1</span>
                <h3 className="font-title text-title-md text-on-surface">
                  Submit a file or ZIP archive.
                </h3>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Paste or upload a single .py file in Quick Review, or upload a repository .zip
                  archive up to 50 MB.
                </p>
              </div>
              <div className="bg-surface-container border border-outline-variant rounded-lg p-6 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">Step 2</span>
                <h3 className="font-title text-title-md text-on-surface">
                  Run AST &amp; AI analysis.
                </h3>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Deterministic Python AST checks run first, followed by optional OpenAI explanations
                  and suggested fixes validated against real line bounds.
                </p>
              </div>
              <div className="bg-surface-container border border-outline-variant rounded-lg p-6 flex flex-col gap-3">
                <span className="font-code text-code-sm text-primary-accent">Step 3</span>
                <h3 className="font-title text-title-md text-on-surface">
                  Inspect findings &amp; history.
                </h3>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Filter findings by file, severity, or source, copy suggested patches manually, and
                  revisit past runs in Review History.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Final CTA */}
        <section className="border-t border-outline-variant py-24 px-6">
          <div className="max-w-[900px] mx-auto flex flex-col items-center text-center gap-6">
            <h2 className="font-display text-display-lg text-on-surface text-balance">
              Write better Python. Review with confidence.
            </h2>
            <div className="flex flex-wrap items-center justify-center gap-3">
              <Link
                to="/quick-review"
                className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-on-surface text-surface hover:bg-on-primary-container font-label text-label-lg transition-colors duration-state-change"
              >
                <span>Start Quick Review</span>
              </Link>
              <Link
                to="/project-review"
                className={cn(buttonVariants({ variant: "secondary" }))}
              >
                <span>Full Project Review</span>
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-outline-variant bg-surface-container-low">
        <div className="max-w-[1200px] mx-auto px-6 py-8 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <img
              src={logoUrl}
              alt="ReviewAI logo"
              className="w-6 h-6 rounded object-contain border border-outline-variant shrink-0"
            />
            <span className="font-label text-label-md text-on-surface">ReviewAI</span>
            <span className="font-body text-body-sm text-on-surface-variant">
              · AI-Powered Python Code Review
            </span>
          </div>
          <div className="flex items-center gap-6">
            <Link to="/dashboard" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
              Dashboard
            </Link>
            <Link to="/quick-review" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
              Quick Review
            </Link>
            <Link to="/project-review" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
              Project ZIP
            </Link>
            <Link to="/history" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
              History
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
