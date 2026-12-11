"""Regression tests for Explorer AST, resolver, impact, and diff support on JSX/TS/TSX."""

from __future__ import annotations

from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.core.explorer.change_details import summarize_file_change
from smartregression.core.explorer.graph import build_graph, impact, resolve
from smartregression.core.explorer.impact_explanations import build_impact_explanations
from smartregression.core.explorer.web_index import candidate_path, parse_record

REPO_ID = "github-ts-demo"
COMMIT = "b" * 40


def test_typescript_parser_extracts_interfaces_types_enums_classes_and_imports():
    source = """
import type { OrderItem } from './order.types';
import { TaxService } from './tax.service.js';
export * from './constants';

export interface CheckoutDto {
  items: OrderItem[];
}

export type CheckoutResult = { total: number };

export enum CheckoutStatus {
  PENDING = 'PENDING',
  PAID = 'PAID',
}

@Injectable()
export class CheckoutService {
  constructor(private readonly tax: TaxService) {}

  calculateTotal(dto: CheckoutDto): CheckoutResult {
    const t = this.tax.compute(dto.items);
    return { total: t };
  }
}
"""
    parsed = parse_javascript(source, "src/checkout/checkout.service.ts")
    assert not parsed.syntax_error
    sym_names = {s.name for s in parsed.symbols}
    assert "CheckoutDto" in sym_names
    assert "CheckoutResult" in sym_names
    assert "CheckoutStatus" in sym_names
    assert "CheckoutService" in sym_names
    assert "CheckoutService.calculateTotal" in sym_names
    refs = {imp.reference for imp in parsed.imports}
    assert {"./order.types", "./tax.service.js", "./constants"} <= refs
    call_exprs = {c.expression for c in parsed.calls}
    assert "CheckoutDto" in call_exprs
    assert "OrderItem" in call_exprs


def test_jsx_and_tsx_parser_tracks_react_components_without_unsupported_syntax():
    tsx_source = """
import React from 'react';
import { PriceTag } from '@/components/PriceTag';

export function CartPage({ amount }: { amount: number }) {
  return (
    <div className="cart">
      <PriceTag value={amount} />
    </div>
  );
}
"""
    parsed_tsx = parse_javascript(tsx_source, "src/pages/CartPage.tsx")
    assert not parsed_tsx.syntax_error
    assert not any(reason == "unsupported_syntax" for reason, _ in parsed_tsx.issues)
    assert any(s.name == "CartPage" for s in parsed_tsx.symbols)
    call_exprs = {c.expression for c in parsed_tsx.calls}
    assert "PriceTag" in call_exprs
    assert "div" not in call_exprs

    jsx_source = """
import { Badge } from './Badge';
export const Header = () => <header><Badge label="New" /></header>;
"""
    parsed_jsx = parse_javascript(jsx_source, "src/Header.jsx")
    assert not parsed_jsx.syntax_error
    assert not any(reason == "unsupported_syntax" for reason, _ in parsed_jsx.issues)
    assert any(s.name == "Header" for s in parsed_jsx.symbols)
    assert any(c.expression == "Badge" for c in parsed_jsx.calls)


def test_resolver_handles_ts_tsx_jsx_esm_js_extension_and_at_alias():
    files = {
        "src/checkout/checkout.service.ts",
        "src/checkout/checkout.controller.ts",
        "src/checkout/index.ts",
        "src/web/src/components/PriceTag.tsx",
        "src/web/src/pages/CartPage.tsx",
        "src/web/src/legacy/Banner.jsx",
    }
    assert (
        resolve("src/checkout/checkout.controller.ts", "./checkout.service", files)
        == "src/checkout/checkout.service.ts"
    )
    assert (
        resolve("src/checkout/checkout.controller.ts", "./checkout.service.js", files)
        == "src/checkout/checkout.service.ts"
    )
    assert (
        resolve("src/web/src/pages/CartPage.tsx", "@/components/PriceTag", files)
        == "src/web/src/components/PriceTag.tsx"
    )
    assert (
        resolve("src/web/src/pages/CartPage.tsx", "../legacy/Banner", files)
        == "src/web/src/legacy/Banner.jsx"
    )
    assert candidate_path("src/checkout/checkout.service.ts")
    assert candidate_path("src/web/src/components/PriceTag.tsx")
    assert candidate_path("src/web/src/legacy/Banner.jsx")


def test_end_to_end_ts_and_tsx_change_impact_and_non_ast_text_diff():
    old_service = """
export function computeTotal(price: number): number {
  return price;
}
"""
    new_service = """
export function computeTotal(price: number): number {
  return price * 1.1;
}
"""
    sources = {
        "src/checkout/checkout.service.ts": new_service,
        "src/checkout/checkout.controller.ts": (
            "import { computeTotal } from './checkout.service';\n"
            "export function handleCheckout(p: number) { return computeTotal(p); }\n"
        ),
        "src/checkout/checkout.service.spec.ts": (
            "import { computeTotal } from './checkout.service';\n"
            "export function testCompute() { return computeTotal(10); }\n"
        ),
        "src/web/src/components/PriceTag.tsx": (
            "export function PriceTag({ v }: { v: number }) { return <span>{v}</span>; }\n"
        ),
        "src/web/src/pages/CartPage.tsx": (
            "import { PriceTag } from '@/components/PriceTag';\n"
            "export function CartPage() { return <PriceTag v={5} />; }\n"
        ),
    }
    graph = build_graph(REPO_ID, COMMIT, sources, parse_javascript)
    assert "src/checkout/checkout.service.ts" in graph.coverage.analyzed_files
    assert "src/web/src/pages/CartPage.tsx" in graph.coverage.analyzed_files

    imp = impact(graph, {"src/checkout/checkout.service.ts"})
    assert "src/checkout/checkout.controller.ts" in imp.direct
    assert "src/checkout/checkout.service.spec.ts" in imp.direct

    ui_imp = impact(graph, {"src/web/src/components/PriceTag.tsx"})
    assert "src/web/src/pages/CartPage.tsx" in ui_imp.direct

    details = summarize_file_change(
        "src/checkout/checkout.service.ts",
        "modified",
        old_service,
        new_service,
        parse_javascript,
    )
    assert any(s.name == "computeTotal" for s in details["changed_symbols"])
    assert any(line.startswith("+") and "1.1" in line for line in details["diff_excerpt"])

    # Verify parse_record works cleanly for .tsx
    rec = parse_record(
        "src/web/src/pages/CartPage.tsx",
        sources["src/web/src/pages/CartPage.tsx"].encode("utf-8"),
        parse_javascript,
    )
    assert rec["reason"] is None and rec["facts"] is not None

    # Verify non-AST text file (e.g. mix.exs / pom.xml) still gets clean unified diff excerpt!
    mix_diff = summarize_file_change(
        "src/flagd-ui/mix.exs",
        "modified",
        '{:phoenix, "~> 1.8.16"}\n',
        '{:phoenix, "~> 1.8.18"}\n',
        parse_javascript,
    )
    assert any("-{:phoenix" in line for line in mix_diff["diff_excerpt"])
    assert any("+{:phoenix" in line for line in mix_diff["diff_excerpt"])

    # Verify impact explanation builder runs cleanly on TS consumers
    from smartregression.contracts.repository_jobs import CommitChange

    commit_changes = [
        CommitChange(
            path="src/checkout/checkout.service.ts",
            change="modified",
            **details,
            direct_dependents=imp.direct,
            direct_impact_count=len(imp.direct),
        )
    ]
    explained, _hubs = build_impact_explanations(
        commit_changes, imp, graph, None, sources, parse_javascript=parse_javascript
    )
    ctrl_detail = next(d for d in explained if d.path == "src/checkout/checkout.controller.ts")
    assert ctrl_detail.impact_strength == "high"
