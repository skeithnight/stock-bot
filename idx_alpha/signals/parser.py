from lark import Lark, Transformer, v_args, exceptions
from typing import List, Union

from idx_alpha.signals.ast import (
    ASTNode, LiteralNode, VariableNode, UnaryOpNode, BinaryOpNode, FunctionNode
)
from idx_alpha.signals.exceptions import DSLSyntaxError

GRAMMAR_V1 = r"""
    ?start: expr

    ?expr: comp

    ?comp: sum
         | sum ">" sum  -> gt
         | sum "<" sum  -> lt
         | sum ">=" sum -> ge
         | sum "<=" sum -> le

    ?sum: product
        | sum "+" product   -> add
        | sum "-" product   -> sub

    ?product: atom
            | product "*" atom  -> mul
            | product "/" atom  -> div

    ?atom: NUMBER           -> number
         | "-" atom         -> neg
         | VARIABLE         -> variable
         | CNAME "(" [expr ("," expr)*] ")" -> function_call
         | "(" expr ")"

    VARIABLE: CNAME "." CNAME
    
    %import common.CNAME
    %import common.NUMBER
    %import common.WS
    %ignore WS
"""

@v_args(inline=True)
class ASTTransformer(Transformer):
    def number(self, n):
        try:
            return LiteralNode(value=int(n))
        except ValueError:
            return LiteralNode(value=float(n))

    def variable(self, v):
        namespace, field = str(v).split('.')
        return VariableNode(namespace=namespace, field=field)

    def neg(self, a):
        return UnaryOpNode(operator="-", operand=a)

    def add(self, a, b):
        return BinaryOpNode(operator="+", left=a, right=b)

    def sub(self, a, b):
        return BinaryOpNode(operator="-", left=a, right=b)

    def mul(self, a, b):
        return BinaryOpNode(operator="*", left=a, right=b)

    def div(self, a, b):
        return BinaryOpNode(operator="/", left=a, right=b)

    def gt(self, a, b):
        return BinaryOpNode(operator=">", left=a, right=b)

    def lt(self, a, b):
        return BinaryOpNode(operator="<", left=a, right=b)

    def ge(self, a, b):
        return BinaryOpNode(operator=">=", left=a, right=b)

    def le(self, a, b):
        return BinaryOpNode(operator="<=", left=a, right=b)

    def function_call(self, name, *args):
        return FunctionNode(function_name=str(name), arguments=list(args))


class DSLParser:
    def __init__(self, version: str = "1.0"):
        if version != "1.0":
            raise ValueError(f"Unsupported DSL version: {version}")
        self.parser = Lark(GRAMMAR_V1, parser='lalr', transformer=ASTTransformer())

    def parse(self, text: str) -> ASTNode:
        try:
            return self.parser.parse(text)
        except exceptions.LarkError as e:
            raise DSLSyntaxError(f"Syntax error: {str(e)}")
