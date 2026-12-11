"""Tree-sitter JavaScript/JSX/TypeScript/TSX syntax adapter. No runtime or eval."""

import tree_sitter_javascript
import tree_sitter_typescript
from tree_sitter import Language, Parser

from smartregression.core.explorer.parsing import CallFact, ImportFact, ParsedFile, SymbolFact

_JS_LANG = Language(tree_sitter_javascript.language())
_TS_LANG = Language(tree_sitter_typescript.language_typescript())
_TSX_LANG = Language(tree_sitter_typescript.language_tsx())

_DECLARATION_TYPES = frozenset(
    {
        "function_declaration",
        "class_declaration",
        "abstract_class_declaration",
        "method_definition",
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
    }
)
_TYPE_SYMBOL_TYPES = frozenset(
    {
        "class_declaration",
        "abstract_class_declaration",
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
    }
)
_TYPE_REF_PARENTS = frozenset(
    {
        "type_annotation",
        "generic_type",
        "type_arguments",
        "extends_clause",
        "implements_clause",
        "as_expression",
        "satisfies_expression",
        "union_type",
        "intersection_type",
        "array_type",
        "readonly_type",
        "tuple_type",
    }
)


def _language_for_path(path: str) -> Language:
    lower = path.casefold()
    if lower.endswith(".tsx"):
        return _TSX_LANG
    if lower.endswith(".ts"):
        return _TS_LANG
    return _JS_LANG


def parse_javascript(source: str, path: str = "") -> ParsedFile:
    raw = source.encode("utf-8")
    if len(raw) > 256000:
        raise ValueError("source_limit")
    parser = Parser(_language_for_path(path))
    tree = parser.parse(raw)
    result = ParsedFile(syntax_error=tree.root_node.has_error)

    def text(node):
        return raw[node.start_byte : node.end_byte].decode("utf-8") if node else ""

    def literal(node):
        if node is None or node.type != "string":
            return None
        content = text(node)
        if len(content) < 2 or "\\" in content[1:-1]:
            return None
        return content[1:-1]

    def collect_param_identifiers(part, shadow: set[str]):
        if part.type == "type_annotation":
            return
        if part.type in {"identifier", "shorthand_property_identifier_pattern"}:
            shadow.add(text(part))
            return
        for child in part.named_children:
            collect_param_identifiers(child, shadow)

    def walk(node, scope=None, in_class=False):
        line = node.start_point.row + 1
        next_scope = scope
        if node.type in _DECLARATION_TYPES:
            name_node = node.child_by_field_name("name")
            name = text(name_node)
            if name:
                qualified = (scope + "." if scope else "") + name
                kind = (
                    "class"
                    if node.type in _TYPE_SYMBOL_TYPES
                    else "method"
                    if node.type == "method_definition"
                    else "function"
                )
                result.symbols.append(SymbolFact(qualified, kind, line, node.end_point.row + 1))
                next_scope = qualified
                parameters = node.child_by_field_name("parameters")
                shadow: set[str] = set()
                if parameters:
                    collect_param_identifiers(parameters, shadow)
                body = node.child_by_field_name("body")

                def local_bindings(part):
                    if part.type in {
                        "function_declaration",
                        "function_expression",
                        "arrow_function",
                        "class_declaration",
                        "abstract_class_declaration",
                    }:
                        return
                    if part.type == "variable_declarator":
                        vname = part.child_by_field_name("name")
                        if vname:
                            collect_param_identifiers(vname, shadow)
                    for child in part.named_children:
                        local_bindings(child)

                if body:
                    local_bindings(body)
                result.shadowed[qualified] = shadow
                if node.parent and node.parent.type == "export_statement":
                    head_words = text(node.parent).split()[:2]
                    result.exports["default" if "default" in head_words else name] = qualified
        if node.type == "public_field_definition" and in_class:
            field_name = text(node.child_by_field_name("name"))
            field_value = node.child_by_field_name("value")
            if (
                field_name
                and field_value
                and field_value.type in {"arrow_function", "function_expression"}
            ):
                qualified = (scope + "." if scope else "") + field_name
                result.symbols.append(SymbolFact(qualified, "method", line, node.end_point.row + 1))
                next_scope = qualified
        if node.type in {"arrow_function", "function_expression"}:
            named_parent = node.parent and node.parent.type in {
                "variable_declarator",
                "assignment_expression",
                "public_field_definition",
            }
            next_scope = scope if named_parent else (scope or "") + f".$anonymous{line}"
            shadow = set()
            argument_node = node.child_by_field_name("parameters") or node.child_by_field_name(
                "parameter"
            )
            if argument_node:
                collect_param_identifiers(argument_node, shadow)
            result.shadowed[next_scope or ""] = shadow
        if node.type == "variable_declarator":
            name_node = node.child_by_field_name("name")
            name = text(name_node)
            value = node.child_by_field_name("value")
            if (
                value
                and value.type in {"arrow_function", "function_expression"}
                and name_node
                and name_node.type == "identifier"
            ):
                qualified = (scope + "." if scope else "") + name
                result.symbols.append(
                    SymbolFact(qualified, "function", line, node.end_point.row + 1)
                )
                next_scope = qualified
                if (
                    node.parent
                    and node.parent.parent
                    and node.parent.parent.type == "export_statement"
                ):
                    result.exports[name] = qualified
            if (
                value
                and value.type == "call_expression"
                and text(value.child_by_field_name("function")) == "require"
            ):
                args = value.child_by_field_name("arguments")
                reference = (
                    literal(args.named_children[0])
                    if args and len(args.named_children) == 1
                    else None
                )
                if reference:
                    if name_node and name_node.type == "identifier":
                        bindings = ((name, "*"),)
                    elif name_node:
                        bindings = tuple(
                            (text(c), text(c))
                            for c in name_node.named_children
                            if c.type == "shorthand_property_identifier_pattern"
                        )
                    else:
                        bindings = ()
                    result.imports.append(ImportFact(reference, line, bindings))
                else:
                    result.issues.append(("dynamic_require", line))
        if node.type in {"import_statement", "export_statement"}:
            reference = literal(node.child_by_field_name("source"))
            if reference:
                bindings: list[tuple[str, str]] = []

                def collect(part):
                    if part.type in {"import_specifier", "export_specifier"}:
                        name = text(part.child_by_field_name("name"))
                        alias = text(part.child_by_field_name("alias")) or name
                        if name:
                            bindings.append((alias, name))
                            if part.type == "export_specifier":
                                result.exports[alias] = name
                        return
                    if part.type == "namespace_import":
                        names = [c for c in part.named_children if c.type == "identifier"]
                        if names:
                            bindings.append((text(names[-1]), "*"))
                        return
                    if (
                        part.type == "identifier"
                        and part.parent
                        and part.parent.type == "import_clause"
                    ):
                        bindings.append((text(part), "default"))
                        return
                    for child in part.named_children:
                        collect(child)

                collect(node)
                if not bindings and node.type == "export_statement" and "*" in text(node):
                    bindings.append(("*", "*"))
                result.imports.append(ImportFact(reference, line, tuple(bindings)))
        if node.type == "export_statement" and node.child_by_field_name("source") is None:
            for clause in node.named_children:
                if clause.type == "export_clause":
                    for spec in clause.named_children:
                        name = text(spec.child_by_field_name("name"))
                        alias = text(spec.child_by_field_name("alias")) or name
                        if name:
                            result.exports[alias] = name
                elif clause.type == "identifier" and "default" in text(node).split()[:2]:
                    result.exports["default"] = text(clause)
        if node.type == "assignment_expression":
            left = text(node.child_by_field_name("left"))
            right = node.child_by_field_name("right")
            if left.startswith(("exports.", "module.exports.")):
                exported = left.split(".")[-1]
                if right and right.type == "identifier":
                    result.exports[exported] = text(right)
                elif right and right.type in {"function_expression", "arrow_function"}:
                    result.symbols.append(
                        SymbolFact(exported, "function", line, node.end_point.row + 1)
                    )
                    result.exports[exported] = exported
                    next_scope = exported
            elif left == "module.exports" and right and right.type == "object":
                for member in right.named_children:
                    if member.type == "shorthand_property_identifier":
                        result.exports[text(member)] = text(member)
                    elif member.type == "pair":
                        key = member.child_by_field_name("key")
                        value = member.child_by_field_name("value")
                        if key and value and value.type == "identifier":
                            result.exports[text(key)] = text(value)
        if node.type == "call_expression":
            function = node.child_by_field_name("function")
            expression = text(function)
            if expression not in {"require", "import"}:
                if function and (
                    function.type == "identifier"
                    or function.type == "member_expression"
                    and function.child_by_field_name("property")
                    and function.child_by_field_name("property").type == "property_identifier"
                ):
                    result.calls.append(CallFact(scope, expression, line))
                else:
                    result.issues.append(("dynamic_call", line))
            elif expression == "import":
                result.issues.append(("dynamic_import", line))
        # React JSX/TSX component usage (<OrderSummary /> or <Cart.Item />) -> symbol CallFact.
        if node.type in {"jsx_opening_element", "jsx_self_closing_element"}:
            tag_node = node.child_by_field_name("name")
            tag_text = text(tag_node)
            if tag_text and (tag_text[0].isupper() or "." in tag_text):
                result.calls.append(CallFact(scope, tag_text, line))
        # TypeScript type references (: OrderDto, implements ICart, <Order[]>) -> symbol CallFact.
        if (
            node.type == "type_identifier"
            and node.parent
            and node.parent.type in _TYPE_REF_PARENTS
        ):
            type_name = text(node)
            if type_name:
                result.calls.append(CallFact(scope, type_name, line))
        if node.type == "ERROR":
            result.issues.append(("unsupported_syntax", line))
        is_class_node = node.type in {"class_declaration", "abstract_class_declaration"}
        for child in node.named_children:
            walk(child, next_scope, is_class_node)

    walk(tree.root_node)
    if result.syntax_error:
        result.issues.append(("javascript_parse_error", 1))
    return result
