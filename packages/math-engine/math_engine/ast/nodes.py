"""Immutable Typed Math & Physics AST nodes (frozen dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

BinaryOp = Literal["+", "-", "*", "/", "^"]
UnaryOp = Literal["+", "-"]
TransformKind = Literal["fourier", "inv_fourier", "laplace", "inv_laplace", "z", "inv_z"]
VectorOpKind = Literal["grad", "div", "curl", "laplacian"]


@dataclass(frozen=True, slots=True)
class NumberNode:
    """Exact numeric literal stored as its canonical string representation."""

    value: str


@dataclass(frozen=True, slots=True)
class SymbolNode:
    """Symbolic variable or parameter (e.g. x, a, E_k, theta)."""

    name: str


@dataclass(frozen=True, slots=True)
class ConstantNode:
    """Named mathematical constant (pi, e, i, j, infty)."""

    name: Literal["pi", "e", "i", "j", "infty"]


@dataclass(frozen=True, slots=True)
class UnaryOpNode:
    op: UnaryOp
    operand: ExprNode


@dataclass(frozen=True, slots=True)
class BinaryOpNode:
    op: BinaryOp
    left: ExprNode
    right: ExprNode


@dataclass(frozen=True, slots=True)
class FracNode:
    """Preserves explicit fraction structure (e.g. 2/4 is not auto-reduced)."""

    numerator: ExprNode
    denominator: ExprNode


@dataclass(frozen=True, slots=True)
class SqrtNode:
    radicand: ExprNode
    index: ExprNode | None = None


@dataclass(frozen=True, slots=True)
class FuncCallNode:
    name: str
    args: tuple[ExprNode, ...]
    subscript: str | None = None


@dataclass(frozen=True, slots=True)
class IntegralNode:
    integrand: ExprNode
    variable: str
    lower: ExprNode | None = None
    upper: ExprNode | None = None


@dataclass(frozen=True, slots=True)
class EvalBoundsNode:
    """Unevaluated definite-integral boundary evaluation [F(x)]_a^b."""

    expr: ExprNode
    variable: str
    lower: ExprNode
    upper: ExprNode


@dataclass(frozen=True, slots=True)
class DerivativeNode:
    expr: ExprNode
    variable: str
    order: int = 1
    partial: bool = False


@dataclass(frozen=True, slots=True)
class LimitNode:
    expr: ExprNode
    variable: str
    target: ExprNode
    direction: Literal["both", "+", "-"] = "both"


@dataclass(frozen=True, slots=True)
class TransformNode:
    kind: TransformKind
    expr: ExprNode


@dataclass(frozen=True, slots=True)
class MatrixNode:
    rows: tuple[tuple[ExprNode, ...], ...]
    delimiter: Literal["bmatrix", "pmatrix", "vmatrix"] = "bmatrix"


@dataclass(frozen=True, slots=True)
class VectorNode:
    name: str


@dataclass(frozen=True, slots=True)
class VectorOpNode:
    kind: VectorOpKind
    operand: ExprNode


@dataclass(frozen=True, slots=True)
class UnitNode:
    text: str


@dataclass(frozen=True, slots=True)
class QuantityNode:
    expr: ExprNode
    unit: UnitNode


@dataclass(frozen=True, slots=True)
class EquationNode:
    lhs: ExprNode
    rhs: ExprNode
    relation: Literal["=", "<", ">", "<=", ">="] = "="


@dataclass(frozen=True, slots=True)
class SeriesNode:
    """Infinite or finite summation series sum_{var=lower}^{upper} term."""

    term: ExprNode
    variable: str
    lower: ExprNode
    upper: ExprNode


@dataclass(frozen=True, slots=True)
class SystemNode:
    """System of equations (linear system or ODE with initial conditions)."""

    equations: tuple[EquationNode, ...]


@dataclass(frozen=True, slots=True)
class FactorialNode:
    """Factorial expression n!."""

    operand: ExprNode


@dataclass(frozen=True, slots=True)
class PartialDerivNode:
    """Mixed or higher-order partial derivative d^k f / (dx dy ...)."""

    expr: ExprNode
    variables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VectorTupleNode:
    """Explicit 2D/3D/nD vector or coordinate tuple (c1, c2, ...) or <c1, c2, ...>."""

    components: tuple[ExprNode, ...]


@dataclass(frozen=True, slots=True)
class SolutionSetNode:
    """Clean representation of equation or inequality solution sets in R."""

    variable: str
    kind: Literal["set", "interval", "empty", "all_reals"]
    latex_repr: str
    solutions: tuple[ExprNode, ...] = ()


type ExprNode = (
    NumberNode
    | SymbolNode
    | ConstantNode
    | UnaryOpNode
    | BinaryOpNode
    | FracNode
    | SqrtNode
    | FuncCallNode
    | IntegralNode
    | EvalBoundsNode
    | DerivativeNode
    | PartialDerivNode
    | LimitNode
    | SeriesNode
    | TransformNode
    | MatrixNode
    | VectorNode
    | VectorTupleNode
    | VectorOpNode
    | UnitNode
    | QuantityNode
    | EquationNode
    | SystemNode
    | FactorialNode
    | SolutionSetNode
)
