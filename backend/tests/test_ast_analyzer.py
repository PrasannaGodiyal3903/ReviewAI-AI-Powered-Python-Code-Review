"""Unit tests for the pure Python AST static analyzer."""

from pathlib import Path
import sys

from app.services.ast_analyzer import ASTAnalyzerConfig, analyze_python_source

FIXTURES = Path(__file__).parent / "fixtures"


def test_vulnerable_fixture_detects_expected_rules() -> None:
    source = (FIXTURES / "vulnerable_app.py").read_text(encoding="utf-8")
    result = analyze_python_source(source, file_path="vulnerable_app.py")

    assert result.parse_error is None
    assert result.loc > 0
    rule_ids = {f.rule_id for f in result.findings}

    for expected in {
        "SEC-001",
        "SEC-002",
        "SEC-003",
        "SEC-004",
        "SEC-005",
        "BUG-001",
        "BUG-002",
        "BUG-003",
        "PERF-001",
        "QUAL-002",
    }:
        assert expected in rule_ids, f"Expected {expected} in {rule_ids}"

    # Every finding must carry valid line bounds and authoritative snippet text.
    for finding in result.findings:
        assert finding.source == "ast"
        assert 1 <= finding.line_start <= finding.line_end
        assert finding.code_snippet.strip() != ""


def test_clean_fixture_produces_zero_findings() -> None:
    source = (FIXTURES / "clean_app.py").read_text(encoding="utf-8")
    result = analyze_python_source(source, file_path="clean_app.py")

    assert result.parse_error is None
    assert result.findings == []


def test_sec001_tracks_local_variable_sql_assignments() -> None:
    code = (
        "def find_user(cursor, name):\n"
        "    query = 'SELECT * FROM users WHERE name = '\n"
        "    query += name\n"
        "    cursor.execute(query)\n"
    )
    result = analyze_python_source(code, file_path="repo.py")
    sec001 = [f for f in result.findings if f.rule_id == "SEC-001"]
    assert len(sec001) == 1
    assert sec001[0].line_start == 4
    assert "single-scope" in sec001[0].why_it_fails.lower()


def test_sec001_clears_variable_when_reassigned_to_safe_literal() -> None:
    code = (
        "def find_user(cursor, uid):\n"
        "    query = f'SELECT * FROM users WHERE id = {uid}'\n"
        "    query = 'SELECT * FROM users WHERE id = :id'\n"
        "    cursor.execute(query, {'id': uid})\n"
    )
    result = analyze_python_source(code, file_path="safe_reassign.py")
    assert [f for f in result.findings if f.rule_id == "SEC-001"] == []


def test_sec003_yaml_load_and_risky_pattern_disclaimer() -> None:
    unsafe_code = "import yaml\ndef load_cfg(raw):\n    return yaml.load(raw)\n"
    safe_code = "import yaml\ndef load_cfg(raw):\n    return yaml.load(raw, Loader=yaml.SafeLoader)\n"

    unsafe_res = analyze_python_source(unsafe_code, "unsafe.py")
    safe_res = analyze_python_source(safe_code, "safe.py")

    assert any(f.rule_id == "SEC-003" for f in unsafe_res.findings)
    assert safe_res.findings == []

    eval_res = analyze_python_source("def f(x):\n    return eval(x)\n", "eval_test.py")
    sec003 = [f for f in eval_res.findings if f.rule_id == "SEC-003"]
    assert len(sec003) == 1
    assert "risky pattern" in sec003[0].summary.lower()


def test_qual001_long_function_and_deep_nesting() -> None:
    body = "\n".join("    x += 1" for _ in range(65))
    long_fn = f"def long_handler(x):\n{body}\n    return x\n"
    long_res = analyze_python_source(long_fn, "long.py")
    assert any(f.rule_id == "QUAL-001" for f in long_res.findings)

    nested = (
        "def nested(a, b, c, d, e):\n"
        "    if a:\n"
        "        if b:\n"
        "            if c:\n"
        "                if d:\n"
        "                    if e:\n"
        "                        return 1\n"
        "    return 0\n"
    )
    nest_res = analyze_python_source(nested, "nested.py")
    assert any(f.rule_id == "QUAL-001" and "nesting" in f.title.lower() for f in nest_res.findings)


def test_syntax_error_and_empty_source_handled_gracefully() -> None:
    broken = (FIXTURES / "syntax_error.py").read_text(encoding="utf-8")
    broken_res = analyze_python_source(broken, "syntax_error.py")
    assert broken_res.parse_error is not None
    assert "SyntaxError" in broken_res.parse_error
    assert broken_res.findings == []

    empty_res = analyze_python_source("   \n\n  ", "empty.py")
    assert empty_res.parse_error is None
    assert empty_res.loc == 0
    assert empty_res.findings == []


def test_resource_limits_size_lines_nodes_and_depth() -> None:
    small_cfg = ASTAnalyzerConfig(max_file_bytes=30)
    res_bytes = analyze_python_source("x = 'this string is longer than 30 bytes'\n", "big.py", small_cfg)
    assert res_bytes.parse_error and "file size" in res_bytes.parse_error.lower()

    line_cfg = ASTAnalyzerConfig(max_lines=3)
    res_lines = analyze_python_source("a = 1\nb = 2\nc = 3\nd = 4\n", "many_lines.py", line_cfg)
    assert res_lines.parse_error and "line count" in res_lines.parse_error.lower()

    node_cfg = ASTAnalyzerConfig(max_ast_nodes=5)
    res_nodes = analyze_python_source("a = 1\nb = 2\nc = 3\n", "many_nodes.py", node_cfg)
    assert res_nodes.parse_error and "node limit" in res_nodes.parse_error.lower()

    depth_cfg = ASTAnalyzerConfig(max_ast_depth=5)
    res_depth = analyze_python_source("x = (((((1 + 2) + 3) + 4) + 5) + 6)\n", "deep.py", depth_cfg)
    assert res_depth.parse_error and "depth limit" in res_depth.parse_error.lower()


def test_ast_parse_recursion_error_caught_safely(monkeypatch) -> None:
    def raise_recursion(*_args, **_kwargs):
        raise RecursionError("maximum recursion depth exceeded during compilation")

    monkeypatch.setattr("app.services.ast_analyzer.ast.parse", raise_recursion)
    res = analyze_python_source("x = 1\n", "pathological.py")
    assert res.parse_error is not None
    assert "RecursionError" in res.parse_error
    assert res.findings == []


def test_uploaded_code_is_never_executed(tmp_path: Path) -> None:
    marker = tmp_path / "should_not_exist.txt"
    payload = (
        f"from pathlib import Path\n"
        f"Path(r'{marker}').write_text('pwned')\n"
        f"raise RuntimeError('must not execute')\n"
    )
    res = analyze_python_source(payload, "malicious_top_level.py")
    assert res.parse_error is None
    assert not marker.exists()
    assert "malicious_top_level" not in sys.modules
