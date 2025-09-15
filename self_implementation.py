# self_implementation.py
# A (hopefully) super small Self-like object model.

from collections import deque

# ──────────────────────────────────────────────────────────────────────────────
# Core object shape
# ──────────────────────────────────────────────────────────────────────────────

class Obj:
    def __init__(self, value=None, prim=None, messages=None):
        # If set, this holds a primitive (Python) value like an int/bool.
        self.value = value        # primitive number/bool or None

        # If set, this holds a primitive function (a Python callable) that
        # implements behavior. It receives the "activation" object (see evaluate).
        self.prim = prim          # primitive function (callable taking activation) or None

        # If set, this object is a BLOCK: a list of messages to evaluate in order.
        # Each message is either:
        #   • a string "name" (no parameter), or
        #   • a tuple ("name", parameter_obj) (has parameter).
        self.messages = messages  # list of messages or None

        # This object’s slots. Each entry is a tuple:
        #   (slot_name: str, slot_object: Obj, is_parent_link: bool)
        # If is_parent_link is True, lookups BFS into that object as a "parent".
        self.slots = []

# ──────────────────────────────────────────────────────────────────────────────
# Slot helpers (add/mark/replace)
# ──────────────────────────────────────────────────────────────────────────────

def assignSlot(obj, slot_name, slot_obj):
    """Create or replace slot `slot_name` so it refers to `slot_obj`."""
    for i, (existing_name, existing_obj, is_parent_link) in enumerate(obj.slots):
        if existing_name == slot_name:
            # Replace existing slot (preserve parent flag).
            obj.slots[i] = (slot_name, slot_obj, is_parent_link)
            return
    # Otherwise, append a new (non-parent) slot.
    obj.slots.append((slot_name, slot_obj, False))

def makeParent(obj, slot_name):
    """Mark an existing slot as a parent link (followed during BFS lookup)."""
    for i, (existing_name, existing_obj, is_parent_link) in enumerate(obj.slots):
        if existing_name == slot_name:
            obj.slots[i] = (existing_name, existing_obj, True)
            return
    raise KeyError("makeParent: slot not found: " + slot_name)

def assignParentSlot(obj, slot_name, slot_obj):
    """Convenience: add slot and mark it as a parent link in one go."""
    assignSlot(obj, slot_name, slot_obj)
    makeParent(obj, slot_name)

def copy(obj):
    """Shallow copy: duplicate fields and the slots list; keep referenced objects shared.

    WHY: This acts like an activation record for execution. We want to temporarily
    add `self`, `parameter`, etc., without mutating the original method/block.
    """
    new_obj = Obj(obj.value, obj.prim, list(obj.messages) if obj.messages else None)
    new_obj.slots = list(obj.slots)  # new list, but same referenced slot objects
    return new_obj

# ──────────────────────────────────────────────────────────────────────────────
# Direct slot access & parent enumeration
# ──────────────────────────────────────────────────────────────────────────────

def _direct_slot(obj, slot_name):
    """Return slot object if found directly on `obj` (no parent search)."""
    for existing_name, slot_obj, is_parent_link in obj.slots:
        if existing_name == slot_name:
            return slot_obj
    return None

def _parents(obj):
    """Yield all parent-linked objects from `obj`'s slots."""
    for existing_name, slot_obj, is_parent_link in obj.slots:
        if is_parent_link:
            yield slot_obj

# ──────────────────────────────────────────────────────────────────────────────
# Lookup (BFS through parent links)
# ──────────────────────────────────────────────────────────────────────────────

def _lookup_bfs(start_obj, slot_name):
    """Find slot `slot_name` by BFS over parent links.

    Returns (holder_obj, slot_object) if found, else None.

    WHY BFS? In Self, multiple parents are allowed. BFS ensures we find the
    nearest (in terms of parent-link distance) definition, mirroring typical
    Self-style lookup precedence when there are multiple parents.
    """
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

# ──────────────────────────────────────────────────────────────────────────────
# Evaluation
# ──────────────────────────────────────────────────────────────────────────────

def evaluate(obj):
    """Evaluate an object according to the 4-rule Self-like semantics."""
    # 1) Primitive function? Copy & call it.
    if obj.prim is not None:
        activation = copy(obj)         # fresh activation record
        return obj.prim(activation)    # pass activation to primitive

    # 2) Block? Copy & run messages on the copy; return the last result.
    if obj.messages is not None:
        activation = copy(obj)         # fresh activation for this block run
        last_result = activation
        for msg in activation.messages:
            if isinstance(msg, tuple):   # (name, parameter_obj)
                last_result = send_with_params(activation, msg[0], msg[1])
            else:
                last_result = send(activation, msg)
        return last_result

    # 3) Primitive value? Return a copy (value objects are immutable in spirit;
    #    copy keeps the rule consistent).
    if obj.value is not None:
        return copy(obj)

    # 4) Plain object: identity (evaluating a bare object yields itself).
    return obj

# ──────────────────────────────────────────────────────────────────────────────
# Messaging (method-send)
# ──────────────────────────────────────────────────────────────────────────────

def send(receiver_obj, message_name):
    """Send a parameterless message to `receiver_obj`.

    Steps:
      1) BFS lookup for `message_name` (a slot).
      2) Copy the found callee object (activation).
      3) Install `self = receiver_obj` on the activation (as a PARENT link),
         so the callee can see receiver's slots via lookup.
      4) evaluate(activation).
    """
    found = _lookup_bfs(receiver_obj, message_name)
    if not found:
        raise KeyError("Message not understood: " + message_name)
    holder_obj, callee_obj = found

    activation = copy(callee_obj)
    assignSlot(activation, "self", receiver_obj)  # let method refer to receiver
    makeParent(activation, "self")                # and follow into receiver by BFS
    return evaluate(activation)

def send_with_params(receiver_obj, message_name, parameter_obj):
    """Send a message with a single parameter object.

    Same as send(), but also installs `parameter = parameter_obj` on the
    activation. (Multiple-arg messages can be built by passing a pair/record.)
    """
    found = _lookup_bfs(receiver_obj, message_name)
    if not found:
        raise KeyError("Message not understood: " + message_name)
    holder_obj, callee_obj = found

    activation = copy(callee_obj)
    assignSlot(activation, "self", receiver_obj)
    makeParent(activation, "self")
    assignSlot(activation, "parameter", parameter_obj)
    return evaluate(activation)

# ──────────────────────────────────────────────────────────────────────────────
# Constructors (helpers to create common object shapes)
# ──────────────────────────────────────────────────────────────────────────────

def block(messages):
    """Create a BLOCK object whose messages will be executed in order."""
    return Obj(messages=list(messages))

def pair(**named):
    """Create a plain object with named slots (like a tiny record)."""
    p = Obj()
    for slot_name, slot_obj in named.items():
        assignSlot(p, slot_name, slot_obj)
    return p

def primitive(name):
    """Return a new object whose prim function is looked up by name in _PRIMS."""
    return Obj(prim=_PRIMS[name])

def number(n):
    """Create a number object and install arithmetic/comparison methods as slots.

    WHY install methods on the instance? In Self, behavior lives on objects.
    Each number gets slots like "+", "-", etc., which are primitive functions.
    """
    o = Obj(value=n)
    for sym in ["+", "-", "*", "==", "<=", ">=", "<", ">"]:
        assignSlot(o, sym, primitive(sym))
    return o

def boolean(b):
    """Create a boolean object with `if` behavior installed."""
    o = Obj(value=b)
    assignSlot(o, "if", primitive("if"))
    return o

# ──────────────────────────────────────────────────────────────────────────────
# Primitive library (helpers + primitive function implementations)
# ──────────────────────────────────────────────────────────────────────────────

def _get_value(obj):
    """Extract the primitive value (int/bool) or error if not a value object."""
    if obj.value is None:
        raise TypeError("Expected primitive value")
    return obj.value

def _get_slot(obj, slot_name):
    """Get a slot by name, checking direct first, then BFS parent lookup.

    NOTE: This is used by primitives to read slots like `self` and `parameter`,
    or to fetch fields from pair/record objects.
    """
    direct = _direct_slot(obj, slot_name)
    if direct is not None:
        return direct
    found = _lookup_bfs(obj, slot_name)
    if not found:
        raise KeyError("slot not found: " + slot_name)
    return found[1]

# arithmetic
def prim_add(act):
    # self + parameter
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
    """Boolean if: `true if: (then: <block> otherwise: <block>)`.

    We read:
      • cond_value from `self` (the boolean),
      • the pair object from `parameter` with `then` and `otherwise` slots.
    Then we evaluate whichever block applies and return its result.
    """
    cond_value = _get_value(_get_slot(act, "self"))
    pair_obj = _get_slot(act, "parameter")
    then_block = _get_slot(pair_obj, "then")
    else_block = _get_slot(pair_obj, "otherwise")
    return evaluate(then_block if cond_value else else_block)

# while: expects parameter with slots cond/body (both blocks)
def prim_while(act):
    """While loop: parameter is a pair with `cond` and `body` blocks.

    Pseudocode:
        last = act
        loop up to N:
            if not evaluate(cond): return last
            last = evaluate(body)
    The guard (100000) avoids infinite loops hanging the program.
    """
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

# ──────────────────────────────────────────────────────────────────────────────
# Pretty print (for debugging/inspection)
# ──────────────────────────────────────────────────────────────────────────────

def pretty(obj, depth=1):
    """Return a nicely formatted string showing the object and its slots.

    depth controls how deep we recurse into slot values (to avoid huge prints).
    We also annotate parent links with "(P)" so you can see inheritance edges.
    """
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

# ──────────────────────────────────────────────────────────────────────────────
# Demo (walkthrough of features)
# ──────────────────────────────────────────────────────────────────────────────

def demo():
    # A) Arithmetic: 5 + 3
    # five has a "+" slot that is a primitive. send_with_params calls it with
    #   self=five, parameter=three. The primitive reads both values and returns a
    #   new number object with value 8.
    five, three = number(5), number(3)
    eight = send_with_params(five, "+", three)
    print("5 + 3 =", _get_value(eight))

    # B) Custom method: double
    # We add a new slot "double" on the number 5 object. It’s a primitive that,
    # when evaluated, reads `self` (which will be the receiver) and does self+self.
    def prim_double(act):
        receiver = _get_slot(act, "self")
        return send_with_params(receiver, "+", receiver)
    assignSlot(five, "double", Obj(prim=prim_double))
    print("double(5) =", _get_value(send(five, "double")))

    # C) Parent lookup: child -> parent.greet
    # child has no "greet", but it has parent link to parent_proto which does.
    # send(child, "greet") finds "greet" via BFS and runs it.
    def prim_greet(act):
        return number(123)
    parent_proto = Obj()
    assignSlot(parent_proto, "greet", Obj(prim=prim_greet))
    child = Obj()
    assignParentSlot(child, "parent", parent_proto)
    print("child.greet via parent =", _get_value(send(child, "greet")))

    # D) If/then/else with blocks
    # We build a tiny "Return" primitive that returns/evaluates its `parameter`.
    # Then we make two blocks that end by sending "return" with either 42 or 0.
    # boolean(False) if: (then: then_block otherwise: else_block) chooses else_block.
    def prim_return(act):
        return evaluate(_get_slot(act, "parameter"))
    Return = Obj(prim=prim_return)
    then_block = block([("return", number(42))]); assignSlot(then_block, "return", Return)
    else_block = block([("return", number(0))]);  assignSlot(else_block, "return", Return)
    choice = send_with_params(boolean(False), "if", pair(then=then_block, otherwise=else_block))
    print("if False then 42 else 0 =>", _get_value(evaluate(choice)))

    # E) While loop: sum 1..3
    # We create an environment `env` holding i and acc. Then we build setter
    # primitives (set_i, set_acc) that mutate env’s slots. The while loop runs:
    #    while (i <= 3) { acc = acc + i; i = i + 1; return acc }
    env = Obj(); assignSlot(env, "i", number(1)); assignSlot(env, "acc", number(0))
    def make_setter(slot_name):
        def setter_prim(act):
            assignSlot(env, slot_name, _get_slot(act, "parameter"))
            return _get_slot(env, slot_name)
        return Obj(prim=setter_prim)
    assignSlot(env, "set_i", make_setter("i"))
    assignSlot(env, "set_acc", make_setter("acc"))

    # cond block: returns boolean(i <= 3)
    def prim_cond(act):
        return send_with_params(_get_slot(env, "i"), "<=", number(3))
    cond_block = block([("return", Obj(prim=prim_cond))]); assignSlot(cond_block, "return", Return)

    # body block: (1) acc += i; (2) i += 1; (3) return acc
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

    # Build and run the while primitive: while {cond, body}
    act_while = copy(primitive("while"))  # activation of while
    assignSlot(act_while, "parameter", pair(cond=cond_block, body=body_block))
    evaluate(act_while)
    print("while sum 1..3 =>", _get_value(_get_slot(env, "acc")))

if __name__ == "__main__":
    demo()
