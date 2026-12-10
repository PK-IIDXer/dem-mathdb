"""Public definitions shared by the three relations and maps packages."""

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import FunctionDefinitionInput, PredicateDefinitionInput
from dem.types import QuantPropDefinitionInput


DEFINITIONS = {
    "unique-existence": (
        ("∃!", QuantPropDefinitionInput, ("φ¹",),
         "∃ x. (φ¹(x) ∧ (∀ y. (φ¹(y) → y = x)))", r"\exists!", None),
    ),
    "relations": (
        ("⊂", PredicateDefinitionInput, ("a", "b"),
         "∀ x. (x ∈ a → x ∈ b)", r"#1 \subset #2", 50),
        ("×", FunctionDefinitionInput, ("a", "b"),
         "{|} q. (∃ x. ∃ y. (x ∈ a ∧ (y ∈ b ∧ q = ⟨,⟩(x, y))))", r"#1 \times #2", 70),
        ("IsRelation", PredicateDefinitionInput, ("R", "X", "Y"),
         "IsSet(R) ∧ R ⊂ X × Y", r"#1 \mathrel{\mathsf{IsRelationFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("IsMap", PredicateDefinitionInput, ("f", "X", "Y"),
         "IsRelation(f, X, Y) ∧ (∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ ⟨,⟩(x, y) ∈ f))))",
         r"#1 \mathrel{\mathsf{IsMapFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("ev", FunctionDefinitionInput, ("f", "x"),
         "{|} z. (IsSet(x) ∧ (∃ y. (IsSet(y) ∧ (⟨,⟩(x, y) ∈ f"
         " ∧ ((∀ w. ((IsSet(w) ∧ ⟨,⟩(x, w) ∈ f) → w = y)) ∧ z ∈ y)))))",
         r"#1\left(#2\right)", None),
        ("Preimage", FunctionDefinitionInput, ("f", "a"),
         "{|} x. (IsSet(x) ∧ (∃ y. (y ∈ a ∧ ⟨,⟩(x, y) ∈ f)))",
         r"\operatorname{Preimage}\left(#1, #2\right)", None),
        ("∘", FunctionDefinitionInput, ("g", "f"),
         "{|} q. (∃ x. ∃ y. ∃ z. (IsSet(x) ∧ (IsSet(y) ∧ (IsSet(z) ∧ (q = ⟨,⟩(x, z)"
         " ∧ (⟨,⟩(x, y) ∈ f ∧ ⟨,⟩(y, z) ∈ g))))))",
         r"#1 \circ #2", 70),
        ("id", FunctionDefinitionInput, ("X",),
         "{|} q. (∃ x. (x ∈ X ∧ q = ⟨,⟩(x, x)))",
         r"\operatorname{id}_{#1}", None),
        ("IsEquivRel", PredicateDefinitionInput, ('R', 'X'),
         "IsSet(X) ∧ (IsRelation(R, X, X) ∧ ((∀ x. (x ∈ X → ⟨,⟩(x, x) ∈ R)) ∧ ((∀ x. ∀ y. (x ∈ X → (y ∈ "
         "X → (⟨,⟩(x, y) ∈ R → ⟨,⟩(y, x) ∈ R)))) ∧ (∀ x. ∀ y. ∀ z. (x ∈ X → (y ∈ X → (z ∈ X → (⟨,⟩(x, y) "
         "∈ R → (⟨,⟩(y, z) ∈ R → ⟨,⟩(x, z) ∈ R)))))))))",
         r"#1 \mathrel{\mathsf{IsEquivalenceRelationOn}} #2", None),
        ("EqClass", FunctionDefinitionInput, ('R', 'x'),
         "{|} y. (IsSet(y) ∧ ⟨,⟩(x, y) ∈ R)",
         r"\left[#2\right]_{#1}", None),
        ("Quot", FunctionDefinitionInput, ('X', 'R'),
         "{|} c. (∃ x. (x ∈ X ∧ c = EqClass(R, x)))",
         r"#1 / {\sim} #2", None),
        ("QuotMap", FunctionDefinitionInput, ('X', 'R'),
         "{|} q. (∃ x. (x ∈ X ∧ q = ⟨,⟩(x, EqClass(R, x))))",
         r"\pi_{#1, #2}", None),
        ("IsCongruence", PredicateDefinitionInput, ('R', 'f', 'X'),
         "IsEquivRel(R, X) ∧ (IsMap(f, X × X, X) ∧ (∀ x. ∀ y. ∀ z. ∀ w. (x ∈ X → (y ∈ X → (z ∈ X → (w ∈ "
         "X → (⟨,⟩(x, y) ∈ R → (⟨,⟩(z, w) ∈ R → ⟨,⟩(ev(f, ⟨,⟩(x, z)), ev(f, ⟨,⟩(y, w))) ∈ R))))))))",
         r"#1 \mathrel{\mathsf{IsCongruenceFor}} #2 \mathrel{\mathsf{On}} #3", None),
        ("QuotOp", FunctionDefinitionInput, ('f', 'X', 'R'),
         "{|} q. (∃ x. ∃ y. (x ∈ X ∧ (y ∈ X ∧ q = ⟨,⟩(⟨,⟩(EqClass(R, x), EqClass(R, y)), EqClass(R, "
         "ev(f, ⟨,⟩(x, y)))))))",
         r"\overline{#1}_{#2, #3}", None),
        ("Image", FunctionDefinitionInput, ('f', 'a'),
         "{|} y. (IsSet(y) ∧ (∃ x. (x ∈ a ∧ ⟨,⟩(x, y) ∈ f)))",
         r"\operatorname{Image}\left(#1, #2\right)", None),
        ("IsInjection", PredicateDefinitionInput, ('f', 'X', 'Y'),
         "IsMap(f, X, Y) ∧ (∀ x. ∀ y. (x ∈ X → (y ∈ X → (ev(f, x) = ev(f, y) → x = y))))",
         r"#1 \mathrel{\mathsf{IsInjectionFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("IsSurjection", PredicateDefinitionInput, ('f', 'X', 'Y'),
         "IsMap(f, X, Y) ∧ (∀ y. (y ∈ Y → (∃ x. (x ∈ X ∧ ev(f, x) = y))))",
         r"#1 \mathrel{\mathsf{IsSurjectionFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("IsBijection", PredicateDefinitionInput, ('f', 'X', 'Y'),
         "IsInjection(f, X, Y) ∧ IsSurjection(f, X, Y)",
         r"#1 \mathrel{\mathsf{IsBijectionFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("KerRel", FunctionDefinitionInput, ('f', 'X'),
         "{|} q. (∃ x. ∃ y. (x ∈ X ∧ (y ∈ X ∧ (ev(f, x) = ev(f, y) ∧ q = ⟨,⟩(x, y)))))",
         r"\mathsf{Eq}_{#1, #2}", None),
    ),
    "class-relations": (
        ("IsClassRelation", PredicateDefinitionInput, ("R", "X", "Y"),
         "R ⊂ X × Y", r"#1 \mathrel{\mathsf{IsClassRelationFrom}} #2 \mathrel{\mathsf{To}} #3", None),
        ("IsClassMap", PredicateDefinitionInput, ("f", "X", "Y"),
         "IsClassRelation(f, X, Y) ∧ (∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ ⟨,⟩(x, y) ∈ f))))",
         r"#1 \mathrel{\mathsf{IsClassMapFrom}} #2 \mathrel{\mathsf{To}} #3", None),
    ),
}
VARIABLES = {"unique-existence": ("i", "j", "l"), "relations": ("f", "R", "S", "X", "Y", "W"), "class-relations": ()}


def register_definitions(session, package):
    symbols = SymbolService(session)
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name in VARIABLES[package]:
        ensure_variable(session, name)
    for name, kind, params, body, latex, precedence in DEFINITIONS[package]:
        ids = tuple(get_variable(session, param).id for param in params)
        formula_id = formulas.register(formulas.parse_text(body)[0]).id
        key = f"dem.public.{package}::{name}"
        definition = definitions.register(
            kind(name, ids[0] if kind is QuantPropDefinitionInput else ids, formula_id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )
        if precedence is not None:
            symbols.set_notation(definition.new_symbol_id, "infix", precedence)
