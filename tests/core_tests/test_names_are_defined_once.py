"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A module of the engine defines a name once: a second function, class or value of the same name takes the place of the first
one without a word, and what called the first one breaks far away from there.
"""

import ast
import pathlib

import pytest

import cmeta

ROOT = pathlib.Path(cmeta.__file__).parent


def names_of(n):
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [n.name]
    targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
    return [x.id for t in targets for x in ast.walk(t) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)]


@pytest.mark.parametrize('path', sorted(x.name for x in ROOT.glob('*.py')))
def test_no_function_or_class_of_a_module_is_defined_over(path):
    seen, twice = {}, []
    for n in ast.parse((ROOT / path).read_text(encoding = 'utf-8')).body:
        is_def = hasattr(n, 'name')
        for name in names_of(n):
            if name in seen and (is_def or seen[name][0]):
                twice.append('%s: lines %d and %d' % (name, seen[name][1], n.lineno))
            seen[name] = (is_def, n.lineno)
    assert twice == []
