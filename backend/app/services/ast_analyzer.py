"""Pure Python AST static analyzer for ReviewAI.

Design principles:
- Completely independent of FastAPI, SQLAlchemy, PostgreSQL, and OpenAI.
- Never imports, compiles-and-runs, evals, or executes uploaded Python code.
- Enforces file size, line count, parser recursion, AST depth, and node-count limits.
- Tracks simple single-scope local variable assignments for SEC-001 dynamic SQL;
  full inter-procedural or cross-file taint tracking is explicitly out of scope.
- Risky API findings (eval, exec, pickle.loads, yaml.load, shell=True) flag
  potentially hazardous patterns and are not automatic proof of exploitability.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import re

_SECRET_VAR_RE = re.compile(
    r"(secret|api_key|apikey|password|passwd|auth_token|access_token|private_key)",
    re.IGNORECASE,
)
_SQL_EXECUTE_METHODS = {"execute", "executemany", "executescript"}
_HTTP_METHODS = {"get", "post", "put", "delete", "patch"}
_SUBPROCESS_FUNCS = {"run", "Popen", "call", "check_call", "check_output"}
_WEAK_HASH_FUNCS = {"md5", "sha1"}


@dataclass(frozen=True)
class ASTAnalyzerConfig:
    """Resource and rule thresholds for AST static analysis."""

    max_file_bytes: int = 524_288  # 512 KB
    max_lines: int = 15_000
    max_ast_depth: int = 200
    max_ast_nodes: int = 100_000
    max_function_lines: int = 60
    max_nesting_depth: int = 4


@dataclass(frozen=True)
class ASTFinding:
    """Deterministic static-analysis finding anchored to exact source lines."""

    rule_id: str
    category: str  # 'security' | 'bug' | 'performance' | 'quality'
    severity: str  # 'critical' | 'high' | 'medium' | 'low'
    confidence: int
    title: str
    summary: str
    line_start: int
    line_end: int
    code_snippet: str
    why_it_fails: str
    production_impact: str
    suggested_fix_title: str
    suggested_code: str | None = None
    cwe_id: str | None = None
    source: str = "ast"


@dataclass
class FileAnalysisResult:
    """Result of analyzing a single Python file."""

    file_path: str
    loc: int
    findings: list[ASTFinding] = field(default_factory=list)
    parse_error: str | None = None
    ast_node_count: int = 0


def count_loc(source: str) -> int:
    """Count non-empty lines of Python source code."""
    return sum(1 for line in source.splitlines() if line.strip())


def extract_snippet(lines: list[str], line_start: int, line_end: int, context: int = 2) -> str:
    """Slice exact source lines with small surrounding context (1-indexed)."""
    if not lines:
        return ""
    start_idx = max(0, line_start - 1 - context)
    end_idx = min(len(lines), line_end + context)
    return "\n".join(lines[start_idx:end_idx])


def _get_call_parts(node: ast.Call) -> tuple[str | None, str]:
    """Return (receiver_name, method_or_func_name) for common call shapes."""
    func = node.func
    if isinstance(func, ast.Name):
        return None, func.id
    if isinstance(func, ast.Attribute):
        if isinstance(func.value, ast.Name):
            return func.value.id, func.attr
        return None, func.attr
    return None, ""


def _is_dynamic_string_expr(expr: ast.AST) -> bool:
    """Return True if an expression dynamically constructs a string."""
    if isinstance(expr, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in expr.values)
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Mod)):
        # Flag concatenation or %-formatting unless both sides are pure string literals.
        if isinstance(expr.left, ast.Constant) and isinstance(expr.right, ast.Constant):
            return False
        return True
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        if expr.func.attr == "format":
            return True
    return False


def _keyword_arg(node: ast.Call, name: str) -> ast.AST | None:
    """Return the AST value node for a named keyword argument, if present."""
    for kw in node.keywords:
        if kw.arg == name:
            return kw.value
    return None


def _is_bool_constant(node: ast.AST | None, expected: bool) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, bool) and node.value is expected


class _RuleVisitor(ast.NodeVisitor):
    """Depth- and node-bounded AST visitor implementing ReviewAI's deterministic rules."""

    def __init__(self, lines: list[str], config: ASTAnalyzerConfig) -> None:
        self.lines = lines
        self.config = config
        self.findings: list[ASTFinding] = []
        self.node_count = 0
        self.limit_error: str | None = None

        self._depth = 0
        self._loop_depth = 0
        self._control_depth = 0
        # Scope stack for SEC-001 simple local variable tracking (non-interprocedural).
        self._dynamic_sql_vars: list[dict[str, bool]] = [{}]
        self._seen_keys: set[tuple[str, int]] = set()

        # Import tracking for QUAL-002 (module-level imports).
        self._imports: list[tuple[str, int, int]] = []
        self._referenced_names: set[str] = set()
        self._exported_names: set[str] = set()

    def visit(self, node: ast.AST) -> None:
        if self.limit_error is not None:
            return
        self.node_count += 1
        if self.node_count > self.config.max_ast_nodes:
            self.limit_error = (
                f"AST node limit exceeded ({self.node_count} > {self.config.max_ast_nodes})"
            )
            return

        self._depth += 1
        if self._depth > self.config.max_ast_depth:
            self.limit_error = (
                f"AST depth limit exceeded ({self._depth} > {self.config.max_ast_depth})"
            )
            self._depth -= 1
            return

        try:
            super().visit(node)
        finally:
            self._depth -= 1

    def _add_finding(
        self,
        *,
        rule_id: str,
        category: str,
        severity: str,
        confidence: int,
        title: str,
        summary: str,
        node: ast.AST,
        why_it_fails: str,
        production_impact: str,
        suggested_fix_title: str,
        suggested_code: str | None = None,
        cwe_id: str | None = None,
    ) -> None:
        line_start = getattr(node, "lineno", 1) or 1
        line_end = getattr(node, "end_lineno", line_start) or line_start
        if line_end < line_start:
            line_end = line_start

        key = (rule_id, line_start)
        if key in self._seen_keys:
            return
        self._seen_keys.add(key)

        self.findings.append(
            ASTFinding(
                rule_id=rule_id,
                category=category,
                severity=severity,
                confidence=confidence,
                title=title,
                summary=summary,
                line_start=line_start,
                line_end=line_end,
                code_snippet=extract_snippet(self.lines, line_start, line_end),
                why_it_fails=why_it_fails,
                production_impact=production_impact,
                suggested_fix_title=suggested_fix_title,
                suggested_code=suggested_code,
                cwe_id=cwe_id,
            )
        )

    def _mark_dynamic_var(self, name: str, is_dynamic: bool) -> None:
        scope = self._dynamic_sql_vars[-1]
        if is_dynamic:
            scope[name] = True
        else:
            scope.pop(name, None)

    def _is_dynamic_or_tracked_sql(self, expr: ast.AST) -> bool:
        if _is_dynamic_string_expr(expr):
            return True
        if isinstance(expr, ast.Name):
            return self._dynamic_sql_vars[-1].get(expr.id, False)
        if isinstance(expr, ast.Call):
            _, fn = _get_call_parts(expr)
            if fn == "text" and expr.args:
                return self._is_dynamic_or_tracked_sql(expr.args[0])
        return False

    def visit_Module(self, node: ast.Module) -> None:
        # Record top-level imports and __all__ before traversing bodies.
        for stmt in node.body:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    if bound != "_":
                        self._imports.append((bound, stmt.lineno, getattr(stmt, "end_lineno", stmt.lineno) or stmt.lineno))
            elif isinstance(stmt, ast.ImportFrom):
                if stmt.module == "__future__":
                    continue
                for alias in stmt.names:
                    if alias.name == "*":
                        continue
                    bound = alias.asname or alias.name
                    if bound != "_":
                        self._imports.append((bound, stmt.lineno, getattr(stmt, "end_lineno", stmt.lineno) or stmt.lineno))
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name) and target.id == "__all__":
                        if isinstance(stmt.value, (ast.List, ast.Tuple, ast.Set)):
                            for elt in stmt.value.elts:
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                    self._exported_names.add(elt.value)

        self.generic_visit(node)
        if self.limit_error is not None:
            return

        # QUAL-002: Flag unused top-level imports.
        for bound_name, line_start, line_end in self._imports:
            if bound_name in self._referenced_names or bound_name in self._exported_names:
                continue
            key = ("QUAL-002", line_start)
            if key in self._seen_keys:
                continue
            self._seen_keys.add(key)
            self.findings.append(
                ASTFinding(
                    rule_id="QUAL-002",
                    category="quality",
                    severity="low",
                    confidence=92,
                    title=f"Unused import '{bound_name}'",
                    summary=f"Module-level import '{bound_name}' is never referenced in this file.",
                    line_start=line_start,
                    line_end=line_end,
                    code_snippet=extract_snippet(self.lines, line_start, line_end),
                    why_it_fails=f"'{bound_name}' is imported at module scope but never used in executable code or annotations.",
                    production_impact="Unused imports add dead code, slow module startup slightly, and can mask refactoring leftovers.",
                    suggested_fix_title="Remove unused import",
                    suggested_code=None,
                )
            )

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self._referenced_names.add(node.id)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._inspect_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._inspect_function(node)

    def _inspect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # BUG-001: Mutable default arguments ([], {}, set()).
        all_defaults = list(node.args.defaults) + [
            d for d in node.args.kw_defaults if d is not None
        ]
        for default in all_defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self._add_finding(
                    rule_id="BUG-001",
                    category="bug",
                    severity="high",
                    confidence=99,
                    title=f"Mutable default argument in '{node.name}()'",
                    summary="Mutable default arguments are shared across all calls to the function.",
                    node=default,
                    cwe_id=None,
                    why_it_fails="Python evaluates default argument objects once when the function is defined, not on each call.",
                    production_impact="State appended or mutated in one call leaks into subsequent calls and across concurrent requests.",
                    suggested_fix_title="Default to None and initialize inside function",
                    suggested_code=(
                        f"def {node.name}(..., items: list | None = None):\n"
                        "    if items is None:\n"
                        "        items = []"
                    ),
                )
                break

        # QUAL-001: Oversized function check.
        end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
        fn_length = end_line - node.lineno + 1
        if fn_length > self.config.max_function_lines:
            self._add_finding(
                rule_id="QUAL-001",
                category="quality",
                severity="low",
                confidence=95,
                title=f"Function '{node.name}' is {fn_length} lines long",
                summary=f"Function length ({fn_length} lines) exceeds the {self.config.max_function_lines}-line maintainability threshold.",
                node=node,
                why_it_fails="Long functions often combine multiple responsibilities and become harder to unit test.",
                production_impact="Increases cognitive load and defect risk during future changes.",
                suggested_fix_title="Extract cohesive helper functions",
            )

        self._dynamic_sql_vars.append({})
        prev_control_depth = self._control_depth
        self._control_depth = 0
        try:
            self.generic_visit(node)
        finally:
            self._control_depth = prev_control_depth
            self._dynamic_sql_vars.pop()

    def visit_Assign(self, node: ast.Assign) -> None:
        # Track simple local dynamic string assignments for SEC-001.
        is_dynamic = _is_dynamic_string_expr(node.value)
        if not is_dynamic and isinstance(node.value, ast.Call):
            _, fn = _get_call_parts(node.value)
            if fn == "text" and node.value.args and self._is_dynamic_or_tracked_sql(node.value.args[0]):
                is_dynamic = True

        for target in node.targets:
            if isinstance(target, ast.Name):
                self._mark_dynamic_var(target.id, is_dynamic)
                self._check_hardcoded_secret(target.id, node.value, node)

        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if isinstance(node.target, ast.Name) and node.value is not None:
            self._mark_dynamic_var(node.target.id, _is_dynamic_string_expr(node.value))
            self._check_hardcoded_secret(node.target.id, node.value, node)
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if isinstance(node.target, ast.Name) and isinstance(node.op, ast.Add):
            # e.g., sql += user_filter
            if not (isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                self._mark_dynamic_var(node.target.id, True)
        self.generic_visit(node)

    def _check_hardcoded_secret(self, var_name: str, value: ast.AST, node: ast.AST) -> None:
        if (
            _SECRET_VAR_RE.search(var_name)
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
            and len(value.value.strip()) >= 6
        ):
            self._add_finding(
                rule_id="SEC-004",
                category="security",
                severity="high",
                confidence=90,
                title=f"Hardcoded secret assigned to '{var_name}'",
                summary=f"Credential-like variable '{var_name}' is assigned a hardcoded string literal.",
                node=node,
                cwe_id="CWE-798",
                why_it_fails="Storing secrets directly in source code exposes credentials to anyone with repository or artifact access.",
                production_impact="Leaked secrets can enable unauthorized API, database, or token-forging access.",
                suggested_fix_title="Load secret from environment variables",
                suggested_code=f'{var_name} = os.environ["{var_name.upper()}"]',
            )

    def visit_For(self, node: ast.For) -> None:
        self._visit_loop_and_nesting(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self._visit_loop_and_nesting(node)

    def visit_While(self, node: ast.While) -> None:
        self._visit_nesting_node(node)

    def visit_If(self, node: ast.If) -> None:
        self._visit_nesting_node(node)

    def visit_With(self, node: ast.With) -> None:
        self._visit_nesting_node(node)

    def visit_Try(self, node: ast.Try) -> None:
        self._visit_nesting_node(node)

    def _visit_loop_and_nesting(self, node: ast.For | ast.AsyncFor) -> None:
        self._loop_depth += 1
        try:
            self._visit_nesting_node(node)
        finally:
            self._loop_depth -= 1

    def _visit_nesting_node(self, node: ast.AST) -> None:
        self._control_depth += 1
        try:
            if self._control_depth == self.config.max_nesting_depth + 1:
                self._add_finding(
                    rule_id="QUAL-001",
                    category="quality",
                    severity="low",
                    confidence=90,
                    title=f"Deep control-flow nesting (depth {self._control_depth})",
                    summary=f"Control-flow nesting exceeds {self.config.max_nesting_depth} levels.",
                    node=node,
                    why_it_fails="Deeply nested conditionals and loops obscure control flow and error paths.",
                    production_impact="Makes edge cases easy to miss during code review and maintenance.",
                    suggested_fix_title="Use early returns or extract helper functions",
                )
            self.generic_visit(node)
        finally:
            self._control_depth -= 1

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        is_bare = node.type is None
        is_silent_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
        if is_bare or is_silent_pass:
            title = "Bare 'except:' clause" if is_bare else "Silent exception suppression ('except ...: pass')"
            self._add_finding(
                rule_id="BUG-002",
                category="bug",
                severity="medium",
                confidence=95,
                title=title,
                summary="Swallowing broad or unspecified exceptions hides failures and interrupts debugging.",
                node=node,
                why_it_fails=(
                    "A bare except catches SystemExit and KeyboardInterrupt as well as bugs, "
                    "while 'pass' discards error context completely."
                ),
                production_impact="Failures go unnoticed and leave state partially updated without logs.",
                suggested_fix_title="Catch specific exceptions and log or re-raise",
                suggested_code=(
                    "except ValueError as exc:\n"
                    "    logger.warning('Invalid input: %s', exc)\n"
                    "    raise"
                ),
            )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        for op, comparator in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comparator, ast.Constant):
                if comparator.value is None or isinstance(comparator.value, bool):
                    op_str = "==" if isinstance(op, ast.Eq) else "!="
                    fix_op = "is" if isinstance(op, ast.Eq) else "is not"
                    self._add_finding(
                        rule_id="BUG-003",
                        category="bug",
                        severity="medium",
                        confidence=95,
                        title=f"Use '{fix_op}' instead of '{op_str}' when comparing to {comparator.value}",
                        summary=f"Singleton comparison using '{op_str} {comparator.value}' violates PEP 8 and can fail with custom __eq__.",
                        node=node,
                        why_it_fails="Objects can override __eq__, whereas identity comparison ('is' / 'is not') checks singleton identity directly.",
                        production_impact="Unexpected truthiness or equality behavior with custom classes or ORM proxies.",
                        suggested_fix_title=f"Replace '{op_str}' with '{fix_op}'",
                    )
                    break
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        receiver, func_name = _get_call_parts(node)

        # SEC-001: Dynamic SQL in execute(...) or sqlalchemy.text(...).
        if func_name in _SQL_EXECUTE_METHODS or func_name == "text":
            if node.args and self._is_dynamic_or_tracked_sql(node.args[0]):
                self._add_finding(
                    rule_id="SEC-001",
                    category="security",
                    severity="critical",
                    confidence=95,
                    title="Potential SQL injection via dynamically constructed query",
                    summary="Dynamic string interpolation or concatenation is passed into a SQL execution API.",
                    node=node,
                    cwe_id="CWE-89",
                    why_it_fails=(
                        "Interpolating or concatenating values into a SQL string allows input characters to alter SQL syntax. "
                        "(Note: detected via single-scope AST expression/local-variable tracking; not full cross-file taint analysis.)"
                    ),
                    production_impact="If untrusted input reaches this query, attackers may read, modify, or delete database records.",
                    suggested_fix_title="Use parameterized query binding",
                    suggested_code='stmt = text("SELECT * FROM table WHERE id = :id")\nresult = db.execute(stmt, {"id": item_id})',
                )

        # SEC-002: OS command execution with shell=True or os.system/os.popen.
        if (receiver == "os" and func_name in {"system", "popen"}) or (
            (receiver == "subprocess" or func_name in _SUBPROCESS_FUNCS)
            and func_name in _SUBPROCESS_FUNCS
            and _is_bool_constant(_keyword_arg(node, "shell"), True)
        ):
            self._add_finding(
                rule_id="SEC-002",
                category="security",
                severity="critical",
                confidence=92,
                title=f"Risky shell command execution via '{func_name}'",
                summary="Invoking a system shell increases command-injection risk if arguments are user-influenced (risky pattern; exploitability depends on input provenance).",
                node=node,
                cwe_id="CWE-78",
                why_it_fails="Running commands through a shell interprets metacharacters (;, |, &&, $()).",
                production_impact="If untrusted input reaches the command string, arbitrary OS commands may be executed.",
                suggested_fix_title="Use subprocess.run with an argument list and shell=False",
                suggested_code='subprocess.run(["ls", target_dir], shell=False, check=True)',
            )

        # SEC-003: Risky dynamic execution or unsafe deserialization.
        if receiver is None and func_name in {"eval", "exec"}:
            self._add_finding(
                rule_id="SEC-003",
                category="security",
                severity="critical",
                confidence=90,
                title=f"Risky dynamic code execution via '{func_name}()'",
                summary=f"Calling '{func_name}()' is a risky pattern; exploitability depends on whether untrusted input can reach it.",
                node=node,
                cwe_id="CWE-94",
                why_it_fails=f"'{func_name}()' evaluates arbitrary Python code strings at runtime.",
                production_impact="If untrusted data reaches this call, attackers gain full code execution inside the application process.",
                suggested_fix_title="Use ast.literal_eval or explicit dispatch instead",
                suggested_code="value = ast.literal_eval(raw_input)",
            )
        elif receiver == "pickle" and func_name in {"load", "loads"}:
            self._add_finding(
                rule_id="SEC-003",
                category="security",
                severity="critical",
                confidence=90,
                title=f"Risky pickle deserialization via 'pickle.{func_name}()'",
                summary="Deserializing pickle payloads is a risky pattern and unsafe for untrusted data (not proof of exploitability unless data is untrusted).",
                node=node,
                cwe_id="CWE-502",
                why_it_fails="Python's pickle format can execute arbitrary callables during unpickling.",
                production_impact="Unpickling untrusted bytes enables Remote Code Execution.",
                suggested_fix_title="Use JSON or Pydantic validation for untrusted payloads",
                suggested_code="data = json.loads(raw_payload)",
            )
        elif receiver == "yaml" and func_name == "load":
            loader = _keyword_arg(node, "Loader")
            loader_name = loader.attr if isinstance(loader, ast.Attribute) else (loader.id if isinstance(loader, ast.Name) else "")
            if loader_name not in {"SafeLoader", "CSafeLoader"}:
                self._add_finding(
                    rule_id="SEC-003",
                    category="security",
                    severity="critical",
                    confidence=90,
                    title="Unsafe PyYAML 'yaml.load()' without SafeLoader",
                    summary="Calling yaml.load() without SafeLoader is a risky deserialization pattern.",
                    node=node,
                    cwe_id="CWE-502",
                    why_it_fails="Default or FullLoader YAML tags can instantiate arbitrary Python objects.",
                    production_impact="Untrusted YAML input can trigger arbitrary code execution.",
                    suggested_fix_title="Use yaml.safe_load()",
                    suggested_code="config = yaml.safe_load(raw_yaml)",
                )

        # SEC-005: Weak hash or insecure JWT 'none' algorithm.
        if receiver == "hashlib" and func_name in _WEAK_HASH_FUNCS:
            if not _is_bool_constant(_keyword_arg(node, "usedforsecurity"), False):
                self._add_finding(
                    rule_id="SEC-005",
                    category="security",
                    severity="medium",
                    confidence=88,
                    title=f"Weak cryptographic hash 'hashlib.{func_name}()'",
                    summary=f"{func_name.upper()} is cryptographically broken for passwords, tokens, and integrity verification.",
                    node=node,
                    cwe_id="CWE-327",
                    why_it_fails=f"{func_name.upper()} is vulnerable to practical collision attacks.",
                    production_impact="Weakens signature/token integrity if used in security-sensitive contexts.",
                    suggested_fix_title="Use SHA-256 (or Argon2/bcrypt for passwords)",
                    suggested_code="digest = hashlib.sha256(payload).hexdigest()",
                )
        elif receiver == "jwt" and func_name == "decode":
            alg_node = _keyword_arg(node, "algorithms")
            if isinstance(alg_node, ast.List):
                for elt in alg_node.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str) and elt.value.lower() == "none":
                        self._add_finding(
                            rule_id="SEC-005",
                            category="security",
                            severity="critical",
                            confidence=98,
                            title='JWT decode accepts insecure "none" algorithm',
                            summary='Allowing "none" in jwt.decode() permits unsigned forged tokens.',
                            node=node,
                            cwe_id="CWE-327",
                            why_it_fails='The JWT "none" algorithm skips signature verification entirely.',
                            production_impact="Attackers can forge arbitrary claims (e.g., admin user IDs) without knowing the signing key.",
                            suggested_fix_title="Restrict algorithms to explicit verified algorithms",
                            suggested_code='payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])',
                        )
                        break

        # PERF-001: DB or HTTP I/O inside loops (potential N+1 / sequential latency).
        if self._loop_depth > 0:
            is_db_loop_call = func_name in {"execute", "query"}
            is_http_loop_call = receiver in {"requests", "httpx"} and func_name in _HTTP_METHODS
            if is_db_loop_call or is_http_loop_call:
                self._add_finding(
                    rule_id="PERF-001",
                    category="performance",
                    severity="high",
                    confidence=85,
                    title=f"I/O call '{func_name}()' inside loop (potential N+1 pattern)",
                    summary=f"Executing '{func_name}()' on every loop iteration degrades latency as collection size grows.",
                    node=node,
                    why_it_fails="Repeated round-trips inside a loop multiply database or network overhead linearly with item count.",
                    production_impact="Causes request timeouts and connection pool exhaustion under larger payloads.",
                    suggested_fix_title="Batch queries or fetch concurrently outside the loop",
                )

        self.generic_visit(node)


def analyze_python_source(
    source: str,
    file_path: str = "<snippet.py>",
    config: ASTAnalyzerConfig | None = None,
) -> FileAnalysisResult:
    """Parse and statically inspect a Python source string without executing it."""
    cfg = config or ASTAnalyzerConfig()
    loc = count_loc(source)

    byte_size = len(source.encode("utf-8", errors="replace"))
    if byte_size > cfg.max_file_bytes:
        return FileAnalysisResult(
            file_path=file_path,
            loc=loc,
            parse_error=f"Skipped: file size ({byte_size} bytes) exceeds limit ({cfg.max_file_bytes} bytes).",
        )

    lines = source.splitlines()
    if len(lines) > cfg.max_lines:
        return FileAnalysisResult(
            file_path=file_path,
            loc=loc,
            parse_error=f"Skipped: line count ({len(lines)}) exceeds limit ({cfg.max_lines}).",
        )

    try:
        tree = ast.parse(source, filename=file_path)
    except (SyntaxError, RecursionError, MemoryError, ValueError) as exc:
        return FileAnalysisResult(
            file_path=file_path,
            loc=loc,
            parse_error=f"{type(exc).__name__}: {exc}",
        )

    visitor = _RuleVisitor(lines=lines, config=cfg)
    visitor.visit(tree)

    return FileAnalysisResult(
        file_path=file_path,
        loc=loc,
        findings=visitor.findings,
        parse_error=visitor.limit_error,
        ast_node_count=visitor.node_count,
    )
