"""Exercise 1.2-2. Three encapsulation violations in an open project — the CPython standard library.

Every example reproduces the consequence of the violation instead of only showing the code.
"""
import email.message
import logging
import sys
import xml.dom.minidom as minidom

sys.stdout.reconfigure(encoding="utf-8")
print("Python", sys.version.split()[0])

# 1. P2 "leaked collection": get_payload() returns a reference to the internal list of message parts.
mail = email.message.EmailMessage()
mail.set_content("text")
mail.add_attachment(b"x", maintype="application", subtype="octet-stream", filename="x.bin")
parts = mail.get_payload()
before = len(parts)
parts.clear()                                        # changing the "copy" changes the message
print(f"1) email: the message had {before} parts; after clear() of the returned list — {len(mail.get_payload())}")

# 2. P2 an open mutable collection: Logger.handlers is a public list; addHandler() guards "no duplicates"
#    under a lock, while changing the list directly bypasses both the check and the lock.
logger = logging.getLogger("demo")
handler = logging.NullHandler()
logger.addHandler(handler)
logger.addHandler(handler)
after_add = logger.handlers.count(handler)
logger.handlers.append(handler)
print(f"2) logging: after two addHandler() calls — {after_add} handler; after handlers.append() — "
      f"{logger.handlers.count(handler)} identical ones (every record will be handled twice)")

# 3. P2 breaking a tree invariant: childNodes is the internal list; appendChild() maintains
#    parentNode and sibling links, childNodes.append() does not.
doc = minidom.parseString("<a><b/></a>")
root = doc.documentElement
node = doc.createElement("c")
root.childNodes.append(node)
print(f"3) minidom: after childNodes.append(c): c.parentNode={node.parentNode}, "
      f"b.nextSibling={root.firstChild.nextSibling} — the tree invariant is broken")
