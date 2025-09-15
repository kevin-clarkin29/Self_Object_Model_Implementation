# Self_Object_Model_Implementation
Assignment to implement Self in Python

#
# READ ME
# 
# • Everything is an Obj. An Obj can be:
#     1) a primitive VALUE (e.g., number/bool),
#     2) a primitive FUNCTION to run (like "+", "if", "while"),
#     3) a BLOCK (a list of messages to execute in order),
#     4) a plain object (just a bag of "slots" pointing to other Objs).
#
#  SLOTS are named references stored on an object. Slots can be marked as
#   PARENT LINKS. When you send a message "foo" to an object and it doesn’t
#   directly have a slot named "foo", we do a BFS (breadth-first search) through
#   its parent links to find one.
#
#  MESSAGES are how you “call methods”. `send(receiver, "name")` finds slot
#   "name" (possibly on a parent), copies that slot’s object (the callee),
#   installs `self=receiver` on the copy (and marks it as a parent link so the
#   callee can see receiver’s slots), then evaluates the copy.
#
#  EVALUATION RULES (in this order):
#     (1) If the object has a primitive function (obj.prim), copy it and call it.
#     (2) Else if it’s a block (obj.messages), copy it and run its messages.
#     (3) Else if it holds a primitive value (obj.value), return a copy.
#     (4) Else return the object itself (plain object identity).
#
#  “Activation”: before evaluating a primitive or a block, we COPY the callee
#   object. This fresh copy is the “activation record” so temporary slots (like
#   `self`, `parameter`) don’t mutate the original definition object.
#
#  This file also includes a tiny “standard library” of primitives: +, -, *,
#   comparisons, if, while. Numbers/bools are objects that get those methods as
#   slots.
#
#  The demo() shows arithmetic, adding a custom method, parent lookup, if/else
#   with blocks, and a while loop that sums 1..3.
# If one is unfamilar with Python they may look at the 'Why' section of the comments.