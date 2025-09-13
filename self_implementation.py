# self_implementation.py
# A (hopefully) super small Self-like object model.

from collections import deque

# Core object shape

class Obj:
    def __init__(self, value=None, prim=None, messages=None):
        self.value = value        # primitive number/bool or None
        self.prim = prim          # primitive function (callable taking activation) or None
        self.messages = messages  # list of messages or None
        # Each slot is a tuple: (slot_name, slot_object, is_parent_link)
        self.slots = []

# Slot helpers

def assignSlot(obj, slot_name, slot_obj):
    """Create or replace slot `slot_name` so it refers to `slot_obj`."""
    for i, (existing_name, existing_obj, is_parent_link) in enumerate(obj.slots):
        if existing_name == slot_name:
            obj.slots[i] = (slot_name, slot_obj, is_parent_link)
            return
    obj.slots.append((slot_name, slot_obj, False))

def makeParent(obj, slot_name):
    """Mark an existing slot as a parent link (followed during BFS lookup)."""
    for i, (existing_name, existing_obj, is_parent_link) in enumerate(obj.slots):
        if existing_name == slot_name:
            obj.slots[i] = (existing_name, existing_obj, True)
            return
    raise KeyError("makeParent: slot not found: " + slot_name)

def assignParentSlot(obj, slot_name, slot_obj):
    assignSlot(obj, slot_name, slot_obj)
    makeParent(obj, slot_name)

def copy(obj):
    """Shallow copy: duplicate fields and the slots list; keep referenced objects shared."""
    new_obj = Obj(obj.value, obj.prim, list(obj.messages) if obj.messages else None)
    new_obj.slots = list(obj.slots)
    return new_obj

# Direct slot access & parents

def _direct_slot(obj, slot_name):
    for existing_name, slot_obj, is_parent_link in obj.slots:
        if existing_name == slot_name:
            return slot_obj
    return None

def _parents(obj):
    for existing_name, slot_obj, is_parent_link in obj.slots:
        if is_parent_link:
            yield slot_obj

# Lookup (BFS through parent links)

def _lookup_bfs(start_obj, slot_name):
    """Return (holder_obj, slot_object) or None."""
    queue, seen_ids = deque([start_obj]), set()
    while queue:
        current = queue.popleft()
        if id(current) in seen_ids:
            continue
        seen_ids.add(id(current))

        value = _direct_slot(current, slot_name)
        if value is not None:
            return (current, value)

        for parent_obj in _parents(current):
            queue.append(parent_obj)
    return None

# ----- Evaluation -----

def evaluate(obj):
    # 1) Primitive function? Copy & call it.
    if obj.prim is not None:
        activation = copy(obj)
        return obj.prim(activation)

    # 2) Block? Copy & run messages on the copy; return the last result.
    if obj.messages is not None:
        activation = copy(obj)
        last_result = activation
        for msg in activation.messages:
            if isinstance(msg, tuple):   # (name, parameter_obj)
                last_result = send_with_params(activation, msg[0], msg[1])
            else:
                last_result = send(activation, msg)
        return last_result

    # 3) Primitive value? Return a copy.
    if obj.value is not None:
        return copy(obj)

    # 4) Plain object: identity.
    return obj

# ----- Messaging -----

def send(receiver_obj, message_name):
    found = _lookup_bfs(receiver_obj, message_name)
    if not found:
        raise KeyError("Message not understood: " + message_name)
    holder_obj, callee_obj = found

    activation = copy(callee_obj)
    assignSlot(activation, "self", receiver_obj)
    makeParent(activation, "self")
    return evaluate(activation)

def send_with_params(receiver_obj, message_name, parameter_obj):
    found = _lookup_bfs(receiver_obj, message_name)
    if not found:
        raise KeyError("Message not understood: " + message_name)
    holder_obj, callee_obj = found

    activation = copy(callee_obj)
    assignSlot(activation, "self", receiver_obj)
    makeParent(activation, "self")
    assignSlot(activation, "parameter", parameter_obj)
    return evaluate(activation)

# ----- Constructors -----

def block(messages):
    return Obj(messages=list(messages))

def pair(**named):
    p = Obj()
    for slot_name, slot_obj in named.items():
        assignSlot(p, slot_name, slot_obj)
    return p

def primitive(name):
    return Obj(prim=_PRIMS[name])

def number(n):
    o = Obj(value=n)
    for sym in ["+", "-", "*", "==", "<=", ">=", "<", ">"]:
        assignSlot(o, sym, primitive(sym))
    return o

def boolean(b):
    o = Obj(value=b)
    assignSlot(o, "if", primitive("if"))
    return o

# ----- Primitive library -----

def _get_value(obj):
    if obj.value is None:
        raise TypeError("Expected primitive value")
    return obj.value

def _get_slot(obj, slot_name):
    direct = _direct_slot(obj, slot_name)
    if direct is not None:
        return direct
    found = _lookup_bfs(obj, slot_name)
    if not found:
        raise KeyError("slot not found: " + slot_name)
    return found[1]

# arithmetic
def prim_add(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return number(a + b)

def prim_sub(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return number(a - b)

def prim_mul(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return number(a * b)

# comparisons
def prim_eq(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return boolean(a == b)

def prim_le(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return boolean(a <= b)

def prim_ge(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return boolean(a >= b)

def prim_lt(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return boolean(a < b)

def prim_gt(act):
    a = _get_value(_get_slot(act, "self"))
    b = _get_value(_get_slot(act, "parameter"))
    return boolean(a > b)

# if: expects parameter with slots then/otherwise (both blocks)
def prim_if(act):
    cond_value = _get_value(_get_slot(act, "self"))
    pair_obj = _get_slot(act, "parameter")
    then_block = _get_slot(pair_obj, "then")
    else_block = _get_slot(pair_obj, "otherwise")
    return evaluate(then_block if cond_value else else_block)

# while: expects parameter with slots cond/body (both blocks)
def prim_while(act):
    pair_obj = _get_slot(act, "parameter")
    cond_block = _get_slot(pair_obj, "cond")
    body_block = _get_slot(pair_obj, "body")
    last_result = act
    for _ in range(100000):  # guard against infinite loops
        if not _get_value(evaluate(cond_block)):
            return last_result
        last_result = evaluate(body_block)
    raise RuntimeError("while: iteration limit exceeded")

# primitive registry
_PRIMS = {
    "+": prim_add, "-": prim_sub, "*": prim_mul,
    "==": prim_eq, "<=": prim_le, ">=": prim_ge, "<": prim_lt, ">": prim_gt,
    "if": prim_if, "while": prim_while,
}

# ----- Pretty print (optional) -----

def pretty(obj, depth=1):
    if isinstance(obj.value, (int, float)):
        tag = f"Number({obj.value})"
    elif isinstance(obj.value, bool):
        tag = f"Bool({obj.value})"
    elif obj.prim:
        tag = "Prim"
    elif obj.messages:
        tag = "Block"
    else:
        tag = "Obj"
    names = [name + ("(P)" if is_parent else "") for (name, _, is_parent) in obj.slots]
    if depth <= 0:
        return f"{tag} slots={names}"
    inner = {}
    for name, slot_obj, is_parent in obj.slots:
        inner[name + ("(P)" if is_parent else "")] = pretty(slot_obj, depth - 1)
    return f"{tag} {inner}"

# ----- Demo -----

def demo():
    # A) Arithmetic: 5 + 3
    five, three = number(5), number(3)
    eight = send_with_params(five, "+", three)
    print("5 + 3 =", _get_value(eight))

    # B) Custom method: double
    def prim_double(act):
        receiver = _get_slot(act, "self")
        return send_with_params(receiver, "+", receiver)
    assignSlot(five, "double", Obj(prim=prim_double))
    print("double(5) =", _get_value(send(five, "double")))

    # C) Parent lookup: child -> parent.greet
    def prim_greet(act):
        return number(123)
    parent_proto = Obj()
    assignSlot(parent_proto, "greet", Obj(prim=prim_greet))
    child = Obj()
    assignParentSlot(child, "parent", parent_proto)
    print("child.greet via parent =", _get_value(send(child, "greet")))

    # D) If/then/else with blocks
    def prim_return(act):
        return evaluate(_get_slot(act, "parameter"))
    Return = Obj(prim=prim_return)
    then_block = block([("return", number(42))]); assignSlot(then_block, "return", Return)
    else_block = block([("return", number(0))]);  assignSlot(else_block, "return", Return)
    choice = send_with_params(boolean(False), "if", pair(then=then_block, otherwise=else_block))
    print("if False then 42 else 0 =>", _get_value(evaluate(choice)))

    # E) While loop: sum 1..3
    env = Obj(); assignSlot(env, "i", number(1)); assignSlot(env, "acc", number(0))
    def make_setter(slot_name):
        def setter_prim(act):
            assignSlot(env, slot_name, _get_slot(act, "parameter"))
            return _get_slot(env, slot_name)
        return Obj(prim=setter_prim)
    assignSlot(env, "set_i", make_setter("i"))
    assignSlot(env, "set_acc", make_setter("acc"))

    def prim_cond(act):
        return send_with_params(_get_slot(env, "i"), "<=", number(3))
    cond_block = block([("return", Obj(prim=prim_cond))]); assignSlot(cond_block, "return", Return)

    def prim_body_step_acc(act):
        acc_plus_i = send_with_params(_get_slot(env, "acc"), "+", _get_slot(env, "i"))
        return send_with_params(env, "set_acc", acc_plus_i)
    def prim_body_step_i(act):
        i_plus_1 = send_with_params(_get_slot(env, "i"), "+", number(1))
        return send_with_params(env, "set_i", i_plus_1)
    def prim_body_return_acc(act):
        return _get_slot(env, "acc")
    body_block = block([
        ("return", Obj(prim=prim_body_step_acc)),
        ("return", Obj(prim=prim_body_step_i)),
        ("return", Obj(prim=prim_body_return_acc)),
    ]); assignSlot(body_block, "return", Return)

    act_while = copy(primitive("while"))
    assignSlot(act_while, "parameter", pair(cond=cond_block, body=body_block))
    evaluate(act_while)
    print("while sum 1..3 =>", _get_value(_get_slot(env, "acc")))

if __name__ == "__main__":
    demo()
