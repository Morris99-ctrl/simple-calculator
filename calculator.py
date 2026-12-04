"""Desktop and CLI calculator with a safe AST-based expression evaluator."""

from __future__ import annotations

import argparse
import ast
import math
import operator
import tkinter as tk
from typing import Callable


_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_FUNCTIONS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
}

_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}

_DISPLAY_REPLACEMENTS = (
    ("×", "*"),
    ("÷", "/"),
    ("−", "-"),
    ("^", "**"),
    ("π", "pi"),
    ("√(", "sqrt("),
)


def _normalize_expression(expression: str) -> str:
    normalized = expression.strip()
    for src, dst in _DISPLAY_REPLACEMENTS:
        normalized = normalized.replace(src, dst)
    return normalized


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError(f"Unsupported literal: {node.value!r}")
        return float(node.value)

    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise ValueError(f"Unknown identifier: {node.id}")

    if isinstance(node, ast.UnaryOp):
        op = _UNARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError("Unsupported unary operator")
        return op(_eval_node(node.operand))

    if isinstance(node, ast.BinOp):
        op = _BINARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError("Unsupported binary operator")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        try:
            return op(left, right)
        except ZeroDivisionError as exc:
            raise ValueError("Cannot divide by zero") from exc
        except OverflowError as exc:
            raise ValueError("Result is too large") from exc

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.keywords:
            raise ValueError("Unsupported function call")
        func = _FUNCTIONS.get(node.func.id)
        if func is None:
            raise ValueError(f"Unknown function: {node.func.id}")
        args = [_eval_node(arg) for arg in node.args]
        try:
            return float(func(*args))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid argument for {node.func.id}: {exc}") from exc

    raise ValueError("Unsupported expression")


def evaluate_expression(expression: str) -> float:
    """Safely evaluate an arithmetic expression and return its numeric result."""
    normalized = _normalize_expression(expression)
    if not normalized:
        raise ValueError("Empty expression")
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid syntax") from exc
    result = _eval_node(tree)
    if math.isnan(result) or math.isinf(result):
        raise ValueError("Result is undefined")
    return result


def format_result(value: float) -> str:
    """Format a float cleanly, dropping trailing .0 and minor float noise."""
    if abs(value) == 0.0:
        return "0"
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.12g}"


class CalculatorApp:
    """Modern Tkinter calculator with expression display, keyboard support, and history."""

    BG = "#1e1e2e"
    DISPLAY_BG = "#181825"
    PANEL_BG = "#252536"
    TEXT = "#cdd6f4"
    SUBTEXT = "#a6adc8"
    BTN_NUM = "#313244"
    BTN_NUM_HOVER = "#45475a"
    BTN_FUNC = "#45475a"
    BTN_FUNC_HOVER = "#585b70"
    BTN_OP = "#3b4261"
    BTN_OP_HOVER = "#525c85"
    BTN_EQ = "#89b4fa"
    BTN_EQ_HOVER = "#b4befe"
    BTN_EQ_TEXT = "#11111b"
    BTN_CLEAR = "#f38ba8"
    BTN_CLEAR_HOVER = "#eba0ac"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Calculator")
        self.root.configure(bg=self.BG)
        self.root.minsize(360, 480)
        self.root.geometry("560x520")

        self.expression = ""
        self.just_evaluated = False
        self.history: list[tuple[str, str]] = []

        self.expr_var = tk.StringVar(value="")
        self.display_var = tk.StringVar(value="0")

        self._build_ui()
        self._bind_keys()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=3)
        self.root.columnconfigure(1, weight=2)
        self.root.rowconfigure(0, weight=1)

        main_frame = tk.Frame(self.root, bg=self.BG, padx=14, pady=14)
        main_frame.grid(row=0, column=0, sticky="nsew")
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(1, weight=1)

        # Display
        display_frame = tk.Frame(
            main_frame, bg=self.DISPLAY_BG, padx=14, pady=14, bd=0, highlightthickness=1, highlightbackground="#313244"
        )
        display_frame.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        display_frame.columnconfigure(0, weight=1)

        expr_label = tk.Label(
            display_frame,
            textvariable=self.expr_var,
            bg=self.DISPLAY_BG,
            fg=self.SUBTEXT,
            font=("Segoe UI", 11),
            anchor="e",
        )
        expr_label.grid(row=0, column=0, sticky="ew")

        result_label = tk.Label(
            display_frame,
            textvariable=self.display_var,
            bg=self.DISPLAY_BG,
            fg=self.TEXT,
            font=("Segoe UI Semibold", 26),
            anchor="e",
        )
        result_label.grid(row=1, column=0, sticky="ew", pady=(4, 0))

        # Keypad
        keypad = tk.Frame(main_frame, bg=self.BG)
        keypad.grid(row=1, column=0, sticky="nsew")

        buttons = [
            [("C", "clear"), ("⌫", "backspace"), ("(", "token"), (")", "token"), ("÷", "op")],
            [("7", "num"), ("8", "num"), ("9", "num"), ("×", "op"), ("√", "sqrt")],
            [("4", "num"), ("5", "num"), ("6", "num"), ("−", "op"), ("x²", "square")],
            [("1", "num"), ("2", "num"), ("3", "num"), ("+", "op"), ("%", "op")],
            [("±", "negate"), ("0", "num"), (".", "num"), ("^", "op"), ("=", "eq")],
        ]

        for r, row in enumerate(buttons):
            keypad.rowconfigure(r, weight=1)
            for c, (label, kind) in enumerate(row):
                keypad.columnconfigure(c, weight=1)
                self._make_button(keypad, label, kind).grid(
                    row=r, column=c, sticky="nsew", padx=3, pady=3
                )

        # History sidebar
        history_frame = tk.Frame(self.root, bg=self.PANEL_BG, padx=12, pady=14)
        history_frame.grid(row=0, column=1, sticky="nsew", padx=(0, 14), pady=14)
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(1, weight=1)

        header = tk.Frame(history_frame, bg=self.PANEL_BG)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="History",
            bg=self.PANEL_BG,
            fg=self.TEXT,
            font=("Segoe UI Semibold", 12),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        clear_hist_btn = tk.Button(
            header,
            text="Clear",
            command=self._clear_history,
            bg=self.BTN_FUNC,
            fg=self.TEXT,
            activebackground=self.BTN_FUNC_HOVER,
            activeforeground=self.TEXT,
            bd=0,
            padx=8,
            pady=2,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        clear_hist_btn.grid(row=0, column=1, sticky="e")

        self.history_list = tk.Listbox(
            history_frame,
            bg=self.DISPLAY_BG,
            fg=self.TEXT,
            selectbackground=self.BTN_OP,
            selectforeground=self.TEXT,
            bd=0,
            highlightthickness=0,
            font=("Consolas", 10),
        )
        self.history_list.grid(row=1, column=0, sticky="nsew")
        self.history_list.bind("<Double-Button-1>", self._recall_history)

        tk.Label(
            history_frame,
            text="Double-click an entry to reuse",
            bg=self.PANEL_BG,
            fg=self.SUBTEXT,
            font=("Segoe UI", 8),
            anchor="w",
        ).grid(row=2, column=0, sticky="ew", pady=(6, 0))

    def _make_button(self, parent: tk.Frame, label: str, kind: str) -> tk.Button:
        style_map = {
            "num": (self.BTN_NUM, self.BTN_NUM_HOVER, self.TEXT),
            "op": (self.BTN_OP, self.BTN_OP_HOVER, self.TEXT),
            "eq": (self.BTN_EQ, self.BTN_EQ_HOVER, self.BTN_EQ_TEXT),
            "clear": (self.BTN_CLEAR, self.BTN_CLEAR_HOVER, self.BTN_EQ_TEXT),
        }
        bg, hover_bg, fg = style_map.get(
            kind, (self.BTN_FUNC, self.BTN_FUNC_HOVER, self.TEXT)
        )

        btn = tk.Button(
            parent,
            text=label,
            command=lambda l=label, k=kind: self._on_button(l, k),
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            bd=0,
            font=("Segoe UI Semibold", 13),
            cursor="hand2",
        )
        btn.bind("<Enter>", lambda _e, b=btn, c=hover_bg: b.configure(bg=c))
        btn.bind("<Leave>", lambda _e, b=btn, c=bg: b.configure(bg=c))
        return btn

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<Return>", lambda _e: self._evaluate())
        self.root.bind("<KP_Enter>", lambda _e: self._evaluate())
        self.root.bind("<BackSpace>", lambda _e: self._backspace())
        self.root.bind("<Escape>", lambda _e: self._clear())
        self.root.bind("<Delete>", lambda _e: self._clear())

    def _on_key(self, event: tk.Event) -> None:
        char = event.char
        if not char:
            return
        mapping = {"*": "×", "/": "÷", "-": "−"}
        if char in "0123456789.()+%^":
            kind = "num" if char in "0123456789." else ("op" if char in "+%^" else "token")
            self._on_button(char, kind)
        elif char in mapping:
            self._on_button(mapping[char], "op")
        elif char == "=":
            self._evaluate()

    def _on_button(self, label: str, kind: str) -> None:
        if kind == "clear":
            self._clear()
        elif kind == "backspace":
            self._backspace()
        elif kind == "eq":
            self._evaluate()
        elif kind == "negate":
            self._negate()
        elif kind == "sqrt":
            self._append_token("√(", reset_on_eval=True)
        elif kind == "square":
            if self.expression:
                self.expression = f"({self.expression})^2"
                self.just_evaluated = False
                self._refresh_display()
        elif kind == "op":
            self.just_evaluated = False
            self.expression += label
            self._refresh_display()
        else:
            self._append_token(label, reset_on_eval=True)

    def _append_token(self, token: str, reset_on_eval: bool = False) -> None:
        if self.just_evaluated and reset_on_eval:
            self.expression = ""
            self.expr_var.set("")
        self.just_evaluated = False
        self.expression += token
        self._refresh_display()

    def _clear(self) -> None:
        self.expression = ""
        self.just_evaluated = False
        self.expr_var.set("")
        self.display_var.set("0")

    def _backspace(self) -> None:
        if self.just_evaluated:
            self._clear()
            return
        self.expression = self.expression[:-1]
        self._refresh_display()

    def _negate(self) -> None:
        if not self.expression:
            return
        if self.expression.startswith("−"):
            self.expression = self.expression[1:]
        else:
            self.expression = f"−({self.expression})" if any(
                op in self.expression for op in ("+", "−", "×", "÷", "^")
            ) else f"−{self.expression}"
        self.just_evaluated = False
        self._refresh_display()

    def _evaluate(self) -> None:
        if not self.expression:
            return
        expr_text = self.expression
        try:
            result = evaluate_expression(expr_text)
        except ValueError as exc:
            self.expr_var.set(expr_text)
            self.display_var.set(f"Error: {exc}")
            self.just_evaluated = True
            return

        formatted = format_result(result)
        self.expr_var.set(f"{expr_text} =")
        self.display_var.set(formatted)
        self.expression = formatted
        self.just_evaluated = True

        self.history.insert(0, (expr_text, formatted))
        self.history_list.insert(0, f"{expr_text} = {formatted}")

    def _refresh_display(self) -> None:
        self.display_var.set(self.expression or "0")

    def _clear_history(self) -> None:
        self.history.clear()
        self.history_list.delete(0, tk.END)

    def _recall_history(self, _event: tk.Event) -> None:
        selection = self.history_list.curselection()
        if not selection:
            return
        idx = selection[0]
        expr_text, result_text = self.history[idx]
        self.expr_var.set(f"{expr_text} =")
        self.expression = result_text
        self.just_evaluated = False
        self._refresh_display()


def run_cli() -> None:
    """Run an interactive CLI expression calculator."""
    print("Calculator CLI (type 'history', 'clear', or 'quit')")
    history: list[str] = []
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue
        cmd = raw.lower()
        if cmd in {"quit", "exit", "q"}:
            break
        if cmd == "history":
            for item in history:
                print(" ", item)
            continue
        if cmd == "clear":
            history.clear()
            print("History cleared.")
            continue
        try:
            formatted = format_result(evaluate_expression(raw))
        except ValueError as exc:
            print(f"Error: {exc}")
        else:
            entry = f"{raw} = {formatted}"
            history.append(entry)
            print(formatted)


def main() -> None:
    parser = argparse.ArgumentParser(description="Desktop and CLI calculator.")
    parser.add_argument("--cli", action="store_true", help="Run in terminal mode instead of GUI")
    args = parser.parse_args()

    if args.cli:
        run_cli()
        return

    root = tk.Tk()
    CalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
